"""QA-Sampling-Werkzeuge fuer qa_solver/run.py.

Buendelt die D-Wave-spezifischen Bausteine: Reverse-Annealing-Seed,
Anneal-Schedule, ein QA-Sample-Call, Warm-Start-Embedding, Sampler-Bau
(optional Spin-Reversal-Transforms) und die CEGAR-QPU-Schleife.

Erwartet, dass src, src/qa und src/sa auf sys.path liegen (durch das
aufrufende run.py gesetzt), damit `from qubo import ...` und
`from sa_solver import find_cycles` aufgeloest werden.
"""
import time

import dimod
import networkx as nx
from minorminer import find_embedding
from dwave.system import FixedEmbeddingComposite
from dwave.preprocessing import SpinReversalTransformComposite

from sa_solver import find_cycles
from qubo import (
    build_qubo, reconstruct, add_cycle_penalty, qubo_cell, qubo_edge,
    cycle_components, cycle_no_good_vars)


def seed_initial_state(inst, encoding, sol, bqm_vars, allowed):
    """Baut aus einer klassischen Loesung {(x,y): farbe} einen vollstaendigen
    initial_state ueber ALLE bqm-Variablen (fuer Reverse Annealing).
    cell: Zell-Variable=1 bei passender Farbe, Aux=0. edge: Kanten-Variable=1
    wenn beide Endzellen die Farbe tragen. Unbekannte Variablen -> 0."""
    W = inst.WIDTH
    K = inst.NUM_COLORS
    state = {}
    if encoding == "cell":
        n_cell = W * inst.HEIGHT * K
        for v in bqm_vars:
            if v < n_cell:
                cell, c = divmod(v, K)
                state[v] = 1 if sol.get((cell % W, cell // W)) == c else 0
            else:
                state[v] = 0  # Rosenberg-Aux
    else:
        inv = {vid: key
               for key, vid in qubo_edge.enumerate_edge_vars(inst, allowed).items()}
        for v in bqm_vars:
            a, b, c = inv.get(v, (None, None, None))
            if a is None:
                state[v] = 0
            else:
                state[v] = 1 if (sol.get((a % W, a // W)) == c
                                 and sol.get((b % W, b // W)) == c) else 0
    return state


def build_schedule(reverse, s, pause_us, ramp_us=20, quench_us=20):
    """anneal_schedule: forward-Pause (start s=0) oder reverse (start s=1).
    Rampe runter/hoch auf s, dort pause_us halten, dann zurueck auf s=1."""
    s0 = 1.0 if reverse else 0.0
    return [[0.0, s0],
            [float(ramp_us), s],
            [float(ramp_us + pause_us), s],
            [float(ramp_us + pause_us + quench_us), 1.0]]


def run_sample(sampler, bqm, inst, encoding, allowed, sample_kwargs):
    """Ein QA-Sample-Call -> Ergebnis-dict (Energie, Loesung, Chain-Breaks).
    Private sample_kwargs-Keys (_reverse/_seed_sol) steuern Reverse Annealing
    und werden nicht an den Sampler durchgereicht."""
    kwargs = {k: v for k, v in sample_kwargs.items() if not k.startswith("_")}
    rev_schedule = sample_kwargs.get("_reverse")
    if rev_schedule is not None:
        kwargs["anneal_schedule"] = rev_schedule
        kwargs["initial_state"] = seed_initial_state(
            inst, encoding, sample_kwargs["_seed_sol"], bqm.variables, allowed)
        kwargs["reinitialize_state"] = True
    ss = sampler.sample(bqm, **kwargs)
    best = ss.first
    timing = ss.info.get("timing", {})
    cbf_best = cbf_mean = cbf_max = 0.0
    if "chain_break_fraction" in ss.record.dtype.names:
        cbf_arr = ss.record.chain_break_fraction
        best_idx = int(ss.record.energy.argmin())
        cbf_best = float(cbf_arr[best_idx])
        cbf_mean = float(cbf_arr.mean())
        cbf_max = float(cbf_arr.max())
    return {
        "energy": float(best.energy),
        "qpu_us": int(timing.get("qpu_access_time", 0)),
        "cbf_best": cbf_best, "cbf_mean": cbf_mean, "cbf_max": cbf_max,
        "num_reads_effective": len(ss.record),
        "sample": dict(best.sample),
        "solution": reconstruct(inst, dict(best.sample),
                                encoding=encoding, allowed=allowed),
        # Read-Verteilung (Energie je Sample-Zeile + Haeufigkeit) - fuer
        # read-level Grundzustands-Trefferrate (p_gs) im Tuning. Optional
        # nutzbar; bestehende Aufrufer ignorieren diese Felder.
        "energies": [float(e) for e in ss.record.energy],
        "occurrences": [int(n) for n in ss.record.num_occurrences],
    }


def embed_warm(bqm_p, base, prev_embedding, seed):
    """Embedding fuer bqm_p finden, warm-gestartet mit prev_embedding
    (initial_chains) - so muessen nur neue Aux-Variablen platziert werden.
    Faellt auf vollstaendige Suche zurueck, falls der Warm-Start kein
    vollstaendiges Embedding liefert."""
    src = nx.Graph()
    src.add_nodes_from(bqm_p.variables)
    src.add_edges_from(bqm_p.quadratic.keys())
    emb = find_embedding(src, base.edgelist, initial_chains=prev_embedding,
                         tries=5, random_seed=seed)
    if not emb or (set(bqm_p.variables) - set(emb)):
        emb = find_embedding(src, base.edgelist, tries=20,
                             chainlength_patience=10, random_seed=seed)
    return emb


def make_sampler(base, embedding, sample_kwargs):
    """FixedEmbeddingComposite, optional mit Spin-Reversal-Transforms
    umhuellt (wenn num_spin_reversal_transforms in sample_kwargs gesetzt
    ist). SRT laeuft die QPU pro Gauge erneut - die reads werden bei der
    sample_kwargs-Erstellung aufgeteilt, damit das Gesamt-QPU konstant bleibt."""
    sampler = FixedEmbeddingComposite(base, embedding=embedding)
    if sample_kwargs.get("num_spin_reversal_transforms", 0):
        sampler = SpinReversalTransformComposite(sampler)
    return sampler


def solve_run_penalty(inst, encoding, A, B, M, allowed, base, init_embedding,
                      sample_kwargs, cycle_penalty, max_iter, seed):
    """CEGAR auf der QPU (cell + edge): sample -> find_cycles ->
    add_cycle_penalty ins QUBO -> neu sampeln, bis zyklenfrei oder max_iter.
    add_cycle_penalty fuehrt neue Aux-Variablen ein, deshalb wird das
    Embedding pro Iteration neu gesucht - aber warm-gestartet mit dem
    vorherigen (init_embedding gilt fuer Iteration 1 unveraendert)."""
    Q, next_aux = build_qubo(inst, encoding=encoding, A=A, B=B, M=M,
                             allowed=allowed)
    var_of = (qubo_edge.enumerate_edge_vars(inst, allowed)
              if encoding == "edge" else None)
    embedding = init_embedding
    qpu_us_total = 0
    res = None
    it = 0
    first_energies = first_occ = None
    for it in range(1, max_iter + 1):
        bqm_p = dimod.BinaryQuadraticModel.from_qubo(Q)
        if encoding == "cell":
            qubo_cell.fix_endpoints_cell(bqm_p, inst)
        if it > 1:
            embedding = embed_warm(bqm_p, base, embedding, seed)
        sampler = make_sampler(base, embedding, sample_kwargs)
        res = run_sample(sampler, bqm_p, inst, encoding, allowed,
                         sample_kwargs)
        if it == 1:
            # Read-Verteilung der ersten Iteration (Basis-QUBO, ohne
            # Zyklus-Penalties) - Grundlage fuer read-level p_gs.
            first_energies = res["energies"]
            first_occ = res["occurrences"]
        qpu_us_total += res["qpu_us"]
        cycles = find_cycles(inst, res["solution"])
        if not cycles:
            break
        # Pro EINZELNEM Zyklus (zusammenhaengende Komponente) ein No-Good.
        # Sonst verschmelzen mehrere getrennte Zyklen derselben Farbe zu
        # EINEM Produkt-Penalty, den der Annealer durch Kippen einer
        # einzigen Zelle umgeht (ein anderer Zyklus bliebe bestehen).
        added = False
        for comp in cycle_components(inst, cycles):
            vids = cycle_no_good_vars(inst, encoding, comp,
                                      res["sample"], var_of)
            if vids:
                add_cycle_penalty(Q, vids, next_aux, cycle_penalty)
                added = True
        if not added:
            break
    res["qpu_us"] = qpu_us_total
    res["cycle_iterations"] = it
    res["first_iter_energies"] = first_energies
    res["first_iter_occurrences"] = first_occ
    return res


def solve_run_penalty_resilient(*args, retries=4, backoff_s=10.0, **kwargs):
    """solve_run_penalty mit Retry gegen transiente D-Wave-Cloud-Abbrueche
    (RemoteDisconnected/ConnectionError u.ae.). Ein einzelner Netzwerk-Hiccup
    soll einen langen Multi-Instanz-Lauf NICHT killen. Nur Verbindungs-/Timeout-
    Fehler werden gefangen (kein blindes except), exponentielles Backoff; nach
    `retries` Versuchen wird der Fehler durchgereicht. Verbrauchte QPU-Zeit eines
    fehlgeschlagenen Calls ist auf D-Wave-Seite ohnehin nicht abgerechnet."""
    import requests.exceptions as _rex
    last = None
    for attempt in range(1, retries + 1):
        try:
            return solve_run_penalty(*args, **kwargs)
        except (_rex.ConnectionError, _rex.Timeout, _rex.ChunkedEncodingError,
                ConnectionError, TimeoutError) as e:
            last = e
            if attempt == retries:
                break
            wait = backoff_s * attempt
            print(f"      [!] D-Wave-Verbindung abgebrochen "
                  f"({type(e).__name__}) - Retry {attempt}/{retries-1} "
                  f"in {wait:.0f}s ...", flush=True)
            time.sleep(wait)
    raise last

"""QA-Solver-Experiment (konsolidiert): EINE run.py fuer alle Groessen.

Profil-basierte Konfiguration: anhand inst.WIDTH wird automatisch ein
Parameter-Profil aus PROFILES ausgewaehlt. Per --KEY=VALUE Overrides
laesst sich jedes Feld spontan veraendern ohne Code-Aenderung.

Aufruf:
  python run.py <instance_path|WxH> [num_reads=...] [--no-filter]
                [--qubo=cell|edge] (Default: edge)
                [--A=X] [--B=Y] [--M=Z] [--num_runs=N]
                [--annealing_time_us=T] [--cs_prefactor=P]
                [--use_uniform_torque=true|false]
                [--cycles=none|penalty|classical] (Default: penalty)
                [--cycle_max_iter=N] [--cycle_penalty=X]
                [--num_spin_reversal_transforms=N] (Gauge-Averaging, 0=aus)
                [--pause=true] (Mid-Anneal-Pause) ODER
                [--reverse=true] (Reverse Annealing, SA-geseedet)
                [--anneal_s=0.4] [--pause_us=100] (fuer pause/reverse)

  Kurzform "WxH" (z.B. "6x6") expandiert zu
  data/WxH/normal/<DEFAULT_INSTANCE_VERSION[WxH]>.py.

  Zyklus-Behandlung (cell + edge):
    penalty   - CEGAR auf der QPU (Default): sample -> find_cycles ->
                add_cycle_penalty ins QUBO -> neu sampeln, bis zyklenfrei
                oder cycle_max_iter erreicht. No-Good pro einzelnem Zyklus
                (cell: Zell-Variablen, edge: aktive Kanten-Variablen).
    classical - QA-Sample fuer Statistik; bei Zyklen wird die finale Loesung
                klassisch mit solve_sat (SAT-CEGAR, garantiert zyklenfrei)
                berechnet.

Outputs (in results/qa_solver/<size>/<timestamp>/):
  - qa_<instance>.png
  - summary.json
  - analysis.json
"""
import sys
import os
import json
import time
import statistics
from datetime import datetime, date
from functools import partial
from importlib.metadata import version, PackageNotFoundError
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent.parent
SRC = ROOT / "src"
sys.path.insert(0, str(SRC / "sa"))
sys.path.insert(0, str(SRC / "sat"))
sys.path.insert(0, str(SRC / "qa"))
sys.path.insert(0, str(SRC / "heuristics"))
sys.path.insert(0, str(SRC))
sys.path.insert(0, str(ROOT / "experiments" / "analyses" / "solution_verifier"))

from dotenv import load_dotenv  # noqa: E402
load_dotenv(ROOT / ".env")

import dimod  # noqa: E402
import networkx as nx  # noqa: E402
from dwave.system import (  # noqa: E402
    DWaveSampler, FixedEmbeddingComposite)
from dwave.embedding.chain_strength import (  # noqa: E402
    uniform_torque_compensation)
from dwave.preprocessing import SpinReversalTransformComposite  # noqa: E402
from minorminer import find_embedding  # noqa: E402

from sa_solver_easy import load_instance  # noqa: E402
from sa_solver import find_cycles  # noqa: E402
from qubo import (  # noqa: E402
    qubo_stats, build_bqm_fixed, build_qubo, reconstruct,
    add_cycle_penalty, qubo_cell, qubo_edge, DEFAULT_ENCODING, ENCODINGS)
from solution_verifier import verify  # noqa: E402
from visualize import draw_instance  # noqa: E402
from benchmark_stats import classify_violation  # noqa: E402
from analyze import analyze_runs  # noqa: E402
from preprocessing import (  # noqa: E402
    endpoint_color_filter, manhattan_distance_filter,
    degree_consistency_filter, filter_stats)
import qpu_budget  # noqa: E402


SOLVER_NAME = "Advantage2_system1"
EMBEDDING_SEED = 42

# Kurzform "WxH" als Instanz-Argument -> data/WxH/normal/<version>.py
DEFAULT_INSTANCE_VERSION = {
    "4x4": "v1",
    "5x5": "v1",
    "6x6": "v4",
    "7x7": "v1",
}


def _resolve_instance_arg(arg):
    """Wenn arg eine Kurzform 'WxH' ist, expandiere zu
    data/WxH/normal/<DEFAULT_INSTANCE_VERSION[WxH]>.py. Sonst unveraendert."""
    if arg in DEFAULT_INSTANCE_VERSION:
        version = DEFAULT_INSTANCE_VERSION[arg]
        return str(ROOT / "data" / arg / "normal" / f"{version}.py")
    return arg

# Pro Encoding + Instanzgroesse: empirisch bewaehrte Parameter.
# Edge-Encoding hat KEINE Rosenberg-Aux, deshalb wird M ignoriert
# (auf 0 gesetzt, damit in Log/Summary erkennbar). A:B ist bei Edge
# 1:1 (H_deg und H_col gleich stark gewichtet).
PROFILES = {
    "cell": {
        "4x4": {
            "num_runs": 10,
            "num_reads": 1000,
            "A": 6.0, "B": 2.0, "M": 10.0,
            "annealing_time_us": 20,
            "use_uniform_torque": False,
            "cs_prefactor": 1.6,
        },
        "5x5": {
            "num_runs": 10,
            "num_reads": 1000,
            "A": 6.0, "B": 2.0, "M": 10.0,
            "annealing_time_us": 20,
            "use_uniform_torque": True,
            "cs_prefactor": 1.6,
        },
        "6x6": {
            "num_runs": 10,
            "num_reads": 1000,
            "A": 8.0, "B": 3.0, "M": 14.0,
            "annealing_time_us": 20,
            "use_uniform_torque": True,
            "cs_prefactor": 1.6,
        },
        "7x7": {
            "num_runs": 10,
            "num_reads": 1000,
            "A": 9.0, "B": 3.0, "M": 18.0,
            "annealing_time_us": 100,
            "use_uniform_torque": True,
            "cs_prefactor": 1.6,
        },
    },
    "edge": {
        "4x4": {
            "num_runs": 10,
            "num_reads": 1000,
            "A": 6.0, "B": 6.0, "M": 0.0,
            "annealing_time_us": 20,
            "use_uniform_torque": False,
            "cs_prefactor": 1.6,
        },
        "5x5": {
            "num_runs": 10,
            "num_reads": 1000,
            "A": 6.0, "B": 6.0, "M": 0.0,
            "annealing_time_us": 20,
            "use_uniform_torque": True,
            "cs_prefactor": 1.6,
        },
        "6x6": {
            "num_runs": 10,
            "num_reads": 1000,
            "A": 8.0, "B": 8.0, "M": 0.0,
            "annealing_time_us": 20,
            "use_uniform_torque": True,
            "cs_prefactor": 1.6,
        },
        "7x7": {
            "num_runs": 10,
            "num_reads": 1000,
            "A": 8.0, "B": 8.0, "M": 0.0,
            "annealing_time_us": 20,
            "use_uniform_torque": True,
            "cs_prefactor": 1.6,
        },
    },
}

DEFAULT_PROFILE = {
    "cell": {
        "num_runs": 10,
        "num_reads": 1000,
        "A": 6.0, "B": 2.0, "M": 10.0,
        "annealing_time_us": 20,
        "use_uniform_torque": True,
        "cs_prefactor": 1.6,
    },
    "edge": {
        "num_runs": 10,
        "num_reads": 1000,
        "A": 6.0, "B": 6.0, "M": 0.0,
        "annealing_time_us": 20,
        "use_uniform_torque": True,
        "cs_prefactor": 1.6,
    },
}


def _lib_version(pkg):
    try:
        return version(pkg)
    except PackageNotFoundError:
        return None


def _coerce(orig, value):
    if isinstance(orig, bool):
        return value.lower() in ("true", "1", "yes")
    if isinstance(orig, int) and not isinstance(orig, bool):
        return int(value)
    if isinstance(orig, float):
        return float(value)
    return value


def _parse_cli(argv):
    """Parsen: --no-filter (bool), --KEY=VALUE (overrides), Rest positional."""
    use_filter = True
    overrides = {}
    positional = []
    for a in argv:
        if a == "--no-filter":
            use_filter = False
        elif a.startswith("--") and "=" in a:
            k, v = a[2:].split("=", 1)
            overrides[k] = v
        else:
            positional.append(a)
    return use_filter, overrides, positional


def _categorize_violations(violations):
    cats = {"coverage": 0, "endpoint": 0, "degree": 0, "cycle": 0, "other": 0}
    for v in violations:
        k = classify_violation(v)
        cats[k] = cats.get(k, 0) + 1
    return cats


def _seed_initial_state(inst, encoding, sol, bqm_vars, allowed):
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


def _build_schedule(reverse, s, pause_us, ramp_us=20, quench_us=20):
    """anneal_schedule: forward-Pause (start s=0) oder reverse (start s=1).
    Rampe runter/hoch auf s, dort pause_us halten, dann zurueck auf s=1."""
    s0 = 1.0 if reverse else 0.0
    return [[0.0, s0],
            [float(ramp_us), s],
            [float(ramp_us + pause_us), s],
            [float(ramp_us + pause_us + quench_us), 1.0]]


def _run_sample(sampler, bqm, inst, encoding, allowed, sample_kwargs):
    """Ein QA-Sample-Call -> Ergebnis-dict (Energie, Loesung, Chain-Breaks).
    Private sample_kwargs-Keys (_reverse/_seed_sol) steuern Reverse Annealing
    und werden nicht an den Sampler durchgereicht."""
    kwargs = {k: v for k, v in sample_kwargs.items() if not k.startswith("_")}
    rev_schedule = sample_kwargs.get("_reverse")
    if rev_schedule is not None:
        kwargs["anneal_schedule"] = rev_schedule
        kwargs["initial_state"] = _seed_initial_state(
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
    }


def _embed_warm(bqm_p, base, prev_embedding, seed):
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


def _cycle_components(inst, cycles):
    """Zerlegt die von find_cycles gemeldeten Zyklus-Zellen [(x,y,c), ...]
    in zusammenhaengende Komponenten gleicher Farbe (Gitter-Nachbarschaft).
    Jede Komponente ist ein eigener Zyklus/Disconnect und bekommt ein
    eigenes No-Good."""
    remaining = set(cycles)
    components = []
    while remaining:
        x0, y0, c = remaining.pop()
        comp = [(x0, y0, c)]
        stack = [(x0, y0)]
        while stack:
            cx, cy = stack.pop()
            for (nx, ny) in inst.neighbors(cx, cy):
                if (nx, ny, c) in remaining:
                    remaining.discard((nx, ny, c))
                    comp.append((nx, ny, c))
                    stack.append((nx, ny))
        components.append(comp)
    return components


def _make_sampler(base, embedding, sample_kwargs):
    """FixedEmbeddingComposite, optional mit Spin-Reversal-Transforms
    umhuellt (wenn num_spin_reversal_transforms in sample_kwargs gesetzt
    ist). SRT laeuft die QPU pro Gauge erneut - die reads werden bei der
    sample_kwargs-Erstellung aufgeteilt, damit das Gesamt-QPU konstant bleibt."""
    sampler = FixedEmbeddingComposite(base, embedding=embedding)
    if sample_kwargs.get("num_spin_reversal_transforms", 0):
        sampler = SpinReversalTransformComposite(sampler)
    return sampler


def _cycle_no_good_vars(inst, encoding, comp, sample, var_of):
    """Variablen-IDs, deren gleichzeitiges 1-Sein genau diesen Zyklus
    darstellt - per No-Good (add_cycle_penalty) zu verbieten.
      cell: die (Zelle,Farbe)-Variablen der Zyklus-Zellen.
      edge: die im Sample aktiven (Kante,Farbe)-Variablen entlang des
            Zyklus (jede Gitterkante zwischen zwei Zyklus-Zellen einmal)."""
    if encoding == "cell":
        return [inst.variable_index(x, y, c) for (x, y, c) in comp]
    WIDTH = inst.WIDTH
    c = comp[0][2]
    comp_cells = {(x, y) for (x, y, _c) in comp}
    vids = []
    for (x, y, _c) in comp:
        a_idx = y * WIDTH + x
        for (nx, ny) in inst.neighbors(x, y):
            if (nx, ny) not in comp_cells:
                continue
            b_idx = ny * WIDTH + nx
            if b_idx <= a_idx:
                continue  # jede Kante nur einmal
            vid = var_of.get((a_idx, b_idx, c))
            if vid is not None and sample.get(vid, 0) == 1:
                vids.append(vid)
    return vids


def _solve_run_penalty(inst, encoding, A, B, M, allowed, base, init_embedding,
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
    for it in range(1, max_iter + 1):
        bqm_p = dimod.BinaryQuadraticModel.from_qubo(Q)
        if encoding == "cell":
            qubo_cell.fix_endpoints_cell(bqm_p, inst)
        if it > 1:
            embedding = _embed_warm(bqm_p, base, embedding, seed)
        sampler = _make_sampler(base, embedding, sample_kwargs)
        res = _run_sample(sampler, bqm_p, inst, encoding, allowed,
                          sample_kwargs)
        qpu_us_total += res["qpu_us"]
        cycles = find_cycles(inst, res["solution"])
        if not cycles:
            break
        # Pro EINZELNEM Zyklus (zusammenhaengende Komponente) ein No-Good.
        # Sonst verschmelzen mehrere getrennte Zyklen derselben Farbe zu
        # EINEM Produkt-Penalty, den der Annealer durch Kippen einer
        # einzigen Zelle umgeht (ein anderer Zyklus bliebe bestehen).
        added = False
        for comp in _cycle_components(inst, cycles):
            vids = _cycle_no_good_vars(inst, encoding, comp,
                                       res["sample"], var_of)
            if vids:
                add_cycle_penalty(Q, vids, next_aux, cycle_penalty)
                added = True
        if not added:
            break
    res["qpu_us"] = qpu_us_total
    res["cycle_iterations"] = it
    return res


def main():
    use_filter, overrides, positional = _parse_cli(sys.argv[1:])
    if not positional:
        print("Aufruf: python run.py <instance_path> [num_reads=...] "
              "[--no-filter] [--KEY=VALUE ...]")
        sys.exit(1)

    inst_arg = _resolve_instance_arg(positional[0])
    instance_version = Path(inst_arg).stem

    encoding = overrides.pop("qubo", DEFAULT_ENCODING)
    if encoding not in ENCODINGS:
        print(f"[X] Unbekanntes --qubo={encoding} (erlaubt: {ENCODINGS})")
        sys.exit(1)

    # Default: QPU-CEGAR (penalty) fuer BEIDE Encodings - der Annealer
    # behandelt Zyklen dynamisch. Per --cycles=classical stattdessen
    # klassischer SAT-Repair, --cycles=none schaltet Zyklus-Handling ab.
    cycle_mode = overrides.pop("cycles", "penalty")
    if cycle_mode not in ("none", "penalty", "classical"):
        print(f"[X] Unbekanntes --cycles={cycle_mode} "
              f"(erlaubt: none, penalty, classical)")
        sys.exit(1)
    cycle_max_iter = int(overrides.pop("cycle_max_iter", 5))
    _cp = overrides.pop("cycle_penalty", None)
    cycle_penalty = float(_cp) if _cp is not None else None
    # Spin-Reversal-Transforms (Gauge-Averaging): mittelt analoge Bias-Fehler
    # innerhalb derselben reads aus, kostet kein extra QPU. 0 = aus.
    num_srt = int(overrides.pop("num_spin_reversal_transforms", 0))
    # Anneal-Schedule: standard | pause (Mid-Anneal-Pause) | reverse (Reverse
    # Annealing, klassisch per SA geseedet). anneal_s = Halte-/Wendepunkt s,
    # pause_us = Haltedauer.
    reverse_mode = overrides.pop("reverse", "false").lower() in ("true", "1", "yes")
    pause_mode = overrides.pop("pause", "false").lower() in ("true", "1", "yes")
    anneal_s = float(overrides.pop("anneal_s", 0.4))
    pause_us = int(overrides.pop("pause_us", 100))

    token = os.environ.get("DWAVE_API_TOKEN")
    if not token or token == "PUT_YOUR_TOKEN_HERE":
        print("[X] DWAVE_API_TOKEN nicht gefunden.")
        sys.exit(1)

    inst = load_instance(inst_arg)
    size = f"{inst.WIDTH}x{inst.HEIGHT}"

    enc_profiles = PROFILES[encoding]
    if size in enc_profiles:
        profile = dict(enc_profiles[size])
        profile_source = f"{encoding}/{size}"
    else:
        profile = dict(DEFAULT_PROFILE[encoding])
        profile_source = (
            f"DEFAULT_PROFILE[{encoding}] (kein Eintrag fuer {size})")

    if len(positional) > 1:
        profile["num_reads"] = int(positional[1])

    unknown = []
    for k, v in overrides.items():
        if k in profile:
            profile[k] = _coerce(profile[k], v)
        else:
            unknown.append(k)
    for k in unknown:
        print(f"[!] Unbekannter Override-Key --{k} (ignoriert)")

    A = profile["A"]
    B = profile["B"]
    M = profile["M"]
    NUM_RUNS = profile["num_runs"]
    NUM_READS = profile["num_reads"]
    ANNEALING_TIME_US = profile["annealing_time_us"]
    USE_UNIFORM_TORQUE = profile["use_uniform_torque"]
    CS_PREFACTOR = profile["cs_prefactor"]
    CYCLE_PENALTY = cycle_penalty if cycle_penalty is not None else A

    RESULTS_DIR = ROOT / "results" / "qa_solver" / size / instance_version / encoding
    RUN_DIR = RESULTS_DIR / datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
    RUN_DIR.mkdir(parents=True, exist_ok=True)

    print(f"Instanz: {inst_arg} ({size}, {inst.NUM_COLORS} Farben)")
    print(f"Output:  {RUN_DIR}")
    print(f"Profil:  {profile_source}")
    if overrides:
        print(f"Overrides: "
              f"{ {k: v for k, v in overrides.items() if k not in unknown} }")
    print(f"Encoding: {encoding}")
    print(f"Penalty: A={A}, B={B}, M={M}")
    if cycle_mode != "none":
        extra = (f", penalty={CYCLE_PENALTY}"
                 if cycle_mode == "penalty" else "")
        print(f"Cycles:  {cycle_mode} (max_iter={cycle_max_iter}{extra})")
    print(f"QA:      solver={SOLVER_NAME}, "
          f"num_reads={NUM_READS}, num_runs={NUM_RUNS}, "
          f"anneal={ANNEALING_TIME_US}us")
    if USE_UNIFORM_TORQUE:
        print(f"Chain:   uniform_torque_compensation"
              f"(prefactor={CS_PREFACTOR})")
    else:
        print("Chain:   auto (D-Wave Default)")

    if use_filter:
        allowed = endpoint_color_filter(inst)
        allowed = manhattan_distance_filter(inst, allowed)
        allowed = degree_consistency_filter(inst, allowed)
        fstats = filter_stats(inst, allowed)
        print(f"Filter:  endpoint+manhattan+degree_consistency "
              f"({fstats['n_variables_before']} -> "
              f"{fstats['n_variables_after']} Vars, "
              f"Suchraum {fstats['search_space_before']:.2e} -> "
              f"{fstats['search_space_after']:.2e})")
    else:
        allowed = None
        fstats = None
        print("Filter:  deaktiviert (--no-filter)")

    qstats = qubo_stats(inst, encoding=encoding, A=A, B=B, M=M,
                        allowed=allowed)
    bqm = build_bqm_fixed(inst, encoding=encoding, A=A, B=B, M=M,
                          allowed=allowed)
    print(f"QUBO:    {len(bqm.variables)} Variablen, "
          f"{len(bqm.quadratic)} quadratische Terme")

    print(f"\nVerbinde zu DWaveSampler ({SOLVER_NAME})...")
    base = DWaveSampler(token=token, solver=SOLVER_NAME)
    qpu_solver_name = base.solver.name
    topology = base.properties.get("topology", {}).get("type", "?")
    print(f"  Solver: {qpu_solver_name}  (topology: {topology})")

    print(f"  Suche Embedding (seed={EMBEDDING_SEED})...")
    source = nx.Graph()
    source.add_nodes_from(bqm.variables)
    source.add_edges_from(bqm.quadratic.keys())
    t_emb = time.time()
    embedding = find_embedding(
        source, base.edgelist,
        tries=20, chainlength_patience=10, random_seed=EMBEDDING_SEED)
    emb_wall = time.time() - t_emb
    if not embedding:
        print("[X] Embedding konnte nicht gefunden werden.")
        sys.exit(1)
    missing = set(bqm.variables) - set(embedding.keys())
    if missing:
        print(f"[X] {len(missing)} Variablen unembedded: "
              f"{sorted(missing)[:10]}...")
        sys.exit(1)
    chain_lengths = [len(v) for v in embedding.values()]
    emb_qubits = sum(chain_lengths)
    emb_chains = len(chain_lengths)
    emb_max_chain = max(chain_lengths)
    emb_mean_chain = emb_qubits / emb_chains
    print(f"  Embedding: {emb_qubits} phys. Qubits, {emb_chains} Chains, "
          f"max={emb_max_chain}, mean={emb_mean_chain:.2f}  "
          f"({emb_wall*1000:.0f} ms)")

    sample_kwargs = {"num_reads": NUM_READS}
    if reverse_mode:
        from sa_solver_easy import solve as _sa_solve
        print("Anneal:  reverse - klassischer SA-Seed...")
        seed_sol, _, _ = _sa_solve(inst, num_reads=1000, num_sweeps=2000,
                                   A=A, B=B, M=M, allowed=allowed,
                                   encoding=encoding)
        sample_kwargs["_reverse"] = _build_schedule(True, anneal_s, pause_us)
        sample_kwargs["_seed_sol"] = seed_sol
        print(f"Anneal:  reverse (s={anneal_s}, pause={pause_us}us, SA-Seed)")
    elif pause_mode:
        sample_kwargs["anneal_schedule"] = _build_schedule(
            False, anneal_s, pause_us)
        print(f"Anneal:  pause (s={anneal_s}, pause={pause_us}us)")
    else:
        sample_kwargs["annealing_time"] = ANNEALING_TIME_US
    if USE_UNIFORM_TORQUE:
        sample_kwargs["chain_strength"] = partial(
            uniform_torque_compensation, prefactor=CS_PREFACTOR)
    if num_srt > 0 and not reverse_mode:
        # reads auf die Gauges aufteilen -> Gesamt-QPU bleibt konstant
        sample_kwargs["num_reads"] = max(1, NUM_READS // num_srt)
        sample_kwargs["num_spin_reversal_transforms"] = num_srt
        print(f"Gauge:   {num_srt} Spin-Reversal-Transforms "
              f"({sample_kwargs['num_reads']} reads/Gauge)")

    sampler = _make_sampler(base, embedding, sample_kwargs)

    runs = []
    best_energy = float("inf")
    best_solution = None
    best_violations = []
    t_start = time.time()

    for r in range(NUM_RUNS):
        t0 = time.time()
        if cycle_mode == "penalty":
            res = _solve_run_penalty(
                inst, encoding, A, B, M, allowed, base, embedding,
                sample_kwargs, CYCLE_PENALTY, cycle_max_iter, EMBEDDING_SEED)
        else:
            res = _run_sample(sampler, bqm, inst, encoding, allowed,
                              sample_kwargs)
        wall = time.time() - t0

        solution = res["solution"]
        energy = res["energy"]
        qpu_us = res["qpu_us"]
        cycle_iters = res.get("cycle_iterations")
        repaired = False

        if cycle_mode == "classical" and find_cycles(inst, solution):
            try:
                from sat_solver import solve_sat
                sat_sol, _, sat_iters = solve_sat(inst)
            except ImportError:
                print("  [!] python-sat nicht installiert - kein SAT-Repair")
                sat_sol = None
            if sat_sol:
                solution = sat_sol
                repaired = True
                cycle_iters = sat_iters

        violations = verify(inst, solution)
        cats = _categorize_violations(violations)
        valid = len(violations) == 0
        star = " ★" if energy < best_energy else "  "
        if valid:
            marker = "OK"
        else:
            marker = (f"{len(violations)}V: "
                      f"cov={cats['coverage']} ep={cats['endpoint']} "
                      f"deg={cats['degree']} cyc={cats['cycle']}")
        extra = f"  cyc_iter={cycle_iters}" if cycle_iters is not None else ""
        if repaired:
            extra += " [SAT-repariert]"
        print(f"  Run {r+1:>3}/{NUM_RUNS}  E={energy:>8.0f}{star}  "
              f"qpu={qpu_us/1000:>6.0f}ms  cbf={res['cbf_max']*100:>4.1f}%  "
              f"[{marker}]{extra}")

        runs.append({
            "run_index": r + 1,
            "energy": energy,
            "wall_seconds": wall,
            "qpu_access_us": qpu_us,
            "chain_break_fraction_best": res["cbf_best"],
            "chain_break_fraction_mean": res["cbf_mean"],
            "chain_break_fraction_max": res["cbf_max"],
            "num_reads_effective": res["num_reads_effective"],
            "valid": valid,
            "n_violations": len(violations),
            "violation_categories": cats,
            "cycle_iterations": cycle_iters,
            "repaired_by_sat": repaired,
        })

        if energy < best_energy:
            best_energy = energy
            best_solution = solution
            best_violations = violations

        qpu_budget.update(
            ROOT, qpu_us, qpu_solver_name,
            RUN_DIR, num_calls=res.get("cycle_iterations") or 1)

    total_wall = time.time() - t_start
    valid_runs = sum(1 for r in runs if r["valid"])
    total_qpu_us = sum(r["qpu_access_us"] for r in runs)
    mean_energy = statistics.mean(r["energy"] for r in runs)
    status = ("OK" if not best_violations
              else f"X {len(best_violations)} Verstoesse")

    print()
    print(f"  Beste Energie:  {best_energy:.2f}  "
          f"(Mittel {mean_energy:.2f})")
    print(f"  Erfolgsrate:    {valid_runs}/{NUM_RUNS} "
          f"= {valid_runs/NUM_RUNS*100:.1f}%")
    print(f"  QPU gesamt:     {total_qpu_us/1000:.2f} ms")
    print(f"  Wall gesamt:    {total_wall:.2f} s")

    budget_state = qpu_budget.load(ROOT)
    print(f"  {qpu_budget.format_summary(budget_state)}")

    safe = Path(inst_arg).stem
    out = RUN_DIR / f"qa_{safe}.png"
    draw_instance(
        inst=inst,
        solution=best_solution,
        title=(f"QA auf {inst_arg} - best E={best_energy:.0f}  "
               f"({valid_runs}/{NUM_RUNS} OK)  [{status}]"),
        out_path=str(out),
        show=False,
    )

    if cycle_mode == "penalty":
        techniques = ["FixedEmbeddingComposite (warm-restart)",
                      "add_cycle_penalty (CEGAR-QPU)"]
    else:
        techniques = ["FixedEmbeddingComposite"]
        if cycle_mode == "classical":
            techniques.append("SAT-CEGAR-Repair (solve_sat)")
    if USE_UNIFORM_TORQUE:
        techniques.append("uniform_torque_compensation")
    if use_filter:
        techniques.append("preprocessing_filter")

    summary = {
        "metadata": {
            "experiment_name": f"qa_{safe}",
            "date": str(date.today()),
            "timestamp": datetime.now().isoformat(timespec="seconds"),
            "solver": "QuantumAnnealing",
            "library": "dwave-system",
            "library_version": _lib_version("dwave-system"),
            "encoding": encoding,
            "qpu_solver": qpu_solver_name,
            "qpu_topology": topology,
            "source_module": "experiments/analyses/qa_solver/run.py",
            "profile_size": size,
            "profile_source": profile_source,
            "overrides_applied": {
                k: overrides[k] for k in overrides if k not in unknown},
            "techniques": techniques,
        },
        "instance": {
            "name": safe,
            "grid_width": inst.WIDTH,
            "grid_height": inst.HEIGHT,
            "num_colors": inst.NUM_COLORS,
            "num_cells": inst.WIDTH * inst.HEIGHT,
            "num_endpoints": qstats["num_endpoints"],
            "num_free_cells": qstats["num_free_cells"],
            "source": str(inst_arg),
        },
        "qubo": {
            "num_logical_variables": qstats["num_logical_variables"],
            "num_logical_variables_used":
                qstats.get("num_logical_variables_used"),
            "num_aux_variables": qstats["num_aux_variables"],
            "num_total_variables": qstats["num_total_variables"],
            "num_quadratic_terms": qstats["num_quadratic_terms"],
            "num_linear_terms": qstats["num_linear_terms"],
            "qubo_density": qstats["qubo_density"],
            "num_variables_after_fixing": len(bqm.variables),
            "num_quadratic_after_fixing": len(bqm.quadratic),
        },
        "preprocessing": {
            "filter_used": use_filter,
            "filter_type": (
                "endpoint+manhattan+degree_consistency"
                if use_filter else None),
            "n_variables_before":
                fstats["n_variables_before"] if fstats else None,
            "n_variables_after":
                fstats["n_variables_after"] if fstats else None,
            "reduction_factor":
                fstats["reduction_factor"] if fstats else 1.0,
            "search_space_before":
                fstats["search_space_before"] if fstats else None,
            "search_space_after":
                fstats["search_space_after"] if fstats else None,
        },
        "hyperparameters": {
            "A": A, "B": B, "M": M,
            "num_reads": NUM_READS,
            "num_runs": NUM_RUNS,
            "annealing_time_us": ANNEALING_TIME_US,
            "anneal_mode": ("reverse" if reverse_mode
                            else "pause" if pause_mode else "standard"),
            "anneal_s": (anneal_s if (reverse_mode or pause_mode) else None),
            "pause_us": (pause_us if (reverse_mode or pause_mode) else None),
            "use_uniform_torque": USE_UNIFORM_TORQUE,
            "cs_prefactor": CS_PREFACTOR if USE_UNIFORM_TORQUE else None,
            "num_spin_reversal_transforms": num_srt,
            "solver_requested": SOLVER_NAME,
            "solver_used": qpu_solver_name,
            "embedding_seed": EMBEDDING_SEED,
            "cycle_mode": cycle_mode,
            "cycle_max_iter": (cycle_max_iter if cycle_mode != "none"
                               else None),
            "cycle_penalty": (CYCLE_PENALTY if cycle_mode == "penalty"
                              else None),
        },
        "embedding": {
            "qubits": emb_qubits,
            "chains": emb_chains,
            "max_chain_length": emb_max_chain,
            "mean_chain_length": emb_mean_chain,
            "find_embedding_wall_seconds": emb_wall,
            "reused_across_runs": cycle_mode != "penalty",
        },
        "aggregate": {
            "best_energy": best_energy,
            "mean_energy": mean_energy,
            "valid_runs": valid_runs,
            "total_runs": NUM_RUNS,
            "success_rate": valid_runs / NUM_RUNS,
            "total_qpu_us": total_qpu_us,
            "total_wall_seconds": total_wall,
            "mean_qpu_us": total_qpu_us / NUM_RUNS,
            "mean_wall_seconds": total_wall / NUM_RUNS,
        },
        "per_run": runs,
        "best_solution": {
            f"{x},{y}": int(c) for (x, y), c in best_solution.items()
        },
        "best_violations": best_violations,
    }
    (RUN_DIR / "summary.json").write_text(
        json.dumps(summary, indent=2), encoding="utf-8")

    analysis = analyze_runs(runs, best_energy)
    (RUN_DIR / "analysis.json").write_text(
        json.dumps(analysis, indent=2), encoding="utf-8")

    print(f"\nGespeichert: {out}")
    print(f"Summary:     {RUN_DIR / 'summary.json'}")
    print(f"Analysis:    {RUN_DIR / 'analysis.json'}")


if __name__ == "__main__":
    main()

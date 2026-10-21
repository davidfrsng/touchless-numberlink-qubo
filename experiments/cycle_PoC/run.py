"""Zyklus-PoC (RQ4): zeigt, dass die Zyklusbehandlung (CEGAR) noetig ist.

Instanz: data/6x5/normal/v1.py (selbst erstellt). Per SAT-Aufzaehlung hat das
Cell-QUBO genau zwei Grundzustaende (die Loesung und eine Konfiguration mit
Zyklus), das Edge-QUBO neun (Loesung, 4 mit Zyklus, 4 relaxiert). Ein Zyklus
liegt also auf derselben Energie wie die Loesung.

Korrigierte CEGAR-Schleife pro Run (wie final_experiment, METHODS.md Abschnitt 7):
  sample -> alle Reads mit E <= E_min + eps (Grundzustands-Reads)
    keiner                      -> no_ground_state (Run scheitert, kein Retry)
    einer davon gueltig         -> solved
    sonst echte Zyklen gefunden -> je Zyklus ein H_cycle-Term (P = A,
                                   Rosenberg-Kaskade M_ros = 2P), neu sampeln
    sonst                       -> ground_state_invalid_no_cycle
  nach cycle_max_iter Iterationen ohne Erfolg -> cegar_exhausted
Kontrolle pro Run (gepaart): Iteration 1 ist derselbe Aufruf; danach macht die
Kontrolle jede Iteration, die CEGAR macht, auf dem Basis-QUBO ohne Zyklus-Terme
(SA: gleicher Seed, QA: Warmstart-Re-Embedding), bis sie selbst geloest hat.
  Hauptmetrik "Antwort gueltig": CEGAR = geloest; Kontrolle = der Read mit der
  niedrigsten Energie ueber ihre Iterationen ist gueltig (reines QUBO-Loesen)
  Nebenmetrik "gueltiger Read gefunden": Kontrolle hat in irgendeiner Iteration
  einen gueltigen Read bei E_min (Verifizieren + Neu-Sampeln ohne Terme)
  Test: exakter McNemar-Test ueber die Runs.

Aufruf:
  python run.py [instance_path] [--qubo=cell|edge] [--solver=sa|qa]
                [--num_runs=N] [--cycle_max_iter=N] [--seed_base=N]
                [--sa_reads=R] [--sa_sweeps=S] [--qa_reads=R]
                [--annealing_time_us=T] [--cs_prefactor=P]
                [--A=X] [--B=Y] [--M=Z] [--no-filter] [--mock-qpu]

  Default: data/6x5/normal/v1.py, --qubo=cell, --solver=sa.
  QA braucht die Umgebungsvariable DWAVE_API_TOKEN (keine .env).
  --mock-qpu ersetzt die QPU durch einen Simulator (nur zum Testen, kein Budget).
  Kontrollmessung (Basis-QUBO vs. QUBO mit Zyklus-Term): control.py.

Output (results/cycle_PoC/<size>/<instance>/<encoding>_<solver>/<timestamp>/):
  - summary.json   Parameter + pro Run jede CEGAR-Iteration (keine Analyse)
"""
import sys
import os
import json
import time
import contextlib
import io
from collections import Counter
from datetime import datetime, date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
SRC = ROOT / "src"
sys.path.insert(0, str(SRC / "sa"))
sys.path.insert(0, str(SRC / "sat"))
sys.path.insert(0, str(SRC / "qa"))
sys.path.insert(0, str(SRC / "heuristics"))
sys.path.insert(0, str(SRC))
sys.path.insert(0, str(ROOT / "experiments" / "solution_verifier"))

import dimod  # noqa: E402
import networkx as nx  # noqa: E402
from minorminer import find_embedding  # noqa: E402
from dwave.samplers import SimulatedAnnealingSampler  # noqa: E402
from sa_solver_easy import load_instance  # noqa: E402
from qubo import (  # noqa: E402
    qubo_stats, build_qubo, reconstruct, theoretical_min_energy,
    add_cycle_penalty, qubo_cell, qubo_edge, ENCODINGS)
from qubo.cycles import find_genuine_cycles  # noqa: E402
from sat_solver import solve_sat  # noqa: E402
from solution_verifier import verify  # noqa: E402
from preprocessing import (  # noqa: E402
    endpoint_color_filter, manhattan_distance_filter,
    degree_consistency_filter, filter_stats)
from benchmark_stats import categorize_violations  # noqa: E402
from experiment_utils import parse_cli, coerce, lib_version  # noqa: E402
from scipy.stats import binomtest  # noqa: E402

DEFAULT_INSTANCE = "data/6x5/normal/v1.py"
SOLVERS = ("sa", "qa")
SOLVER_NAME = "Advantage2_system1"
GS_EPS = 1e-6
SEED_ITER_STRIDE = 1000          # SA-Seed in Iteration i: seed_base + r + 1000(i-1)
EMBEDDING_SEEDS = [0, 1, 2, 3, 4]
EMB_TRIES, EMB_PATIENCE, EMB_TIMEOUT_S = 20, 30, 100

# Parameter wie im final_experiment (Thesis-Tuning; Reads wie im Hauptlauf:
# QA 1000, SA 100; Annealing-Zeit hier fest 400 us, per --annealing_time_us aenderbar).
# Zyklus-Gewicht P = A, Kaskade M_ros = 2P (fest in add_cycle_penalty).
DEFAULT_PROFILE = {
    "cell": {"A": 2.0, "B": 1.0, "M": 4.0, "cs_prefactor": 1.2},
    "edge": {"A": 1.0, "B": 1.0, "M": 0.0, "cs_prefactor": 1.6},
}
COMMON_PROFILE = {
    "num_runs": 100, "cycle_max_iter": 5, "seed_base": 42,
    "sa_reads": 100, "sa_sweeps": 32000,
    "qa_reads": 1000, "annealing_time_us": 400,
}


class BugAbort(Exception):
    """Mathematisch unmoeglicher Zustand -> Code-Fehler, Lauf sofort stoppen."""


def classify_ground_state(inst, encoding, sample, allowed, var_of):
    """Dekodiert einen Grundzustands-Read und ordnet ihn ein:
    valid / cyclic / relaxed. Alles andere bei E_min ist ein BUG."""
    board = reconstruct(inst, sample, encoding=encoding, allowed=allowed)
    viol = verify(inst, board)
    cats = categorize_violations(viol)
    if not viol:
        return "valid", cats, [], board
    cycles = find_genuine_cycles(inst, encoding, board=board, sample=sample,
                                 var_of=var_of)
    if encoding == "cell":
        # Bei E_min sind alle statischen Constraints erfuellt -> nur Zyklen.
        if cats["coverage"] or cats["endpoint"] or cats["degree"] \
                or cats["other"] or not cycles:
            raise BugAbort(f"cell-Read bei E_min mit {cats}, "
                           f"{len(cycles)} echten Zyklen: {viol}")
    else:
        if cats["coverage"] or cats["endpoint"] or cats["other"] \
                or (not cycles and not cats["degree"]):
            raise BugAbort(f"edge-Read bei E_min mit {cats}, "
                           f"{len(cycles)} echten Zyklen: {viol}")
    return ("cyclic" if cycles else "relaxed"), cats, cycles, board


def classify_all_reads(inst, encoding, ss, allowed, var_of, n_logical,
                       targets=None):
    """M0 ueber ALLE Reads (beliebige Energie), per num_occurrences:
    reads_with_forbidden_cycle  enthaelt einen der verbotenen Zyklen (targets,
                                Schluessel (Farbe, frozenset(var_ids)))
    reads_with_genuine_cycle    enthaelt irgendeinen echten Zyklus
    reads_with_cycle_violation  Zyklus/Disconnect-Meldung des Verifiers (zaehlt
                                auch Bruchstuecke mit -> als Metrik ungeeignet)
    reads_valid                 gueltige Loesung"""
    order = list(ss.variables)
    logical = [j for j, v in enumerate(order) if v < n_logical]
    groups = {}
    for i, occ in enumerate(ss.record.num_occurrences):
        key = ss.record.sample[i, logical].tobytes()
        if key in groups:
            groups[key][1] += int(occ)
        else:
            groups[key] = [i, int(occ)]
    out = {"reads_valid": 0, "reads_with_genuine_cycle": 0,
           "reads_with_cycle_violation": 0}
    if targets is not None:
        out["reads_with_forbidden_cycle"] = 0
    for i, occ in groups.values():
        sample = dict(zip(order, (int(b) for b in ss.record.sample[i])))
        board = reconstruct(inst, sample, encoding=encoding, allowed=allowed)
        viol = verify(inst, board)
        if not viol:
            out["reads_valid"] += occ
            continue
        if categorize_violations(viol)["cycle"]:
            out["reads_with_cycle_violation"] += occ
        cyc = find_genuine_cycles(inst, encoding, board=board, sample=sample,
                                  var_of=var_of)
        if cyc:
            out["reads_with_genuine_cycle"] += occ
        if targets is not None and any(
                (c["color"], frozenset(c["var_ids"])) in targets for c in cyc):
            out["reads_with_forbidden_cycle"] += occ
    return out


def evaluate_sampleset(inst, encoding, bqm, ss, e_min, allowed, var_of,
                       n_logical, targets=None):
    """Wertet ALLE Reads aus: Energien auf dem logischen BQM, Grundzustands-
    Reads per num_occurrences gezaehlt, jeder verschiedene Grundzustand
    (gleiche logische Belegung) einmal dekodiert und verifiziert."""
    energies = bqm.energies(ss)
    occ = ss.record.num_occurrences
    n_reads = int(occ.sum())
    if (energies < e_min - GS_EPS).any():
        raise BugAbort(f"Energie {float(energies.min())} < E_min {e_min}")
    order = list(ss.variables)
    logical = [v for v in order if v < n_logical]
    distinct = {}
    for i in range(len(energies)):
        if energies[i] > e_min + GS_EPS:
            continue
        sample = dict(zip(order, (int(b) for b in ss.record.sample[i])))
        key = tuple(sample[v] for v in logical)
        if key in distinct:
            distinct[key]["occ"] += int(occ[i])
        else:
            distinct[key] = {"occ": int(occ[i]), "sample": sample}
    reads = Counter()
    states = Counter()
    relaxation_reads = 0
    cycles = {}
    gs_reads = []
    for d in distinct.values():
        cls, cats, cyc, board = classify_ground_state(
            inst, encoding, d["sample"], allowed, var_of)
        reads[cls] += d["occ"]
        states[cls] += 1
        if cats["degree"]:
            relaxation_reads += d["occ"]
        for c in cyc:
            cycles.setdefault((c["color"], frozenset(c["var_ids"])), c)
        gs_reads.append({
            "occurrences": d["occ"], "class": cls,
            "violation_categories": cats,
            "cycles": [{"color": c["color"], "r": c["r"], "cells": c["cells"]}
                       for c in cyc],
        })
    best_i = int(energies.argmin())
    best_sample = dict(zip(order, (int(b) for b in ss.record.sample[best_i])))
    best_board = reconstruct(inst, best_sample, encoding=encoding,
                             allowed=allowed)
    best_viol = verify(inst, best_board)
    n_gs = sum(d["occ"] for d in distinct.values())
    return {
        "num_reads": n_reads,
        **classify_all_reads(inst, encoding, ss, allowed, var_of, n_logical,
                             targets),
        "energy_best": float(energies.min()),
        "energy_mean": float(energies.mean()),
        "energy_max": float(energies.max()),
        "n_reads_at_E_min": n_gs,
        "p_gs": n_gs / n_reads if n_reads else 0.0,
        "reads_at_E_min": {k: reads.get(k, 0)
                           for k in ("valid", "cyclic", "relaxed")},
        "distinct_ground_states": {k: states.get(k, 0)
                                   for k in ("valid", "cyclic", "relaxed")},
        "relaxation_violation_at_ground_state": relaxation_reads,
        "best_read_valid": not best_viol,
        "best_read_violation_categories": categorize_violations(best_viol),
        "ground_state_reads": gs_reads,
        "_cycles": list(cycles.values()),
        "_best_board": best_board,
    }


def to_bqm(Q, inst, encoding):
    bqm = dimod.BinaryQuadraticModel.from_qubo(Q)
    if encoding == "cell":
        qubo_cell.fix_endpoints_cell(bqm, inst)
    return bqm


def chain_lengths(embedding):
    lens = [len(c) for c in embedding.values()]
    return {"physical_qubits": sum(lens), "max_chain_length": max(lens),
            "mean_chain_length": sum(lens) / len(lens)}


def embed_best(bqm, edgelist):
    """Bestes Embedding ueber EMBEDDING_SEEDS (min max_chain, dann Qubits)."""
    source = nx.Graph()
    source.add_nodes_from(bqm.variables)
    source.add_edges_from(bqm.quadratic.keys())
    best = None
    for seed in EMBEDDING_SEEDS:
        emb = find_embedding(source, edgelist, tries=EMB_TRIES,
                             chainlength_patience=EMB_PATIENCE,
                             timeout=EMB_TIMEOUT_S, random_seed=seed)
        if not emb or set(bqm.variables) - set(emb):
            continue
        st = chain_lengths(emb)
        lens = [len(c) for c in emb.values()]
        std = (sum((n - st["mean_chain_length"]) ** 2 for n in lens) / len(lens)) ** 0.5
        # wie im Hauptlauf: max. Chain -> Streuung -> Qubits
        key = (st["max_chain_length"], std, st["physical_qubits"])
        if best is None or key < best[0]:
            best = (key, emb, seed)
    if best is None:
        return None, None
    return best[1], best[2]


def main():
    use_filter, overrides, positional = parse_cli(sys.argv[1:])
    mock = "--mock-qpu" in positional
    positional = [a for a in positional if not a.startswith("--")]
    inst_arg = positional[0] if positional else str(ROOT / DEFAULT_INSTANCE)
    encoding = overrides.pop("qubo", "cell")
    solver = overrides.pop("solver", "sa")
    if encoding not in ENCODINGS or solver not in SOLVERS:
        print(f"[X] --qubo muss in {ENCODINGS}, --solver in {SOLVERS} sein")
        sys.exit(1)

    profile = {**COMMON_PROFILE, **DEFAULT_PROFILE[encoding]}
    unknown = []
    for k, v in overrides.items():
        if k in profile:
            profile[k] = coerce(profile[k], v)
        else:
            unknown.append(k)
    for k in unknown:
        print(f"[!] Unbekannter Override-Key --{k} (ignoriert)")
    A, B, M = profile["A"], profile["B"], profile["M"]
    CYCLE_PENALTY = A
    NUM_RUNS = profile["num_runs"]
    MAX_ITER = profile["cycle_max_iter"]

    inst = load_instance(inst_arg)
    size = f"{inst.WIDTH}x{inst.HEIGHT}"
    safe = Path(inst_arg).stem
    RUN_DIR = (ROOT / "results" / "cycle_PoC" / size / safe /
               f"{encoding}_{solver}{'_mock' if mock and solver == 'qa' else ''}" /
               datetime.now().strftime("%Y-%m-%d_%H-%M-%S"))
    RUN_DIR.mkdir(parents=True, exist_ok=True)

    print(f"Instanz:  {inst_arg} ({size}, {inst.NUM_COLORS} Farben)")
    print(f"Output:   {RUN_DIR}")
    print(f"Arm:      {encoding} / {solver.upper()}")
    print(f"Penalty:  A={A}, B={B}, M={M}, P={CYCLE_PENALTY}, M_ros={2 * CYCLE_PENALTY}")
    if solver == "sa":
        print(f"SA:       {profile['sa_reads']} reads x {profile['sa_sweeps']} "
              f"sweeps, {NUM_RUNS} Runs, max {MAX_ITER} CEGAR-Iterationen")
    else:
        print(f"QA:       {profile['qa_reads']} reads, anneal "
              f"{profile['annealing_time_us']} us, cs={profile['cs_prefactor']}, "
              f"{NUM_RUNS} Runs, max {MAX_ITER} CEGAR-Iterationen")

    # Preprocessing + SAT-Referenz + E_min
    if use_filter:
        allowed = endpoint_color_filter(inst)
        allowed = manhattan_distance_filter(inst, allowed)
        allowed = degree_consistency_filter(inst, allowed)
        fstats = filter_stats(inst, allowed)
    else:
        allowed, fstats = None, None
    with contextlib.redirect_stdout(io.StringIO()):
        ref, _, _ = solve_sat(inst)
    if ref is None or verify(inst, ref):
        print("[X] SAT-Referenz fehlt oder ist ungueltig")
        sys.exit(2)
    if allowed is not None and any(c not in allowed[p] for p, c in ref.items()):
        print("[X] Preprocessing entfernt die Referenzloesung (unsound)")
        sys.exit(2)
    if encoding == "cell" and M < 4 * B:
        print(f"[X] Penalty-Schranke verletzt: M={M} < 4B={4 * B}")
        sys.exit(2)

    Q_base, next_aux_base = build_qubo(inst, encoding=encoding, A=A, B=B, M=M,
                                       allowed=allowed)
    bqm_base = to_bqm(Q_base, inst, encoding)
    e_min = theoretical_min_energy(bqm_base, inst, encoding, ref, allowed)
    var_of = (qubo_edge.enumerate_edge_vars(inst, allowed)
              if encoding == "edge" else None)
    n_logical = next_aux_base[0] if encoding == "edge" else \
        inst.WIDTH * inst.HEIGHT * inst.NUM_COLORS
    qstats = qubo_stats(inst, encoding=encoding, A=A, B=B, M=M, allowed=allowed)
    print(f"QUBO:     {len(bqm_base.variables)} Variablen, "
          f"{len(bqm_base.quadratic)} quadratische Terme, E_min={e_min}")

    # QA: Sampler + Embedding (0 QPU), Token nur aus der Umgebungsvariable
    base = embedding0 = emb_seed = qpu_solver = None
    if solver == "qa":
        from final_experiment import budget  # Paper-Budget: 50 h bis 31.10.
        from final_experiment.embed import make_base_sampler, reembed_warm
        from dwave.embedding.chain_strength import uniform_torque_compensation
        from sampling import make_sampler
        token = os.environ.get("DWAVE_API_TOKEN")
        if not mock:
            budget.check_valid()
            if not token:
                print("[X] DWAVE_API_TOKEN ist nicht gesetzt.")
                sys.exit(1)
        print(f"\nVerbinde zu {'MockDWaveSampler' if mock else SOLVER_NAME}...")
        base = make_base_sampler(mock, token)
        qpu_solver = "MockDWaveSampler" if mock else base.solver.name
        embedding0, emb_seed = embed_best(bqm_base, base.edgelist)
        if embedding0 is None:
            print("[X] Kein Embedding gefunden")
            sys.exit(1)
        print(f"Embedding: seed={emb_seed} {chain_lengths(embedding0)}")

    def sample_once(bqm, r, it, emb):
        """Ein Sample-Aufruf (SA: Seed seed_base + r + 1000(it-1), in beiden
        Zweigen gleich; QA: ab Iteration 2 Warmstart-Re-Embedding vom bisherigen
        Embedding des Zweigs). -> (SampleSet, Record, Embedding)"""
        rec = {"iteration": it, "qubo_variables": len(bqm.variables),
               "qubo_quadratic_terms": len(bqm.quadratic)}
        t0 = time.time()
        if solver == "sa":
            seed = profile["seed_base"] + r + SEED_ITER_STRIDE * (it - 1)
            ss = SimulatedAnnealingSampler().sample(
                bqm, num_reads=profile["sa_reads"],
                num_sweeps=profile["sa_sweeps"], seed=seed)
            rec["seed"] = seed
        else:
            if it > 1:
                emb, _meta = reembed_warm(bqm, emb, base.edgelist, emb_seed)
                if emb is None:
                    raise RuntimeError("Re-Embedding fehlgeschlagen")
            # SPIN-Form wie im Composite/Thesis-Tuning (BINARY waere 4x)
            cs = uniform_torque_compensation(
                bqm.spin, prefactor=profile["cs_prefactor"])
            ss = make_sampler(base, emb, {}).sample(
                bqm, num_reads=profile["qa_reads"],
                annealing_time=profile["annealing_time_us"],
                chain_strength=cs, auto_scale=True, answer_mode="raw")
            ss.resolve()
            timing = ss.info.get("timing", {})
            qpu_us = int(timing.get("qpu_access_time", 0))
            if not mock:
                budget.update(qpu_us, qpu_solver, RUN_DIR, note="cycle_PoC")
            cbf = ss.record.chain_break_fraction
            rec.update({
                "chain_strength": float(cs), "qpu_access_us": qpu_us,
                "timing": timing, "problem_id": ss.info.get("problem_id"),
                "chain_break_fraction_mean": float(cbf.mean()),
                "chain_break_fraction_max": float(cbf.max()),
                "embedding": chain_lengths(emb)})
        rec["wall_seconds"] = time.time() - t0
        return ss, rec, emb

    runs = []
    bug = None
    t_start = time.time()
    try:
        for r in range(NUM_RUNS):
            Q = dict(Q_base)
            next_aux = list(next_aux_base)
            embedding = ctrl_embedding = embedding0
            iterations, ctrl_iterations = [], []
            status, ctrl_solved = "cegar_exhausted", False
            t_run = time.time()
            for it in range(1, MAX_ITER + 1):
                bqm = to_bqm(Q, inst, encoding)
                ss, rec, embedding = sample_once(bqm, r, it, embedding)
                ev = evaluate_sampleset(inst, encoding, bqm, ss, e_min,
                                        allowed, var_of, n_logical)
                cycles = ev.pop("_cycles")
                best_board = ev.pop("_best_board")
                rec.update(ev)
                iterations.append(rec)
                gs = ev["reads_at_E_min"]
                print(f"  Run {r + 1:>2}/{NUM_RUNS} It {it}: "
                      f"E_best={ev['energy_best']:.1f} (E_min={e_min:.1f})  "
                      f"GS-Reads {ev['n_reads_at_E_min']}/{ev['num_reads']} "
                      f"[gueltig {gs['valid']}, Zyklus {gs['cyclic']}, "
                      f"relaxiert {gs['relaxed']}]  Reads mit Zyklus "
                      f"{ev['reads_with_genuine_cycle']}/{ev['num_reads']}", end="")

                # Kontrolle: Iteration 1 ist derselbe Aufruf; ab Iteration 2
                # macht sie jede Iteration, die CEGAR macht, auf dem Basis-QUBO
                # (ohne Zyklus-Terme), bis sie selbst geloest hat.
                if it == 1:
                    ctrl_solved = gs["valid"] > 0
                elif not ctrl_solved:
                    css, crec, ctrl_embedding = sample_once(bqm_base, r, it,
                                                            ctrl_embedding)
                    cev = evaluate_sampleset(inst, encoding, bqm_base, css, e_min,
                                             allowed, var_of, n_logical)
                    cev.pop("_cycles")
                    cev.pop("_best_board")
                    crec.update(cev)
                    ctrl_iterations.append(crec)
                    ctrl_solved = cev["reads_at_E_min"]["valid"] > 0
                    print(f"  | Kontrolle E_best={cev['energy_best']:.1f} "
                          f"GS gueltig {cev['reads_at_E_min']['valid']}, "
                          f"Zyklus {cev['reads_at_E_min']['cyclic']}", end="")

                if gs["valid"]:
                    status = "solved"
                    print("  -> geloest")
                    break
                if not ev["n_reads_at_E_min"]:
                    status = "no_ground_state"
                    print("  -> kein Grundzustand")
                    break
                if not cycles:
                    status = "ground_state_invalid_no_cycle"
                    print("  -> ungueltig ohne Zyklus")
                    break
                added = []
                for c in cycles:
                    a0 = next_aux[0]
                    add_cycle_penalty(Q, c["var_ids"], next_aux, CYCLE_PENALTY)
                    added.append({"color": c["color"], "r": c["r"],
                                  "cells": c["cells"], "edges": c["edges"],
                                  "aux_added": next_aux[0] - a0})
                rec["cycle_terms_added"] = added
                print(f"  -> +{len(added)} Zyklus-Term(e) "
                      f"(r={[a['r'] for a in added]})")

            first = iterations[0]
            # Antwort der Kontrolle = Read mit der niedrigsten Energie ueber alle
            # ihre Iterationen (bei Gleichstand die frueheste; innerhalb eines
            # Aufrufs sampleset.first wie in der Thesis). CEGAR antwortet mit
            # der gefundenen Loesung, sonst mit einem ungueltigen Read.
            ctrl_all = [first] + ctrl_iterations
            ctrl_best = min(ctrl_all, key=lambda x: x["energy_best"])
            runs.append({
                "run_index": r + 1,
                "status": status,
                "success": status == "solved",
                "iterations_used": len(iterations),
                "cegar_triggered": len(iterations) > 1
                or bool(first.get("cycle_terms_added")),
                "control": {
                    "status": "solved" if ctrl_solved else "unsolved",
                    "solved": ctrl_solved,
                    "answer_valid": ctrl_best["best_read_valid"],
                    "answer_energy": ctrl_best["energy_best"],
                    "answer_iteration": ctrl_best["iteration"],
                    "iterations_used": len(ctrl_all),
                    "iterations": ctrl_iterations,
                },
                # Iteration 1 allein (fruehere Vergleichsgroesse)
                "success_without_cegar": first["reads_at_E_min"]["valid"] > 0,
                "best_read_valid_without_cegar": first["best_read_valid"],
                "wall_seconds": time.time() - t_run,
                "final_best_board": {f"{x},{y}": int(c)
                                     for (x, y), c in best_board.items()},
                "iterations": iterations,
            })
    except BugAbort as e:
        bug = str(e)
        print(f"\n[BUG] {bug}\n      Lauf abgebrochen, bisherige Runs werden gespeichert.")

    def paired(a, b):
        """Gepaart pro Run: nur CEGAR / nur Kontrolle, exakter McNemar-Test."""
        only_a = sum(x and not y for x, y in zip(a, b))
        only_b = sum(y and not x for x, y in zip(a, b))
        p = binomtest(min(only_a, only_b), only_a + only_b, 0.5).pvalue \
            if only_a + only_b else 1.0
        return {"cegar": sum(a), "control": sum(b), "only_cegar": only_a,
                "only_control": only_b, "mcnemar_exact_p": p}

    n = len(runs)
    solved = sum(rn["success"] for rn in runs)
    solved_it1 = sum(rn["success_without_cegar"] for rn in runs)
    best_it1 = sum(rn["best_read_valid_without_cegar"] for rn in runs)
    triggered = sum(rn["cegar_triggered"] for rn in runs)
    statuses = Counter(rn["status"] for rn in runs)
    it1_reads = Counter()
    for rn in runs:
        it1_reads.update(rn["iterations"][0]["reads_at_E_min"])
    cegar_ok = [rn["success"] for rn in runs]
    vs_answer = paired(cegar_ok, [rn["control"]["answer_valid"] for rn in runs])
    vs_solved = paired(cegar_ok, [rn["control"]["solved"] for rn in runs])

    print()
    print(f"  Antwort gueltig (Hauptmetrik): CEGAR {vs_answer['cegar']}/{n}, "
          f"Kontrolle {vs_answer['control']}/{n}; nur CEGAR {vs_answer['only_cegar']}, "
          f"nur Kontrolle {vs_answer['only_control']}, McNemar p = "
          f"{vs_answer['mcnemar_exact_p']:.3g}")
    print(f"  Gueltiger Read gefunden:       CEGAR {vs_solved['cegar']}/{n}, "
          f"Kontrolle {vs_solved['control']}/{n}; nur CEGAR {vs_solved['only_cegar']}, "
          f"nur Kontrolle {vs_solved['only_control']}, McNemar p = "
          f"{vs_solved['mcnemar_exact_p']:.3g}")
    print(f"  Erfolg nur Iteration 1:        {solved_it1}/{n}  "
          f"(bester Read gueltig: {best_it1}/{n})")
    print(f"  CEGAR ausgeloest:              {triggered}/{n}")
    print(f"  Status:                        {dict(statuses)}")
    print(f"  GS-Reads It. 1 gesamt:         {dict(it1_reads)}")

    summary = {
        "metadata": {
            "experiment_name": f"cycle_PoC_{safe}_{encoding}_{solver}",
            "date": str(date.today()),
            "timestamp": datetime.now().isoformat(timespec="seconds"),
            "solver": ("SimulatedAnnealing" if solver == "sa"
                       else "QuantumAnnealing (forward)"),
            "qpu_solver": qpu_solver,
            "library_versions": {p: lib_version(p) for p in (
                "dimod", "dwave-samplers", "dwave-system", "minorminer",
                "python-sat")},
            "encoding": encoding,
            "source_module": "experiments/cycle_PoC/run.py",
            "overrides_applied": {k: overrides[k] for k in overrides
                                  if k not in unknown},
            "bug_abort": bug,
            "mock_qpu": mock,
        },
        "instance": {
            "name": safe, "grid_width": inst.WIDTH, "grid_height": inst.HEIGHT,
            "num_colors": inst.NUM_COLORS, "source": str(inst_arg),
        },
        "qubo": {**qstats,
                 "num_variables_after_fixing": len(bqm_base.variables),
                 "num_quadratic_after_fixing": len(bqm_base.quadratic),
                 "E_min": e_min, "gs_eps": GS_EPS},
        "preprocessing": {
            "filter_used": use_filter,
            "n_variables_before": fstats["n_variables_before"] if fstats else None,
            "n_variables_after": fstats["n_variables_after"] if fstats else None,
        },
        "hyperparameters": {**profile, "cycle_penalty_P": CYCLE_PENALTY,
                            "M_ros": 2 * CYCLE_PENALTY,
                            "seed_iteration_stride": SEED_ITER_STRIDE,
                            "embedding_seeds": EMBEDDING_SEEDS if solver == "qa" else None,
                            "embedding_seed_chosen": emb_seed},
        "aggregate": {
            "total_runs": n, "solved": solved,
            "answer_valid_cegar_vs_control": vs_answer,
            "valid_read_found_cegar_vs_control": vs_solved,
            "solved_without_cegar": solved_it1,
            "best_read_valid_without_cegar": best_it1,
            "cegar_triggered": triggered,
            "status_counts": dict(statuses),
            "iteration1_reads_at_E_min": dict(it1_reads),
            "total_wall_seconds": time.time() - t_start,
        },
        "per_run": runs,
    }
    (RUN_DIR / "summary.json").write_text(json.dumps(summary, indent=2),
                                          encoding="utf-8")
    print(f"\nSummary: {RUN_DIR / 'summary.json'}")
    if bug:
        sys.exit(2)


if __name__ == "__main__":
    main()

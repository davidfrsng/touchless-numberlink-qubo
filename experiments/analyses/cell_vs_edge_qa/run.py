"""cell_vs_edge_qa - direkter Cell-vs-Edge-QA-Vergleich (reines forward QA).

Faehrt einen nach HAERTE sortierten Instanz-Satz fuer BEIDE Encodings (cell und
edge) unter IDENTISCHEN Bedingungen und sammelt das volle State-of-the-Art-
Benchmark-Metrik-Set pro (Instanz, Encoding). Ziel ist ein fairer, vollstaendig
dokumentierter Vergleich, der mit weiteren Instanzen einfach erweiterbar ist.

Parameter-Quelle (pro Encoding, Prioritaet):
  1. results/qa_tuning_<enc>/_generalization/<neuester>/summary.json -> best_config
     (A,B,M, cs_prefactor, Anneal-Modus, num_reads, cycle_max_iter) - das
     Ergebnis der Tuning-Pipeline (qa_tuning_cell / qa_tuning_edge).
  2. experiments/analyses/qa_tuning_<enc>/best_penalty.json (nur A,B,M) + Defaults.
  3. eingebaute Defaults.
Per --A/--B/--M/--cs_prefactor/--num_reads/... lassen sich Felder ueberschreiben.

Gemessene Metriken (pro Instanz x Encoding, alle in summary.json):
  - Erfolgsrate (+ Wilson-95%-CI)
  - TTS_99 (Time-to-Solution) wall UND qpu-basiert
  - Approximation-Ratio (best & read-level) gegen theo_min (SAT-Referenz)
  - Energie-Statistik (best/mean/median/std/IQR/CI, optimality gap)
  - Grundzustands-Trefferrate run-level UND read-level (p_gs)
  - Kettenlaenge min/max/avg/median/std + Histogramm
  - Chain-Break-Frequency best/mean/max
  - Embedding-Qualitaet (phys. Qubits, #Chains, Overhead, Effizienz, Suchzeit)
  - Constraint-Verstoesse nach Kategorie (coverage/endpoint/degree/cycle)
  - QUBO-Groesse/Dichte, Preprocessing-Reduktion

Aufruf:
  python run.py [instance ...] [--no-filter] [--num_runs=N] [--num_reads=N]
                [--encodings=cell,edge] [--cycle_max_iter=N]
                [--A=.. --B=.. --M=.. --cs_prefactor=..]   (gelten fuer ALLE Encodings)
                [--no-analyze] [--no-visualize]

  Ohne Instanz-Argumente wird die nach Haerte sortierte Default-Liste INSTANCES
  benutzt. Instanzen koennen als Pfad (data/6x6/normal/v4.py) oder Kurzform
  (6x6) angegeben werden.

Outputs (results/cell_vs_edge_qa/<timestamp>/):
  - summary.json             (komplettes Metrik-Set, beide Encodings)
  - analysis.json            (analyze_runs je Instanz/Encoding)
  - comparison.json          (Cell-vs-Edge-Auswertung; src/cell_vs_edge_qa/analyze.py)
  - *.png                    (Best-Practice-Vergleichsplots; .../visualize.py)
"""
import sys
import os
import json
import time
import glob
import statistics
import subprocess
from functools import partial
from datetime import datetime, date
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

import networkx as nx  # noqa: E402
from dwave.system import DWaveSampler  # noqa: E402
from dwave.embedding.chain_strength import (  # noqa: E402
    uniform_torque_compensation)
from minorminer import find_embedding  # noqa: E402

from sa_solver_easy import load_instance  # noqa: E402
from qubo import (  # noqa: E402
    qubo_stats, build_bqm_fixed, theoretical_min_energy, reference_solution,
    ENCODINGS)
from solution_verifier import verify  # noqa: E402
from visualize import draw_instance  # noqa: E402
from analyze import analyze_runs  # noqa: E402
from benchmark_stats import categorize_violations, tts_99  # noqa: E402
from preprocessing import (  # noqa: E402
    endpoint_color_filter, manhattan_distance_filter,
    degree_consistency_filter, filter_stats)
from sampling import (  # noqa: E402
    solve_run_penalty_resilient as solve_run_penalty, build_schedule)
from experiment_utils import (  # noqa: E402
    parse_cli, lib_version, resolve_instance_arg, latest_best_penalty,
    curated_benchmark_instances)
import qpu_budget  # noqa: E402

SOLVER_NAME = "Advantage2_system1"
GS_EPS = 0.5
# Mehrere Seeds: pro Instanz/Encoding wird KLASSISCH (0 QPU) das Embedding mit
# der kleinsten max_chain_length (Tie-Break: kleinere Streuung, dann weniger
# Qubits) gewaehlt. max_chain ist laut Doku der #1-Hebel fuer die Erfolgsrate.
EMBEDDING_SEEDS = [42, 0, 1, 7, 13]

# Default-Satz = kuratierter, haertespannender Benchmark (src/experiment_utils.
# curated_benchmark_instances): pro Groesse feste Anzahl, gleichmaessig ueber die
# encoding-UNABHAENGIGE SAT-Haerte verteilt. Gemeinsam mit hybrid_reverse_solver.
# Fallback: kleine eingebaute Liste, falls das SAT-Ranking fehlt.
# HARDGECODETER 60-Instanz-Benchmark, breit gestreut ueber Groesse (4x4..10x10),
# Farbanzahl (3-10), Embedding und max_chain. Stratifiziert ausgewaehlt aus dem
# limitations_edge-Lauf (98 Instanzen). Kommentar: Groesse, #Farben, edge-max_chain
# ("n/a" = edge nicht embeddbar -> zeigt die Wall).
INSTANCES = [
    ("4x4_v1", "data/4x4/normal/v1.py"),    # 4x4, 3c, mc2
    ("5x5_v1", "data/5x5/normal/v1.py"),    # 5x5, 5c, mc2
    ("5x5_v16", "data/5x5/normal/v16.py"),  # 5x5, 5c, mc2
    ("5x5_v18", "data/5x5/normal/v18.py"),  # 5x5, 5c, mc2
    ("5x5_v7", "data/5x5/normal/v7.py"),    # 5x5, 5c, mc2
    ("5x5_v12", "data/5x5/normal/v12.py"),  # 5x5, 4c, mc3
    ("5x5_v2", "data/5x5/normal/v2.py"),    # 5x5, 4c, mc3
    ("5x5_v20", "data/5x5/normal/v20.py"),  # 5x5, 3c, mc3
    ("5x5_v4", "data/5x5/normal/v4.py"),    # 5x5, 4c, mc3
    ("5x5_v6", "data/5x5/normal/v6.py"),    # 5x5, 4c, mc3
    ("5x5_v9", "data/5x5/normal/v9.py"),    # 5x5, 4c, mc3
    ("5x5_v14", "data/5x5/normal/v14.py"),  # 5x5, 4c, mc4
    ("5x6_v2", "data/5x6/normal/v2.py"),    # 5x6, 5c, mc4
    ("5x6_v4", "data/5x6/normal/v4.py"),    # 5x6, 4c, mc4
    ("5x6_v1", "data/5x6/normal/v1.py"),    # 5x6, 4c, mc5
    ("5x6_v3", "data/5x6/normal/v3.py"),    # 5x6, 4c, mc5
    ("5x7_v4", "data/5x7/normal/v4.py"),    # 5x7, 6c, mc2
    ("5x7_v3", "data/5x7/normal/v3.py"),    # 5x7, 6c, mc3
    ("5x7_v1", "data/5x7/normal/v1.py"),    # 5x7, 4c, mc5
    ("5x7_v2", "data/5x7/normal/v2.py"),    # 5x7, 6c, mc7
    ("5x8_v3", "data/5x8/normal/v3.py"),    # 5x8, 6c, mc4
    ("5x8_v1", "data/5x8/normal/v1.py"),    # 5x8, 4c, mc5
    ("5x8_v4", "data/5x8/normal/v4.py"),    # 5x8, 4c, mc5
    ("5x8_v5", "data/5x8/normal/v5.py"),    # 5x8, 4c, mc6
    ("6x6_v28", "data/6x6/normal/v28.py"),  # 6x6, 7c, mc2
    ("6x6_v6", "data/6x6/normal/v6.py"),    # 6x6, 7c, mc2
    ("6x6_v19", "data/6x6/normal/v19.py"),  # 6x6, 6c, mc3
    ("6x6_v12", "data/6x6/normal/v12.py"),  # 6x6, 3c, mc4
    ("6x6_v29", "data/6x6/normal/v29.py"),  # 6x6, 3c, mc4
    ("6x6_v10", "data/6x6/normal/v10.py"),  # 6x6, 6c, mc5
    ("6x6_v24", "data/6x6/normal/v24.py"),  # 6x6, 4c, mc5
    ("6x6_v26", "data/6x6/normal/v26.py"),  # 6x6, 4c, mc5
    ("6x6_v30", "data/6x6/normal/v30.py"),  # 6x6, 7c, mc5
    ("6x6_v9", "data/6x6/normal/v9.py"),    # 6x6, 4c, mc5
    ("6x6_v17", "data/6x6/normal/v17.py"),  # 6x6, 5c, mc6
    ("6x6_v23", "data/6x6/normal/v23.py"),  # 6x6, 4c, mc6
    ("6x6_v7", "data/6x6/normal/v7.py"),    # 6x6, 5c, mc7
    ("6x7_v1", "data/6x7/normal/v1.py"),    # 6x7, 4c, mc6
    ("6x7_v2", "data/6x7/normal/v2.py"),    # 6x7, 6c, mc6
    ("6x7_v3", "data/6x7/normal/v3.py"),    # 6x7, 6c, mc6
    ("6x7_v5", "data/6x7/normal/v5.py"),    # 6x7, 5c, mc6
    ("6x7_v6", "data/6x7/normal/v6.py"),    # 6x7, 5c, mc6
    ("7x7_v1", "data/7x7/normal/v1.py"),    # 7x7, 7c, mc3
    ("7x7_v8", "data/7x7/normal/v8.py"),    # 7x7, 8c, mc6
    ("7x7_v11", "data/7x7/normal/v11.py"),  # 7x7, 5c, mc7
    ("7x7_v3", "data/7x7/normal/v3.py"),    # 7x7, 7c, mc8
    ("7x7_v13", "data/7x7/normal/v13.py"),  # 7x7, 8c, mc9
    ("7x7_v2", "data/7x7/normal/v2.py"),    # 7x7, 7c, mc10
    ("7x7_v7", "data/7x7/normal/v7.py"),    # 7x7, 7c, mc10
    ("7x7_v4", "data/7x7/normal/v4.py"),    # 7x7, 6c, mc11
    ("7x8_v4", "data/7x8/normal/v4.py"),    # 7x8, 8c, mc9
    ("7x8_v5", "data/7x8/normal/v5.py"),    # 7x8, 7c, mc15
    ("7x8_v2", "data/7x8/normal/v2.py"),    # 7x8, 7c, edge n/a
    ("7x8_v3", "data/7x8/normal/v3.py"),    # 7x8, 7c, edge n/a
    ("8x8_v3", "data/8x8/normal/v3.py"),    # 8x8, 5c, mc13
    ("8x8_v2", "data/8x8/normal/v2.py"),    # 8x8, 9c, edge n/a
    ("8x8_v5", "data/8x8/normal/v5.py"),    # 8x8, 9c, edge n/a
    ("8x8_v6", "data/8x8/normal/v6.py"),    # 8x8, 9c, edge n/a
    ("8x8_v8", "data/8x8/normal/v8.py"),    # 8x8, 8c, edge n/a
    ("10x10_v1", "data/10x10/normal/v1.py"),  # 10x10, 10c, edge n/a
]


def default_instances():
    """Fester, hardcodierter 60-Instanz-Benchmark (s.o. INSTANCES)."""
    return INSTANCES

# Kurzform "WxH" -> data/WxH/normal/<version>.py
DEFAULT_INSTANCE_VERSION = {"4x4": "v1", "5x5": "v1", "6x6": "v4", "7x7": "v1",
                            "8x8": "v1"}

# Fallback-Defaults pro Encoding fuer die NICHT-Penalty-Knoepfe (cs/anneal/
# reads/cycle), falls keine Tuning-Summary vorliegt. Penalties (A/B/M) haben
# KEINEN Default - sie kommen aus der Tuning-Summary oder dem Experiment
# penalty_tuning_<enc> (results/); fehlt beides, wird abgebrochen.
FALLBACK = {
    "cell": {"cs_prefactor": 1.6,
             "anneal": {"mode": "standard", "annealing_time_us": 20},
             "num_reads": 1000, "cycle_max_iter": 5},
    "edge": {"cs_prefactor": 1.6,
             "anneal": {"mode": "standard", "annealing_time_us": 20},
             "num_reads": 1000, "cycle_max_iter": 5},
}

# HARDCODIERTE getunte Parameter (Ergebnis der Tuning-Pipeline, Stand 2026-06-20).
# Bewusst NICHT aus der Tuning-Summary geladen, damit dieser Vergleich
# reproduzierbar fest ist (forward standard, kein Pause). Per --A/--B/--M/... per
# CLI ueberschreibbar.
HARDCODED = {
    "cell": {"A": 2.0, "B": 1.0, "M": 4.0, "cs_prefactor": 1.2,
             "anneal": {"mode": "standard", "annealing_time_us": 200},
             "num_reads": 250, "cycle_max_iter": 5},
    "edge": {"A": 1.0, "B": 1.0, "M": 0.0, "cs_prefactor": 1.6,
             "anneal": {"mode": "standard", "annealing_time_us": 200},
             "num_reads": 250, "cycle_max_iter": 5},
}


def load_tuned_config(encoding):
    """Beste Parameter pro Encoding laden. Bevorzugt das vollstaendige
    best_config aus der neuesten Tuning-Summary, faellt sonst auf best_penalty.json
    (+ Defaults) bzw. die FALLBACK-Defaults zurueck. Gibt (cfg, source)."""
    cfg = dict(FALLBACK[encoding])
    cfg["anneal"] = dict(FALLBACK[encoding]["anneal"])

    # 1. neueste Tuning-Summary (vollstaendiges best_config)
    pattern = str(ROOT / "results" / f"qa_tuning_{encoding}" /
                  "_generalization" / "*" / "summary.json")
    summaries = sorted(glob.glob(pattern))
    for sp in reversed(summaries):
        try:
            bc = json.loads(Path(sp).read_text(encoding="utf-8"))["best_config"]
        except Exception:
            continue
        cfg["A"], cfg["B"], cfg["M"] = (float(bc["A"]), float(bc["B"]),
                                        float(bc["M"]))
        cfg["cs_prefactor"] = float(bc["cs_prefactor"])
        cfg["num_reads"] = int(bc.get("num_reads") or cfg["num_reads"])
        cfg["cycle_max_iter"] = int(bc.get("cycle_max_iter_final")
                                    or cfg["cycle_max_iter"])
        if bc.get("anneal_mode") == "pause":
            cfg["anneal"] = {"mode": "pause",
                             "anneal_s": float(bc.get("anneal_s") or 0.4),
                             "pause_us": int(bc.get("pause_us") or 100)}
        else:
            cfg["anneal"] = {"mode": "standard",
                             "annealing_time_us": int(
                                 bc.get("annealing_time_us") or 20)}
        return cfg, f"qa_tuning_{encoding} summary ({Path(sp).parent.name})"

    # 2. neuester penalty_tuning_<enc>-Lauf in results/ (nur Penalties) +
    # Nicht-Penalty-Defaults aus FALLBACK.
    best, src = latest_best_penalty(ROOT, encoding)
    if best is not None:
        cfg["A"], cfg["B"] = float(best["A"]), float(best["B"])
        cfg["M"] = float(best.get("M", 0.0))
        return cfg, (f"penalty_tuning_{encoding} ({Path(src).parent.name}) "
                     "+ Defaults")
    # KEIN Penalty-Default: ohne Tuning-Summary UND ohne penalty_tuning-Lauf
    # gibt es keine gueltige Penalty -> Abbruch (3:1:5 o.ae. ist nicht korrekt).
    print(f"[X] {encoding}: keine Penalty gefunden (weder qa_tuning-Summary "
          f"noch penalty_tuning_{encoding}-Lauf in results/). Zuerst "
          f"'python experiments/analyses/penalty_tuning_{encoding}/run.py'.")
    sys.exit(1)


def build_sample_kwargs_forward(anneal, num_reads, cs_prefactor):
    """forward-Sample-kwargs aus der Anneal-Config (standard|pause) +
    uniform_torque_compensation(cs_prefactor)."""
    sk = {"num_reads": num_reads,
          "chain_strength": partial(uniform_torque_compensation,
                                    prefactor=cs_prefactor)}
    if anneal.get("mode") == "pause":
        sk["anneal_schedule"] = build_schedule(
            False, anneal["anneal_s"], anneal["pause_us"])
    else:
        sk["annealing_time"] = anneal["annealing_time_us"]
    return sk


def chain_metrics(embedding):
    """Vollstaendige Embedding-/Chain-Qualitaet. logical_variables == #Chains
    (eine Kette pro logischer Variable)."""
    lens = sorted(len(v) for v in embedding.values())
    qubits = sum(lens)
    chains = len(lens)
    hist = {}
    for L in lens:
        hist[L] = hist.get(L, 0) + 1
    return {
        "physical_qubits": qubits,
        "logical_variables": chains,
        "num_chains": chains,
        "max_chain_length": max(lens),
        "min_chain_length": min(lens),
        "mean_chain_length": qubits / chains,
        "median_chain_length": statistics.median(lens),
        "std_chain_length": statistics.pstdev(lens) if chains > 1 else 0.0,
        # phys. Qubits pro logischer Variable (=mean_chain) bzw. ihr Kehrwert.
        "qubit_overhead_ratio": qubits / chains,
        "qubit_efficiency": chains / qubits,
        "chain_length_histogram": {str(k): v for k, v in sorted(hist.items())},
    }


def select_best_embedding(bqm, base, seeds):
    """KLASSISCH (0 QPU): aus den Seeds das Embedding mit kleinster
    max_chain_length waehlen (Tie-Break: kleinere std, dann weniger Qubits).
    Gibt (embedding, metrics, chosen_seed, find_wall_seconds) oder (None, ...)."""
    source = nx.Graph()
    source.add_nodes_from(bqm.variables)
    source.add_edges_from(bqm.quadratic.keys())
    best = None
    t0 = time.time()
    for seed in seeds:
        emb = find_embedding(source, base.edgelist, tries=20,
                             chainlength_patience=10, random_seed=seed)
        if not emb or (set(bqm.variables) - set(emb)):
            continue
        m = chain_metrics(emb)
        key = (m["max_chain_length"], m["std_chain_length"],
               m["physical_qubits"])
        if best is None or key < best[0]:
            best = (key, emb, m, seed)
    wall = time.time() - t0
    if best is None:
        return None, None, None, wall
    return best[1], best[2], best[3], wall


def approximation_ratio(energy, theo_min):
    """Approximation-Ratio gegen den QUBO-Grundzustand. theo_min<0 (gueltige
    Loesung), energy>=theo_min. 1.0 = optimal; <1 schlechter. None falls
    theo_min nicht verfuegbar oder 0."""
    if theo_min is None or theo_min == 0:
        return None
    return energy / theo_min


def run_instance_encoding(name, inst, encoding, ref_sol, cfg, base,
                          qpu_solver_name, use_filter, num_runs, run_dir):
    """Ein (Instanz, Encoding)-Block: Filter -> QUBO -> theo_min -> bestes
    Embedding -> num_runs CEGAR-QA-Laeufe -> volles Metrik-Set."""
    A, B, M = cfg["A"], cfg["B"], cfg["M"]
    allowed = None
    fstats = None
    if use_filter:
        allowed = endpoint_color_filter(inst)
        allowed = manhattan_distance_filter(inst, allowed)
        allowed = degree_consistency_filter(inst, allowed)
        fstats = filter_stats(inst, allowed)

    qstats = qubo_stats(inst, encoding=encoding, A=A, B=B, M=M, allowed=allowed)
    bqm = build_bqm_fixed(inst, encoding=encoding, A=A, B=B, M=M,
                          allowed=allowed)
    theo_min = None
    if ref_sol is not None:
        try:
            theo_min = theoretical_min_energy(bqm, inst, encoding, ref_sol,
                                              allowed)
        except Exception as e:
            print(f"    [!] theo_min nicht berechenbar ({e})")

    emb, emb_metrics, emb_seed, emb_wall = select_best_embedding(
        bqm, base, EMBEDDING_SEEDS)
    if emb is None:
        print(f"    [X] {name}/{encoding}: kein gueltiges Embedding")
        return {"embedding_failed": True, "instance_name": name,
                "encoding": encoding}
    print(f"    Embedding: seed={emb_seed} qubits={emb_metrics['physical_qubits']} "
          f"max_chain={emb_metrics['max_chain_length']} "
          f"min={emb_metrics['min_chain_length']} "
          f"mean={emb_metrics['mean_chain_length']:.2f} "
          f"std={emb_metrics['std_chain_length']:.2f}  ({emb_wall*1000:.0f} ms)")

    sample_kwargs = build_sample_kwargs_forward(
        cfg["anneal"], cfg["num_reads"], cfg["cs_prefactor"])
    cycle_penalty = A
    cycle_max_iter = cfg["cycle_max_iter"]

    runs = []
    reads_gs = reads_tot = 0
    e_weighted = 0.0
    best_energy = float("inf")
    best_solution, best_violations = None, []
    best_sample = None
    for r in range(num_runs):
        t0 = time.time()
        res = solve_run_penalty(inst, encoding, A, B, M, allowed, base, emb,
                                sample_kwargs, cycle_penalty, cycle_max_iter,
                                EMBEDDING_SEEDS[0] + r)
        wall = time.time() - t0
        sol = res["solution"]
        viol = verify(inst, sol)
        cats = categorize_violations(viol)
        valid = len(viol) == 0
        runs.append({
            "run_index": r + 1,
            "energy": res["energy"],
            "wall_seconds": wall,
            "qpu_access_us": res["qpu_us"],
            "chain_break_fraction_best": res["cbf_best"],
            "chain_break_fraction_mean": res["cbf_mean"],
            "chain_break_fraction_max": res["cbf_max"],
            "num_reads_effective": res["num_reads_effective"],
            "valid": valid,
            "n_violations": len(viol),
            "violation_categories": cats,
            "cycle_iterations": res.get("cycle_iterations"),
            "approximation_ratio": approximation_ratio(res["energy"], theo_min),
        })
        # read-level Grundzustands-Trefferrate (erste CEGAR-Iteration, Basis-QUBO)
        fe = res.get("first_iter_energies")
        fo = res.get("first_iter_occurrences")
        if fe and theo_min is not None:
            reads_tot += sum(fo)
            reads_gs += sum(n for e, n in zip(fe, fo) if e <= theo_min + GS_EPS)
            e_weighted += sum(e * n for e, n in zip(fe, fo))
        if res["energy"] < best_energy:
            best_energy = res["energy"]
            best_solution = sol
            best_violations = viol
            best_sample = res.get("sample")
        qpu_budget.update(ROOT, res["qpu_us"], qpu_solver_name, run_dir,
                          num_calls=res.get("cycle_iterations") or 1)
        star = " *" if res["energy"] <= best_energy else "  "
        mark = "OK" if valid else (f"{len(viol)}V[cov={cats['coverage']} "
                                   f"ep={cats['endpoint']} deg={cats['degree']} "
                                   f"cyc={cats['cycle']}]")
        print(f"      Run {r+1:>2}/{num_runs} E={res['energy']:>8.0f}{star} "
              f"qpu={res['qpu_us']/1000:>5.0f}ms cbf={res['cbf_max']*100:>4.1f}% "
              f"cyc_it={res.get('cycle_iterations')}  [{mark}]")

    valid_runs = sum(1 for r in runs if r["valid"])
    success_rate = valid_runs / num_runs
    mean_qpu_s = statistics.mean(r["qpu_access_us"] for r in runs) / 1e6
    mean_wall_s = statistics.mean(r["wall_seconds"] for r in runs)
    p_gs_read = reads_gs / reads_tot if reads_tot else None
    resid = ((e_weighted / reads_tot - theo_min) / abs(theo_min)
             if (reads_tot and theo_min not in (None, 0)) else None)
    analysis = analyze_runs(runs, best_energy)

    return {
        "embedding_failed": False,
        "instance_name": name,
        "encoding": encoding,
        "penalties": {"A": A, "B": B, "M": M},
        "qubo": {
            "num_logical_variables": qstats["num_logical_variables"],
            "num_logical_variables_used": qstats.get(
                "num_logical_variables_used"),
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
            "n_variables_before": fstats["n_variables_before"] if fstats else None,
            "n_variables_after": fstats["n_variables_after"] if fstats else None,
            "reduction_factor": fstats["reduction_factor"] if fstats else 1.0,
            "search_space_before": fstats["search_space_before"] if fstats else None,
            "search_space_after": fstats["search_space_after"] if fstats else None,
        },
        "embedding": {**emb_metrics, "chosen_seed": emb_seed,
                      "find_embedding_wall_seconds": emb_wall,
                      "candidate_seeds": EMBEDDING_SEEDS},
        "aggregate": {
            "best_energy": best_energy,
            "mean_energy": statistics.mean(r["energy"] for r in runs),
            "theoretical_min_energy": theo_min,
            "energy_gap_to_min": (best_energy - theo_min
                                  if theo_min is not None else None),
            "approximation_ratio_best": approximation_ratio(best_energy, theo_min),
            # ARPD exakt nach Mei et al. (arXiv:2206.11040): Mittel UEBER DIE RUNS
            # von 100*(E_best,i - E_min)/|E_min| (E_best,i = beste Energie/Run).
            "arpd_percent": (statistics.mean(100.0 * (r["energy"] - theo_min)
                                             / abs(theo_min) for r in runs)
                             if theo_min not in (None, 0) else None),
            "valid_runs": valid_runs,
            "total_runs": num_runs,
            "success_rate": success_rate,
            "success_rate_ci95_wilson":
                analysis["success"]["success_rate_ci95_wilson"],
            "ground_state_probability_run_level":
                analysis["energy"]["ground_state_probability"],
            "ground_state_probability_read_level": p_gs_read,
            "residual_energy_normalized": resid,
            "tts_99_to_solution_wall_seconds": tts_99(mean_wall_s, success_rate),
            "tts_99_to_solution_qpu_seconds": tts_99(mean_qpu_s, success_rate),
            "mean_qpu_seconds": mean_qpu_s,
            "mean_wall_seconds": mean_wall_s,
            "total_qpu_us": sum(r["qpu_access_us"] for r in runs),
            "mean_chain_break_fraction_max":
                analysis["chain_quality"]["mean_chain_break_fraction_max"],
            "max_chain_break_fraction_seen":
                analysis["chain_quality"]["max_chain_break_fraction_seen"],
        },
        "config": {
            "cs_prefactor": cfg["cs_prefactor"],
            "anneal": cfg["anneal"],
            "num_reads": cfg["num_reads"],
            "cycle_max_iter": cycle_max_iter,
            "cycle_penalty": cycle_penalty,
            "param_source": cfg.get("source"),
        },
        "analysis": analysis,
        "per_run": runs,
        "best_solution": ({f"{x},{y}": int(c)
                           for (x, y), c in best_solution.items()}
                          if best_solution else None),
        "best_violations": best_violations,
        "_draw": (inst, best_solution, best_energy, valid_runs, num_runs,
                  best_sample, allowed),
    }


def main():
    use_filter, overrides, positional = parse_cli(sys.argv[1:])
    num_runs = int(overrides.pop("num_runs", 10))
    encodings = overrides.pop("encodings", "cell,edge").split(",")
    encodings = [e.strip() for e in encodings if e.strip() in ENCODINGS]
    if not encodings:
        print("[X] keine gueltigen Encodings (--encodings=cell,edge)")
        sys.exit(1)
    # bloesse Flags (ohne "=") landen bei parse_cli in positional -> hier filtern
    do_analyze = "--no-analyze" not in positional
    do_visualize = "--no-visualize" not in positional
    positional = [p for p in positional if not p.startswith("--")]
    # globale Overrides, die fuer ALLE Encodings gelten (z.B. --num_reads)
    glob_over = {k: overrides[k] for k in
                 ("A", "B", "M", "cs_prefactor", "num_reads", "cycle_max_iter")
                 if k in overrides}

    if positional:
        instances = [(Path(resolve_instance_arg(
            p, DEFAULT_INSTANCE_VERSION, ROOT)).stem,
            resolve_instance_arg(p, DEFAULT_INSTANCE_VERSION, ROOT))
            for p in positional]
    else:
        instances = default_instances()

    token = os.environ.get("DWAVE_API_TOKEN")
    if not token or token == "PUT_YOUR_TOKEN_HERE":
        print("[X] DWAVE_API_TOKEN nicht gefunden.")
        sys.exit(1)

    run_dir = (ROOT / "results" / "cell_vs_edge_qa" /
               datetime.now().strftime("%Y-%m-%d_%H-%M-%S"))
    run_dir.mkdir(parents=True, exist_ok=True)

    # Parameter pro Encoding laden (Tuning-Ergebnis), globale Overrides anwenden.
    cfgs = {}
    for enc in encodings:
        cfg = dict(HARDCODED[enc])
        cfg["anneal"] = dict(HARDCODED[enc]["anneal"])
        src = "hardcoded tuned config (2026-06-20)"
        for k, v in glob_over.items():
            if k in ("num_reads", "cycle_max_iter"):
                cfg[k] = int(v)
            else:
                cfg[k] = float(v)
        cfg["source"] = src + (" (+CLI-Override)" if glob_over else "")
        cfgs[enc] = cfg

    print("=" * 72)
    print("cell_vs_edge_qa - Cell-vs-Edge-QA-Vergleich (forward QA, CEGAR)")
    print("=" * 72)
    print(f"Output:    {run_dir}")
    print(f"Encodings: {encodings}")
    print(f"Instanzen: {[n for n, _ in instances]} (nach Haerte sortiert)")
    print(f"Runs:      {num_runs}/Instanz/Encoding, Filter={use_filter}")
    for enc in encodings:
        c = cfgs[enc]
        print(f"  [{enc}] A={c['A']:.0f} B={c['B']:.0f} M={c['M']:.0f} "
              f"cs={c['cs_prefactor']} anneal={c['anneal']} "
              f"reads={c['num_reads']}  <- {c['source']}")

    print(f"\nVerbinde zu DWaveSampler ({SOLVER_NAME})...")
    base = DWaveSampler(token=token, solver=SOLVER_NAME)
    qpu_solver_name = base.solver.name
    topology = base.properties.get("topology", {}).get("type", "?")
    print(f"  Solver: {qpu_solver_name} (topology: {topology})")

    results = {}
    draws = []
    for hardness_rank, (name, rel) in enumerate(instances):
        path = str(ROOT / rel) if not Path(rel).is_absolute() else rel
        inst = load_instance(path)
        size = f"{inst.WIDTH}x{inst.HEIGHT}"
        print(f"\n[{hardness_rank+1}/{len(instances)}] {name} ({size}, "
              f"{inst.NUM_COLORS} Farben)")
        ref_sol = reference_solution(inst)   # SAT-Referenz, encoding-unabhaengig
        if ref_sol is None:
            print("    [!] keine SAT-Referenz (theo_min/approx_ratio = n/a)")
        per_enc = {"instance": {"name": name, "grid_width": inst.WIDTH,
                                "grid_height": inst.HEIGHT,
                                "num_colors": inst.NUM_COLORS,
                                "num_cells": inst.WIDTH * inst.HEIGHT,
                                "hardness_rank": hardness_rank,
                                "source": rel,
                                "sat_reference_found": ref_sol is not None}}
        for enc in encodings:
            print(f"  --- {enc} ---")
            block = run_instance_encoding(
                name, inst, enc, ref_sol, cfgs[enc], base, qpu_solver_name,
                use_filter, num_runs, run_dir)
            draw = block.pop("_draw", None)
            if draw and draw[1] is not None:
                draws.append((name, enc, *draw))
            per_enc[enc] = block
        results[name] = per_enc
        # inkrementell sichern, damit ein Abbruch nichts verliert
        write_summary(run_dir, encodings, instances, cfgs, num_runs, use_filter,
                      qpu_solver_name, topology, results)

    write_summary(run_dir, encodings, instances, cfgs, num_runs, use_filter,
                  qpu_solver_name, topology, results)
    write_analysis(run_dir, results, encodings)

    # Best-Loesungs-Bilder
    from qubo.qubo_edge import active_edges_for_plot  # noqa: E402
    for name, enc, inst, sol, e, valid, total, bsample, balw in draws:
        try:
            de = (active_edges_for_plot(inst, bsample, balw)
                  if (enc == "edge" and bsample is not None) else None)
            draw_instance(inst=inst, solution=sol, show=False, edges=de,
                          out_path=str(run_dir / f"sol_{name}_{enc}.png"),
                          title=f"{name} / {enc}  E={e:.0f} ({valid}/{total} OK)")
        except Exception as ex:
            print(f"  [!] Zeichnen {name}/{enc} fehlgeschlagen: {ex}")

    print(f"\n  {qpu_budget.format_summary(qpu_budget.load(ROOT))}")
    print(f"\nSummary:  {run_dir / 'summary.json'}")
    print(f"Analysis: {run_dir / 'analysis.json'}")

    # Post-Processing (Vergleichs-Auswertung + Plots). Fehler hier duerfen den
    # teuren QPU-Lauf nie entwerten -> try/except, Ergebnis liegt bereits vor.
    if do_analyze:
        _run_script(SRC / "cell_vs_edge_qa" / "analyze.py", run_dir)
    if do_visualize:
        _run_script(SRC / "cell_vs_edge_qa" / "visualize.py", run_dir)


def _run_script(script, run_dir):
    try:
        subprocess.run([sys.executable, "-u", str(script), str(run_dir)],
                       check=False)
    except Exception as e:
        print(f"  [!] {script.name} fehlgeschlagen: {e}")


def write_summary(run_dir, encodings, instances, cfgs, num_runs, use_filter,
                  qpu_solver_name, topology, results):
    summary = {
        "metadata": {
            "experiment_name": "cell_vs_edge_qa",
            "date": str(date.today()),
            "timestamp": datetime.now().isoformat(timespec="seconds"),
            "solver": "QuantumAnnealing",
            "anneal_family": "forward-only (kein Reverse)",
            "library": "dwave-system",
            "library_version": lib_version("dwave-system"),
            "qpu_solver": qpu_solver_name,
            "qpu_topology": topology,
            "source_module": "experiments/analyses/cell_vs_edge_qa/run.py",
            "encodings": encodings,
            "embedding_selection":
                "min max_chain_length ueber Seeds (Tie: std, Qubits), 0 QPU",
            "cycle_handling": "CEGAR (add_cycle_penalty) auf der QPU",
        },
        "config": {
            "num_runs": num_runs,
            "filter_used": use_filter,
            "embedding_seeds": EMBEDDING_SEEDS,
            "per_encoding": {enc: {
                "A": cfgs[enc]["A"], "B": cfgs[enc]["B"], "M": cfgs[enc]["M"],
                "cs_prefactor": cfgs[enc]["cs_prefactor"],
                "anneal": cfgs[enc]["anneal"],
                "num_reads": cfgs[enc]["num_reads"],
                "cycle_max_iter": cfgs[enc]["cycle_max_iter"],
                "param_source": cfgs[enc]["source"],
            } for enc in encodings},
        },
        "instances_sorted_by_hardness": [n for n, _ in instances],
        "results": results,
    }
    (run_dir / "summary.json").write_text(
        json.dumps(summary, indent=2), encoding="utf-8")


def write_analysis(run_dir, results, encodings):
    """analyze_runs-Bloecke je (Instanz, Encoding) gebuendelt."""
    analysis = {}
    for name, per_enc in results.items():
        analysis[name] = {}
        for enc in encodings:
            blk = per_enc.get(enc, {})
            if blk and not blk.get("embedding_failed"):
                analysis[name][enc] = blk.get("analysis")
    (run_dir / "analysis.json").write_text(
        json.dumps(analysis, indent=2), encoding="utf-8")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n[Abbruch] QPU-Budget ist nach jedem Call verbucht; "
              "Teil-Ergebnisse stehen in summary.json.")
        sys.exit(130)

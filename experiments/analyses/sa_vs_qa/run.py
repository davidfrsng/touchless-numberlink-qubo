"""sa_vs_qa - direkter SA-vs-QA-Vergleich auf IDENTISCHEM QUBO (ein Encoding).

Vergleicht pro Instanz ZWEI Solver auf demselben QUBO, denselben Penalties, dem
gleichen Preprocessing-Filter und dem gleichen CEGAR-Cycle-Handling - nur die
Loesungs-Hardware unterscheidet sich:

  sa  - getuntes Simulated Annealing (dwave.samplers, CPU), Konfiguration
        HARTKODIERT (num_reads x num_sweeps, eingefroren 2026-06-20).
  qa  - getuntes pure forward Quantum Annealing (D-Wave QPU, standard anneal),
        Konfiguration HARTKODIERT (cs/anneal/num_reads, eingefroren 2026-06-20).

Jeder Solver faehrt mit SEINER eigenen getunten Konfiguration ("best vs best"),
aber die Penalties (A/B/M) sind IDENTISCH (gleiches QUBO -> gleiche Energie-
Landschaft -> Energien direkt vergleichbar; SA und QA fixieren beide die
Endpunkte, daher identischer Nullpunkt). Alle Parameter sind in HARDCODED fest
verankert (reproduzierbar, kein Laden aus den Tuning-Summaries).

Encoding: EIN Lauf = EIN Encoding (--qubo=cell ODER edge, Default edge).

Instanz-Auswahl (Default): nur EMBEDDBARE, SAT-loesbare Instanzen aus dem
neuesten instance_audit_<enc>-Lauf, GLEICHMAESSIG ueber das max_chain-Spektrum
verteilt (n=25). max_chain ist die encoding-spezifische QA-Haerte-Achse - der
Spread zeigt, wo QA gegen SA abfaellt (SA loest erwartungsgemaess ~alle).

Preprocessing: die volle Filter-Pipeline (endpoint+manhattan+degree_consistency)
laeuft VOR jedem QUBO-Build (Default an, --no-filter schaltet ab) - fuer SA und
QA gleichermassen.

Aufruf:
  python run.py [instance ...] [--qubo=cell|edge] [--no-filter] [--num_runs=N]
                [--max_instances=N]
                [--A=.. --B=.. --M=..]          (gelten fuer BEIDE Solver)
                [--no-analyze] [--no-visualize]

  Ohne Instanz-Argument: der max_chain-Spread aus instance_audit_<enc>.
  Instanzen koennen als Pfad (data/5x5/normal/v1.py), Kurzform (5x5) oder als
  Name aus dem Audit (5x5_v1) angegeben werden.

Outputs (results/sa_vs_qa/<timestamp>/):
  - summary.json     (volles Metrik-Set je Instanz x {sa, qa})
  - analysis.json    (analyze_runs je Instanz/Solver)
  - comparison.json  (sa-vs-qa-Auswertung; src/sa_vs_qa/analyze.py)
  - *.png            (Vergleichsplots; src/sa_vs_qa/visualize.py)
"""
import sys
import os
import json
import glob
import time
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
    ENCODINGS, DEFAULT_ENCODING)
from solution_verifier import verify  # noqa: E402
from visualize import draw_instance  # noqa: E402
from analyze import analyze_runs  # noqa: E402
from benchmark_stats import categorize_violations, tts_99  # noqa: E402
from preprocessing import (  # noqa: E402
    endpoint_color_filter, manhattan_distance_filter,
    degree_consistency_filter, filter_stats)
from sampling import (  # noqa: E402
    solve_run_penalty_resilient as solve_run_penalty, build_schedule)
from cegar_sa import solve_run_cegar_sa  # noqa: E402
from experiment_utils import (  # noqa: E402
    parse_cli, lib_version, resolve_instance_arg)
import qpu_budget  # noqa: E402

SOLVER_NAME = "Advantage2_system1"
GS_EPS = 0.5
EMBEDDING_SEEDS = [42, 0, 1, 7, 13]
SA_SEED_BASE = 42

# Default-Groesse des Instanz-Satzes: max_chain-Spread aus instance_audit_<enc>
# (nur noch Fallback fuer Encodings ohne kuratierten Satz, z.B. cell).
SA_VS_QA_NUM_INSTANCES = 25

# KURATIERTER, EINGEFRORENER Instanz-Satz (edge), abgeleitet aus
# instance_audit_edge (2026-06-12). Bewusst hart einkodiert statt
# max_chain-Spread, weil der Crossover (QA bricht bei max_chain=4) am Pool-Pool
# besser aufgeloest werden soll: ALLE embeddbaren+loesbaren mc2-4 (billige
# Embeddings <=~450q, scharfer Uebergang + lange QA-Scaling-Kurve), plus je 2
# qubit-guenstige Anker bei mc5/6/7 ("bestaetigt tot"). 7x7_v1 (mc3, N=49) ist
# enthalten als N-Entkopplungs-Beleg (grosses Gitter, kurze Kette, QA loest).
CURATED_INSTANCES = {
    "edge": [
        # --- mc2 (beide loesen ~100%, Baseline + Scaling-Stuetzstellen) ---
        ("5x5_v7", "data/5x5/normal/v7.py"),
        ("4x4_v1", "data/4x4/normal/v1.py"),
        ("5x5_v10", "data/5x5/normal/v10.py"),
        ("5x5_v16", "data/5x5/normal/v16.py"),
        ("5x5_v18", "data/5x5/normal/v18.py"),
        ("5x5_v17", "data/5x5/normal/v17.py"),
        ("6x6_v6", "data/6x6/normal/v6.py"),
        ("6x6_v4", "data/6x6/normal/v4.py"),
        ("5x5_v4", "data/5x5/normal/v4.py"),
        ("5x5_v19", "data/5x5/normal/v19.py"),
        ("5x7_v3", "data/5x7/normal/v3.py"),
        # --- mc3 (QA loest noch zuverlaessig; inkl. 7x7_v1 = grosses Gitter) ---
        ("5x5_v1", "data/5x5/normal/v1.py"),
        ("5x5_v3", "data/5x5/normal/v3.py"),
        ("5x5_v5", "data/5x5/normal/v5.py"),
        ("5x5_v6", "data/5x5/normal/v6.py"),
        ("5x7_v4", "data/5x7/normal/v4.py"),
        ("5x5_v11", "data/5x5/normal/v11.py"),
        ("5x5_v15", "data/5x5/normal/v15.py"),
        ("6x6_v16", "data/6x6/normal/v16.py"),
        ("6x6_v19", "data/6x6/normal/v19.py"),
        ("6x6_v20", "data/6x6/normal/v20.py"),
        ("7x7_v1", "data/7x7/normal/v1.py"),
        # --- mc4 (Crossover: QA bricht hier ein) ---
        ("5x5_v12", "data/5x5/normal/v12.py"),
        ("5x5_v8", "data/5x5/normal/v8.py"),
        ("5x5_v13", "data/5x5/normal/v13.py"),
        ("5x5_v9", "data/5x5/normal/v9.py"),
        ("5x6_v2", "data/5x6/normal/v2.py"),
        ("5x5_v2", "data/5x5/normal/v2.py"),
        ("5x5_v14", "data/5x5/normal/v14.py"),
        ("6x6_v13", "data/6x6/normal/v13.py"),
        ("5x7_v5", "data/5x7/normal/v5.py"),
        ("6x6_v12", "data/6x6/normal/v12.py"),
        ("5x7_v1", "data/5x7/normal/v1.py"),
        # --- mc5-7 Anker (QA tot, qubit-guenstige Vertreter je Level) ---
        ("5x6_v4", "data/5x6/normal/v4.py"),    # mc5
        ("6x6_v11", "data/6x6/normal/v11.py"),  # mc5
        ("6x6_v8", "data/6x6/normal/v8.py"),    # mc6
        ("5x6_v3", "data/5x6/normal/v3.py"),    # mc6
        ("6x6_v7", "data/6x6/normal/v7.py"),    # mc7
        ("6x6_v14", "data/6x6/normal/v14.py"),  # mc7
    ],
}

# HARTKODIERTE, EINGEFRORENE getunte Parameter je Encoding (Stand 2026-06-20).
# Bewusst NICHT aus den Tuning-Summaries geladen -> reproduzierbar fest (analog
# cell_vs_edge_qa). Quellen: qa_tuning_<enc>/sa_tuning_<enc> (06-20), penalty
# aus penalty_tuning_<enc>. Identische Penalties fuer SA und QA (gleiches QUBO).
HARDCODED = {
    "cell": {
        "penalty": {"A": 2.0, "B": 1.0, "M": 4.0},
        "qa": {"cs_prefactor": 1.2,
               "anneal": {"mode": "standard", "annealing_time_us": 200},
               "num_reads": 250, "cycle_max_iter": 5},
        "sa": {"num_reads": 31, "num_sweeps": 32000, "cycle_max_iter": 5},
    },
    "edge": {
        "penalty": {"A": 1.0, "B": 1.0, "M": 0.0},
        "qa": {"cs_prefactor": 1.6,
               "anneal": {"mode": "standard", "annealing_time_us": 200},
               "num_reads": 250, "cycle_max_iter": 5},
        "sa": {"num_reads": 31, "num_sweeps": 32000, "cycle_max_iter": 5},
    },
}
HARDCODED_SRC = "HARDCODED (eingefroren, getunt 2026-06-20)"

# Encoding-UNABHAENGIGE SAT-Achse (Fallback, falls noch kein Audit existiert).
SAT_HARDNESS_JSON = ROOT / "results" / "cell_vs_edge_qa" / "instance_hardness.json"


# ----------------------------------------------------------------------------
# Instanz-Satz + getunte Configs
# ----------------------------------------------------------------------------
def load_hardness(encoding):
    """{name: path} + haertesortierte LOESBARE Namensliste + die vollen Audit-
    Zeilen (rows, mit max_chain/...) aus dem neuesten instance_audit_<enc>-Lauf.
    FALLBACK: encoding-unabhaengige SAT-Effort (rows=None -> kein max_chain).
    Gibt (name_to_path, sorted_names, rows, source)."""
    pattern = str(ROOT / "results" / f"instance_audit_{encoding}" / "*" /
                  "audit.json")
    cands = sorted(glob.glob(pattern))
    if cands:
        d = json.loads(Path(cands[-1]).read_text(encoding="utf-8"))
        return (dict(d["name_to_path"]), list(d["instances_sorted_by_hardness"]),
                list(d.get("instances", [])),
                f"instance_audit_{encoding} ({Path(cands[-1]).parent.name})")
    if SAT_HARDNESS_JSON.exists():
        d = json.loads(SAT_HARDNESS_JSON.read_text(encoding="utf-8"))
        name_path = {e["name"]: e["path"] for e in d["instances"]}
        order = [e["name"] for e in sorted(
            d["instances"], key=lambda e: e.get("hardness_rank", 1e9))
            if e.get("sat_solvable") and e.get("category") == "normal"]
        print(f"[!] kein instance_audit_{encoding} -> Fallback SAT-Haerte "
              f"(KEIN max_chain-Spread). Fuer korrektes Ranking zuerst "
              f"instance_audit_{encoding}/run.py fahren (0 QPU).")
        return name_path, order, None, "SAT-Effort (Fallback, kein max_chain)"
    return {}, [], None, "keine"


def load_qa_config(encoding):
    """Hartkodierte getunte forward-QA-Parameter je Encoding (eingefroren,
    reproduzierbar - KEIN Laden aus Tuning-Summaries). Gibt (cfg, src)."""
    hc = HARDCODED[encoding]
    cfg = {"cs_prefactor": hc["qa"]["cs_prefactor"],
           "anneal": dict(hc["qa"]["anneal"]),
           "num_reads": hc["qa"]["num_reads"],
           "cycle_max_iter": hc["qa"]["cycle_max_iter"],
           "A": hc["penalty"]["A"], "B": hc["penalty"]["B"],
           "M": hc["penalty"]["M"]}
    return cfg, HARDCODED_SRC


def load_sa_config(encoding):
    """Hartkodierte getunte SA-Parameter je Encoding (num_reads x num_sweeps,
    eingefroren). Liefert die (identischen) Penalties zur Konsistenz-Pruefung
    gegen QA mit. Gibt (cfg, src)."""
    hc = HARDCODED[encoding]
    cfg = {"num_reads": hc["sa"]["num_reads"],
           "num_sweeps": hc["sa"]["num_sweeps"],
           "cycle_max_iter": hc["sa"]["cycle_max_iter"],
           "penalties_tuned": dict(hc["penalty"])}
    return cfg, HARDCODED_SRC


# ----------------------------------------------------------------------------
# Embedding / Metriken (1:1 wie cell_vs_edge_qa / hybrid_reverse_solver)
# ----------------------------------------------------------------------------
def chain_metrics(embedding):
    lens = sorted(len(v) for v in embedding.values())
    qubits, chains = sum(lens), len(lens)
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
        "qubit_overhead_ratio": qubits / chains,
        "qubit_efficiency": chains / qubits,
        "chain_length_histogram": {str(k): v for k, v in sorted(hist.items())},
    }


def select_best_embedding(bqm, base, seeds):
    """KLASSISCH (0 QPU): aus den Seeds das Embedding mit kleinster max_chain
    (Tie: std, dann Qubits). Gibt (embedding, metrics, seed, wall)."""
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
        key = (m["max_chain_length"], m["std_chain_length"], m["physical_qubits"])
        if best is None or key < best[0]:
            best = (key, emb, m, seed)
    wall = time.time() - t0
    if best is None:
        return None, None, None, wall
    return best[1], best[2], best[3], wall


def approximation_ratio(energy, theo_min):
    if theo_min is None or theo_min == 0:
        return None
    return energy / theo_min


def build_forward_kwargs(anneal, num_reads, cs_prefactor):
    """forward-Sample-kwargs (standard|pause) + uniform_torque_compensation."""
    sk = {"num_reads": num_reads,
          "chain_strength": partial(uniform_torque_compensation,
                                    prefactor=cs_prefactor)}
    if anneal.get("mode") == "pause":
        sk["anneal_schedule"] = build_schedule(
            False, anneal["anneal_s"], anneal["pause_us"])
    else:
        sk["annealing_time"] = anneal["annealing_time_us"]
    return sk


# ----------------------------------------------------------------------------
# Aggregation (geteilt zwischen SA- und QA-Block)
# ----------------------------------------------------------------------------
def aggregate_runs(runs, reads_gs, reads_tot, e_weighted, best_energy,
                   theo_min, num_runs):
    """aggregate-Block im cell_vs_edge_qa-Schema aus den per_run-Dicts. Gilt fuer
    SA (qpu_access_us=0, chain_break=0) wie QA gleichermassen."""
    valid_runs = sum(1 for r in runs if r["valid"])
    success_rate = valid_runs / num_runs
    mean_qpu_s = statistics.mean(r["qpu_access_us"] for r in runs) / 1e6
    mean_wall_s = statistics.mean(r["wall_seconds"] for r in runs)
    p_gs_read = reads_gs / reads_tot if reads_tot else None
    resid = ((e_weighted / reads_tot - theo_min) / abs(theo_min)
             if (reads_tot and theo_min not in (None, 0)) else None)
    # ARPD (Average Relative Percentage Deviation):
    #   arpd_percent = (100/r) * sum_i (E_best,i - E_min)/|E_min|  -> EXAKTE
    #     Paper-Formel (Mei et al., arXiv:2206.11040): Mittel UEBER DIE RUNS,
    #     E_best,i = beste Energie in Run i. Das ist die berichtete ARPD.
    #   arpd_best_percent = 100*(Gesamt-Best - E_min)/|E_min|  (nur 1 Run, legacy)
    #   arpd_read_mean_percent = residual*100  (gemittelt ueber die reads)
    # Caveat: E_best traegt unter CEGAR einen Aux-Offset -> auf harten Instanzen
    # leicht verzerrt (gilt fuer alle drei Varianten).
    arpd_percent = (statistics.mean(100.0 * (r["energy"] - theo_min)
                                    / abs(theo_min) for r in runs)
                    if theo_min not in (None, 0) else None)
    arpd_best = (100.0 * (best_energy - theo_min) / abs(theo_min)
                 if theo_min not in (None, 0) else None)
    arpd_read_mean = resid * 100.0 if resid is not None else None
    analysis = analyze_runs(runs, best_energy)
    aggregate = {
        "best_energy": best_energy,
        "mean_energy": statistics.mean(r["energy"] for r in runs),
        "theoretical_min_energy": theo_min,
        "energy_gap_to_min": (best_energy - theo_min
                              if theo_min is not None else None),
        "approximation_ratio_best": approximation_ratio(best_energy, theo_min),
        "arpd_percent": arpd_percent,
        "arpd_best_percent": arpd_best,
        "arpd_read_mean_percent": arpd_read_mean,
        "valid_runs": valid_runs,
        "total_runs": num_runs,
        "success_rate": success_rate,
        "success_rate_ci95_wilson": analysis["success"]["success_rate_ci95_wilson"],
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
    }
    return aggregate, analysis, valid_runs


def _pack(aggregate, analysis, runs, best_solution, best_violations,
          best_energy, valid_runs, best_sample=None):
    return {
        "aggregate": aggregate, "per_run": runs, "analysis": analysis,
        "best_solution": ({f"{x},{y}": int(c)
                           for (x, y), c in best_solution.items()}
                          if best_solution else None),
        "best_violations": best_violations,
        "_best_solution_obj": best_solution,
        "_best_sample_obj": best_sample,
        "_best_energy": best_energy,
        "_valid_runs": valid_runs,
    }


# ----------------------------------------------------------------------------
# QA-Block (QPU, forward) + SA-Block (CPU)
# ----------------------------------------------------------------------------
def run_qa(inst, encoding, allowed, A, B, M, base, emb, sample_kwargs,
           cycle_penalty, cycle_max_iter, theo_min, num_runs,
           qpu_solver_name, run_dir):
    """num_runs forward-QA-Laeufe (solve_run_penalty, CEGAR) -> Metrik-Block."""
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
        fe, fo = res.get("first_iter_energies"), res.get("first_iter_occurrences")
        if fe and theo_min is not None:
            reads_tot += sum(fo)
            reads_gs += sum(n for e, n in zip(fe, fo) if e <= theo_min + GS_EPS)
            e_weighted += sum(e * n for e, n in zip(fe, fo))
        if res["energy"] < best_energy:
            best_energy = res["energy"]
            best_solution, best_violations = sol, viol
            best_sample = res.get("sample")
        qpu_budget.update(ROOT, res["qpu_us"], qpu_solver_name, run_dir,
                          num_calls=res.get("cycle_iterations") or 1)
        mark = "OK" if valid else (f"{len(viol)}V[cov={cats['coverage']} "
                                   f"ep={cats['endpoint']} deg={cats['degree']} "
                                   f"cyc={cats['cycle']}]")
        print(f"      [qa] Run {r+1:>2}/{num_runs} E={res['energy']:>8.0f} "
              f"qpu={res['qpu_us']/1000:>5.0f}ms cbf={res['cbf_max']*100:>4.1f}% "
              f"cyc_it={res.get('cycle_iterations')}  [{mark}]")

    aggregate, analysis, valid_runs = aggregate_runs(
        runs, reads_gs, reads_tot, e_weighted, best_energy, theo_min, num_runs)
    return _pack(aggregate, analysis, runs, best_solution, best_violations,
                 best_energy, valid_runs, best_sample)


def run_sa(inst, encoding, allowed, A, B, M, sa_cfg, cycle_penalty,
           theo_min, num_runs):
    """num_runs SA-Laeufe (solve_run_cegar_sa, CPU, CEGAR) -> Metrik-Block. SA hat
    kein Embedding und keine QPU-Zeit -> qpu_access_us=0, chain_break=0."""
    num_reads = sa_cfg["num_reads"]
    num_sweeps = sa_cfg["num_sweeps"]
    cycle_max_iter = sa_cfg["cycle_max_iter"]
    runs = []
    reads_gs = reads_tot = 0
    e_weighted = 0.0
    best_energy = float("inf")
    best_solution, best_violations = None, []
    best_sample = None
    for r in range(num_runs):
        t0 = time.time()
        res = solve_run_cegar_sa(inst, encoding, A, B, M, allowed,
                                 num_reads, num_sweeps, SA_SEED_BASE + r,
                                 cycle_penalty, cycle_max_iter)
        wall = time.time() - t0
        sol = res["solution"]
        viol = verify(inst, sol)
        cats = categorize_violations(viol)
        valid = len(viol) == 0
        runs.append({
            "run_index": r + 1,
            "energy": res["energy"],
            "wall_seconds": wall,
            "qpu_access_us": 0.0,
            "chain_break_fraction_best": 0.0,
            "chain_break_fraction_mean": 0.0,
            "chain_break_fraction_max": 0.0,
            "num_reads_effective": res["num_reads_effective"],
            "valid": valid,
            "n_violations": len(viol),
            "violation_categories": cats,
            "cycle_iterations": res.get("cycle_iterations"),
            "approximation_ratio": approximation_ratio(res["energy"], theo_min),
        })
        fe, fo = res.get("first_iter_energies"), res.get("first_iter_occurrences")
        if fe and theo_min is not None:
            reads_tot += sum(fo)
            reads_gs += sum(n for e, n in zip(fe, fo) if e <= theo_min + GS_EPS)
            e_weighted += sum(e * n for e, n in zip(fe, fo))
        if res["energy"] < best_energy:
            best_energy = res["energy"]
            best_solution, best_violations = sol, viol
            best_sample = res.get("sample")
        mark = "OK" if valid else (f"{len(viol)}V[cov={cats['coverage']} "
                                   f"ep={cats['endpoint']} deg={cats['degree']} "
                                   f"cyc={cats['cycle']}]")
        print(f"      [sa] Run {r+1:>2}/{num_runs} E={res['energy']:>8.0f} "
              f"wall={wall*1000:>6.0f}ms cyc_it={res.get('cycle_iterations')}  "
              f"[{mark}]")

    aggregate, analysis, valid_runs = aggregate_runs(
        runs, reads_gs, reads_tot, e_weighted, best_energy, theo_min, num_runs)
    return _pack(aggregate, analysis, runs, best_solution, best_violations,
                 best_energy, valid_runs, best_sample)


def prep_instance(inst, encoding, A, B, M, use_filter):
    """Filter -> allowed, bqm, qstats, theo_min. Preprocessing IMMER vor dem
    Build (sofern use_filter)."""
    allowed = fstats = None
    if use_filter:
        allowed = endpoint_color_filter(inst)
        allowed = manhattan_distance_filter(inst, allowed)
        allowed = degree_consistency_filter(inst, allowed)
        fstats = filter_stats(inst, allowed)
    qstats = qubo_stats(inst, encoding=encoding, A=A, B=B, M=M, allowed=allowed)
    bqm = build_bqm_fixed(inst, encoding=encoding, A=A, B=B, M=M, allowed=allowed)
    ref_sol = reference_solution(inst)
    theo_min = None
    if ref_sol is not None:
        try:
            theo_min = theoretical_min_energy(bqm, inst, encoding, ref_sol, allowed)
        except Exception as e:
            print(f"    [!] theo_min nicht berechenbar ({e})")
    return allowed, fstats, qstats, bqm, theo_min


# ----------------------------------------------------------------------------
# main
# ----------------------------------------------------------------------------
def select_instances(audit_rows, n):
    """GLEICHMAESSIGER SPREAD ueber das max_chain-Spektrum: nur loesbare,
    embeddbare Instanzen, aufsteigend nach max_chain, dann n Stuetzstellen
    inkl. beider Enden (leicht -> hart). Sichert x-Streuung fuer die
    TTS-vs-max_chain-Regression und zeigt den QA-Abfall-Uebergang."""
    cand = [r for r in audit_rows
            if r.get("sat_solvable") and r.get("max_chain") is not None]
    cand.sort(key=lambda r: (r["max_chain"], r.get("seed_residual") or 0.0,
                             r["instance"]))
    if len(cand) > n:
        idx = sorted({round(i * (len(cand) - 1) / (n - 1)) for i in range(n)})
        j = 0
        while len(idx) < n and j < len(cand):
            if j not in idx:
                idx.append(j)
            j += 1
        cand = [cand[i] for i in sorted(idx)[:n]]
    return cand


def main():
    use_filter, overrides, positional = parse_cli(sys.argv[1:])
    num_runs = int(overrides.pop("num_runs", 10))
    max_instances = overrides.pop("max_instances", None)
    encoding = overrides.pop("qubo", DEFAULT_ENCODING)
    if encoding not in ENCODINGS:
        print(f"[X] --qubo={encoding} unbekannt (erlaubt: {ENCODINGS})")
        sys.exit(1)
    do_analyze = "--no-analyze" not in positional
    do_visualize = "--no-visualize" not in positional
    positional = [p for p in positional if not p.startswith("--")]
    pen_over = {k: float(overrides[k]) for k in ("A", "B", "M") if k in overrides}
    resume_dir = overrides.pop("resume", None)  # bestehenden Lauf fortsetzen

    name_path, hardness_order, audit_rows, hardness_source = load_hardness(encoding)
    n = int(max_instances) if max_instances is not None else SA_VS_QA_NUM_INSTANCES
    if positional:
        instances = []
        for p in positional:
            if p in name_path:                      # Name aus dem Audit
                instances.append((p, name_path[p]))
            else:                                   # Pfad oder WxH-Kurzform
                rp = resolve_instance_arg(p, {}, ROOT)
                instances.append((Path(rp).stem, rp))
    elif encoding in CURATED_INSTANCES:
        # Hart einkodierter, eingefrorener Satz (Default fuer edge).
        instances = list(CURATED_INSTANCES[encoding])
        if max_instances is not None:
            instances = instances[:int(max_instances)]
        hardness_source = (f"CURATED (hardcoded, {len(instances)} Instanzen: "
                           f"alle mc2-4 + mc5-7-Anker, eingefroren aus "
                           f"instance_audit_{encoding})")
    elif audit_rows is not None:
        cand = select_instances(audit_rows, n)
        instances = [(r["instance"], r["path"]) for r in cand]
        if cand:
            hardness_source += (f" -> max_chain-Spread "
                                f"[{cand[0]['max_chain']}..{cand[-1]['max_chain']}]")
    else:
        # Fallback: kein Audit -> SAT-Ordnung (kein max_chain verfuegbar).
        instances = [(nm, name_path[nm]) for nm in hardness_order
                     if nm in name_path][:n]
    if not instances:
        print("[X] keine Instanzen (Haerte-Ranking fehlt? Instanzen angeben).")
        sys.exit(1)

    token = os.environ.get("DWAVE_API_TOKEN")
    if not token or token == "PUT_YOUR_TOKEN_HERE":
        print("[X] DWAVE_API_TOKEN nicht gefunden.")
        sys.exit(1)

    # --resume=<run_dir>: bereits fertige Instanzen aus summary.json laden und im
    # SELBEN Ordner weiterschreiben -> nur die fehlenden werden nachgefahren.
    done_results = {}
    if resume_dir:
        run_dir = Path(resume_dir)
        sp = run_dir / "summary.json"
        if not sp.exists():
            print(f"[X] --resume: keine summary.json in {run_dir}")
            sys.exit(1)
        done_results = json.loads(sp.read_text(encoding="utf-8")).get("results", {})
        print(f"[resume] {len(done_results)} fertige Instanzen aus {run_dir.name} "
              f"geladen -> nur fehlende werden nachgefahren.")
    else:
        run_dir = (ROOT / "results" / "sa_vs_qa" /
                   datetime.now().strftime("%Y-%m-%d_%H-%M-%S"))
    run_dir.mkdir(parents=True, exist_ok=True)

    qa_cfg, qa_src = load_qa_config(encoding)
    sa_cfg, sa_src = load_sa_config(encoding)
    # CLI-Penalty-Overrides gelten fuer BEIDE Solver (gleiches QUBO).
    for k, v in pen_over.items():
        qa_cfg[k] = v
    A, B, M = qa_cfg["A"], qa_cfg["B"], qa_cfg["M"]
    # Penalty-Konsistenz pruefen: SA und QA muessen dasselbe QUBO loesen.
    pen_warn = None
    sat = sa_cfg.get("penalties_tuned")
    if sat and (sat["A"], sat["B"], sat["M"]) != (A, B, M):
        pen_warn = (f"SA wurde mit Penalties {sat} getunt, QA-/Lauf-Penalties "
                    f"sind A={A:.0f}/B={B:.0f}/M={M:.0f}. Es wird fuer BEIDE "
                    f"das QA-/Lauf-QUBO benutzt (identische Landschaft).")
        print(f"[!] {pen_warn}")

    print("=" * 72)
    print("sa_vs_qa - SA (CPU) vs forward-QA (QPU) auf identischem QUBO")
    print("=" * 72)
    print(f"Output:    {run_dir}")
    print(f"Encoding:  {encoding}")
    print(f"Instanzen: {len(instances)} ({hardness_source}): "
          f"{[nm for nm, _ in instances]}")
    print(f"Runs:      {num_runs}/Instanz/Solver, Filter={use_filter}")
    print(f"Penalties: A={A:.0f} B={B:.0f} M={M:.0f} (beide Solver)")
    print(f"  [qa] cs={qa_cfg['cs_prefactor']} anneal={qa_cfg['anneal']} "
          f"reads={qa_cfg['num_reads']} cyc_iter={qa_cfg['cycle_max_iter']} "
          f"<- {qa_src}")
    print(f"  [sa] reads={sa_cfg['num_reads']} sweeps={sa_cfg['num_sweeps']} "
          f"cyc_iter={sa_cfg['cycle_max_iter']}  <- {sa_src}")

    print(f"\nVerbinde zu DWaveSampler ({SOLVER_NAME})...")
    base = DWaveSampler(token=token, solver=SOLVER_NAME)
    qpu_solver_name = base.solver.name
    topology = base.properties.get("topology", {}).get("type", "?")
    print(f"  Solver: {qpu_solver_name} (topology: {topology})")

    meta_cfg = {"qa": qa_cfg, "sa": sa_cfg, "qa_source": qa_src,
                "sa_source": sa_src, "hardness_source": hardness_source,
                "penalty_warning": pen_warn, "A": A, "B": B, "M": M}

    results = dict(done_results)
    failed = []
    draws = []
    for rank, (name, rel) in enumerate(instances):
        if name in results:
            print(f"\n[{rank+1}/{len(instances)}] {name}  [resume: bereits fertig -> skip]")
            continue
        path = str(ROOT / rel) if not Path(rel).is_absolute() else rel
        inst = load_instance(path)
        size = f"{inst.WIDTH}x{inst.HEIGHT}"
        print(f"\n[{rank+1}/{len(instances)}] {name} ({size}, "
              f"{inst.NUM_COLORS} Farben)")
        allowed, fstats, qstats, bqm, theo_min = prep_instance(
            inst, encoding, A, B, M, use_filter)
        if theo_min is None:
            print("    [!] keine SAT-Referenz (theo_min/approx = n/a)")
        emb, emb_metrics, emb_seed, emb_wall = select_best_embedding(
            bqm, base, EMBEDDING_SEEDS)
        per_inst = {"instance": {
            "name": name, "grid_width": inst.WIDTH, "grid_height": inst.HEIGHT,
            "num_colors": inst.NUM_COLORS, "num_cells": inst.WIDTH * inst.HEIGHT,
            "hardness_rank": rank, "source": rel,
            "sat_reference_found": theo_min is not None}}

        qubo_block = {
            "num_logical_variables": qstats["num_logical_variables"],
            "num_logical_variables_used": qstats.get("num_logical_variables_used"),
            "num_aux_variables": qstats["num_aux_variables"],
            "num_total_variables": qstats["num_total_variables"],
            "num_quadratic_terms": qstats["num_quadratic_terms"],
            "num_linear_terms": qstats["num_linear_terms"],
            "qubo_density": qstats["qubo_density"],
            "num_variables_after_fixing": len(bqm.variables),
            "num_quadratic_after_fixing": len(bqm.quadratic),
        }
        prep_block = {
            "filter_used": use_filter,
            "n_variables_before": fstats["n_variables_before"] if fstats else None,
            "n_variables_after": fstats["n_variables_after"] if fstats else None,
            "reduction_factor": fstats["reduction_factor"] if fstats else 1.0,
            "search_space_before": fstats["search_space_before"] if fstats else None,
            "search_space_after": fstats["search_space_after"] if fstats else None,
        }
        emb_block = (None if emb is None else
                     {**emb_metrics, "chosen_seed": emb_seed,
                      "find_embedding_wall_seconds": emb_wall,
                      "candidate_seeds": EMBEDDING_SEEDS})
        common = {"penalties": {"A": A, "B": B, "M": M}, "qubo": qubo_block,
                  "preprocessing": prep_block}
        cycle_penalty = A

        # --- Solver sa: getuntes SA auf der CPU (immer moeglich, kein Embedding) ---
        print("  --- sa (CPU) ---")
        sa = run_sa(inst, encoding, allowed, A, B, M, sa_cfg, cycle_penalty,
                    theo_min, num_runs)
        per_inst["sa"] = {**common, "solver": "sa", "embedding_failed": False,
                          "embedding": None,
                          "config": {"num_reads": sa_cfg["num_reads"],
                                     "num_sweeps": sa_cfg["num_sweeps"],
                                     "cycle_max_iter": sa_cfg["cycle_max_iter"],
                                     "param_source": sa_src},
                          **{k: sa[k] for k in ("aggregate", "per_run", "analysis",
                                                "best_solution", "best_violations")}}

        # --- Solver qa: getuntes forward-QA auf der QPU (braucht Embedding) ---
        if emb is None:
            print("    [X] kein Embedding -> qa uebersprungen (nur SA loest)")
            per_inst["qa"] = {**common, "solver": "qa", "embedding_failed": True,
                              "embedding": None}
        else:
            print(f"    Embedding: seed={emb_seed} "
                  f"qubits={emb_metrics['physical_qubits']} "
                  f"max_chain={emb_metrics['max_chain_length']} "
                  f"mean={emb_metrics['mean_chain_length']:.2f} "
                  f"std={emb_metrics['std_chain_length']:.2f}  "
                  f"({emb_wall*1000:.0f} ms)")
            print("  --- qa (forward, QPU) ---")
            fwd_kwargs = build_forward_kwargs(
                qa_cfg["anneal"], qa_cfg["num_reads"], qa_cfg["cs_prefactor"])
            try:
                qa = run_qa(inst, encoding, allowed, A, B, M, base, emb,
                            fwd_kwargs, cycle_penalty, qa_cfg["cycle_max_iter"],
                            theo_min, num_runs, qpu_solver_name, run_dir)
            except Exception as e:
                # Transienter QPU-/Netzabbruch (z.B. RemoteDisconnected) nach den
                # internen Retries: NUR diese Instanz ueberspringen (nicht
                # speichern -> via --resume nachholbar), Lauf laeuft weiter.
                print(f"  [X] QA fehlgeschlagen ({type(e).__name__}: {e}) "
                      f"-> Instanz uebersprungen, via --resume nachholbar")
                failed.append(name)
                continue
            per_inst["qa"] = {**common, "solver": "qa", "embedding_failed": False,
                              "embedding": emb_block,
                              "config": {"anneal": qa_cfg["anneal"],
                                         "cs_prefactor": qa_cfg["cs_prefactor"],
                                         "num_reads": qa_cfg["num_reads"],
                                         "cycle_max_iter": qa_cfg["cycle_max_iter"],
                                         "param_source": qa_src},
                              **{k: qa[k] for k in
                                 ("aggregate", "per_run", "analysis",
                                  "best_solution", "best_violations")}}
            if qa["_best_solution_obj"] is not None:
                draws.append((name, "qa", inst, qa["_best_solution_obj"],
                              qa["_best_energy"], qa["_valid_runs"], num_runs,
                              qa["_best_sample_obj"], allowed))

        if sa["_best_solution_obj"] is not None:
            draws.append((name, "sa", inst, sa["_best_solution_obj"],
                          sa["_best_energy"], sa["_valid_runs"], num_runs,
                          sa["_best_sample_obj"], allowed))
        results[name] = per_inst
        # inkrementell sichern (abbruchsicher)
        write_summary(run_dir, encoding, meta_cfg, num_runs, use_filter,
                      qpu_solver_name, topology, results)

    write_summary(run_dir, encoding, meta_cfg, num_runs, use_filter,
                  qpu_solver_name, topology, results)
    write_analysis(run_dir, results)

    from qubo.qubo_edge import active_edges_for_plot  # noqa: E402
    for name, label, inst, sol, e, valid, total, bsample, balw in draws:
        try:
            de = (active_edges_for_plot(inst, bsample, balw)
                  if (encoding == "edge" and bsample is not None) else None)
            draw_instance(inst=inst, solution=sol, show=False, edges=de,
                          out_path=str(run_dir / f"sol_{name}_{label}.png"),
                          title=f"{name} / {label}  E={e:.0f} ({valid}/{total} OK)")
        except Exception as ex:
            print(f"  [!] Zeichnen {name}/{label}: {ex}")

    print(f"\n  {qpu_budget.format_summary(qpu_budget.load(ROOT))}")
    print(f"\nSummary:  {run_dir / 'summary.json'}")
    if failed:
        print(f"\n[!] {len(failed)} Instanz(en) uebersprungen (transienter Fehler): "
              f"{failed}")
        print(f"    Nachholen: python experiments/analyses/sa_vs_qa/run.py "
              f"--qubo={encoding} --resume={run_dir}")
    if do_analyze:
        _run_script(SRC / "sa_vs_qa" / "analyze.py", run_dir)
    if do_visualize:
        _run_script(SRC / "sa_vs_qa" / "visualize.py", run_dir)


def _run_script(script, run_dir):
    try:
        subprocess.run([sys.executable, "-u", str(script), str(run_dir)],
                       check=False)
    except Exception as e:
        print(f"  [!] {script.name} fehlgeschlagen: {e}")


def write_summary(run_dir, encoding, meta_cfg, num_runs, use_filter,
                  qpu_solver_name, topology, results):
    qa_cfg, sa_cfg = meta_cfg["qa"], meta_cfg["sa"]
    summary = {
        "metadata": {
            "experiment_name": "sa_vs_qa",
            "date": str(date.today()),
            "timestamp": datetime.now().isoformat(timespec="seconds"),
            "encoding": encoding,
            "solvers": ["sa", "qa"],
            "solver_description": {
                "sa": "getuntes Simulated Annealing (CPU) + CEGAR",
                "qa": "getuntes pure forward Quantum Annealing (QPU, "
                      "Pause-Schedule) + CEGAR",
            },
            "library": "dwave-system / dwave-samplers",
            "library_version": lib_version("dwave-system"),
            "qpu_solver": qpu_solver_name,
            "qpu_topology": topology,
            "source_module": "experiments/analyses/sa_vs_qa/run.py",
            "embedding_selection":
                "min max_chain_length ueber Seeds (Tie: std, Qubits), 0 QPU",
            "cycle_handling": "CEGAR (add_cycle_penalty), SA auf CPU / QA auf QPU",
            "hardness_source": meta_cfg["hardness_source"],
            "fairness_note":
                "Identische Penalties + Filter + CEGAR + Endpunkt-Fixierung -> "
                "gleiches QUBO, Energien direkt vergleichbar. Jeder Solver mit "
                "SEINER getunten Sampling-Config ('best vs best'). QPU-Zeit ist "
                "QA-spezifisch -> der faire Speed-Vergleich nutzt TTS_99 (wall).",
            "penalty_warning": meta_cfg["penalty_warning"],
        },
        "config": {
            "num_runs": num_runs,
            "filter_used": use_filter,
            "embedding_seeds": EMBEDDING_SEEDS,
            "penalties": {"A": meta_cfg["A"], "B": meta_cfg["B"], "M": meta_cfg["M"]},
            "qa": {"cs_prefactor": qa_cfg["cs_prefactor"], "anneal": qa_cfg["anneal"],
                   "num_reads": qa_cfg["num_reads"],
                   "cycle_max_iter": qa_cfg["cycle_max_iter"],
                   "param_source": meta_cfg["qa_source"]},
            "sa": {"num_reads": sa_cfg["num_reads"], "num_sweeps": sa_cfg["num_sweeps"],
                   "cycle_max_iter": sa_cfg["cycle_max_iter"],
                   "seed_base": SA_SEED_BASE, "param_source": meta_cfg["sa_source"]},
        },
        "instances_sorted_by_hardness": list(results.keys()),
        "results": results,
    }
    (run_dir / "summary.json").write_text(
        json.dumps(summary, indent=2), encoding="utf-8")


def write_analysis(run_dir, results):
    analysis = {}
    for name, per in results.items():
        analysis[name] = {}
        for s in ("sa", "qa"):
            blk = per.get(s, {})
            if blk and not blk.get("embedding_failed"):
                analysis[name][s] = blk.get("analysis")
    (run_dir / "analysis.json").write_text(
        json.dumps(analysis, indent=2), encoding="utf-8")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n[Abbruch] QPU-Budget ist nach jedem Call verbucht; "
              "Teil-Ergebnisse stehen in summary.json.")
        sys.exit(130)

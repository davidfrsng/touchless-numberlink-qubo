"""hybrid_reverse_solver - Hybrid (SA + Reverse Annealing) vs. getuntes forward-QA.

Vergleicht pro Instanz ZWEI Methoden auf IDENTISCHEM QUBO, Preprocessing,
Embedding und Penalties (nur der Anneal-Pfad unterscheidet sich):

  qa      - getuntes pure forward QA (Pause-Schedule + CEGAR), exakt die
            Konfiguration aus der qa_tuning_<enc>-Pipeline (siehe load_tuned_config).
  hybrid  - SA + Reverse Annealing: das getunte SA liefert eine Start-Loesung,
            deren bestes Sample seedet ein Reverse-Annealing (auf der QPU), das
            die Loesung lokal verfeinert. Danach dasselbe CEGAR wie bei qa.

Damit niemand "das war nur SA" sagen kann, misst der Hybrid EXPLIZIT die
Differenz zwischen SA-Startloesung (seed) und der RA-verfeinerten Loesung
(sa_to_ra_uplift: Verstoss-Delta, Rescue invalid->valid, Energie-Delta) und
loggt sie pro Instanz in summary.json.

Encoding: EIN Lauf = EIN Encoding (--qubo=cell ODER edge, Default edge). Beide
Methoden laufen im selben Encoding -> fairer Head-to-Head.

Reverse-Annealing-Tuning (EINMALIG, dann uebersprungen):
  Getunt wird NUR die Reverse-Distanz s_target (wie weit aufgeschmolzen wird) -
  laut RA-Literatur der dominante Hebel. Pause/Ramp/Quench-Zeiten und num_reads
  bleiben fix; der Seed ist per Definition die beste SA-Loesung. Das Tuning
  laeuft auf einem kleinen, HARTEN (aber loesbaren) TRAIN-Satz - dort hat
  s_target ueberhaupt Signal (auf leichten Instanzen loest schon forward 100%).
  Ergebnis -> results/hybrid_reverse_solver/reverse_tuning_<enc>/<ts>/best_reverse.json.
  Beim naechsten Lauf wird die neueste best_reverse.json geladen und das Tuning
  uebersprungen (--retune erzwingt neues Tuning).

Preprocessing: die volle Filter-Pipeline (endpoint+manhattan+degree_consistency)
laeuft VOR jedem QUBO-Build/Solve (Default an, --no-filter schaltet ab) - fuer
QA, SA-Seed UND Reverse gleichermassen.

Aufruf:
  python run.py [instance ...] [--qubo=cell|edge] [--no-filter] [--num_runs=N]
                [--max_instances=N] [--retune]
                [--A=.. --B=.. --M=.. --cs_prefactor=.. --num_reads=..]
                [--s_target=0.35]     (RA-Distanz fix setzen, ueberspringt Tuning)
                [--no-analyze] [--no-visualize]

  Ohne Instanz-Argument: die nach Haerte aufsteigend sortierten LOESBAREN
  Instanzen aus results/cell_vs_edge_qa/instance_hardness.json (encoding-
  unabhaengiges SAT-Haerte-Ranking). --max_instances=N nimmt die N leichtesten.

Outputs (results/hybrid_reverse_solver/<timestamp>/):
  - summary.json     (volles Metrik-Set je Instanz x {qa, hybrid} + SA->RA-Uplift)
  - analysis.json    (analyze_runs je Instanz/Methode)
  - comparison.json  (qa-vs-hybrid-Auswertung; src/hybrid_reverse_solver/analyze.py)
  - *.png            (Vergleichsplots; .../visualize.py)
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
    parse_cli, lib_version, resolve_instance_arg, latest_best_penalty)
import qpu_budget  # noqa: E402

SOLVER_NAME = "Advantage2_system1"
GS_EPS = 0.5
EMBEDDING_SEEDS = [42, 0, 1, 7, 13]
# Encoding-UNABHAENGIGE SAT-Achse (Fallback, falls noch kein Audit existiert).
SAT_HARDNESS_JSON = ROOT / "results" / "cell_vs_edge_qa" / "instance_hardness.json"

# --- Reverse-Annealing-Schedule: nur s_target wird getunt, der Rest ist fix. ---
S_TARGET_GRID = [0.25, 0.30, 0.35, 0.40, 0.45, 0.50, 0.55]
RA_PAUSE_US = 100      # Verweildauer bei s_target (fix)
RA_RAMP_US = 20        # s=1 -> s_target (fix)
RA_QUENCH_US = 20      # s_target -> s=1 (fix)

# --- getuntes SA (Seed-Quelle), Penalties kommen aus der QA-Config (identisch) ---
SA_NUM_READS = 125
SA_NUM_SWEEPS = 16000
SA_SEED_BASE = 42

# TRAIN-Satz fuer das s_target-Tuning: HARTE, aber loesbare Instanzen - nur dort
# hat die Reverse-Distanz Signal (forward QA scheitert, RA soll helfen).
REVERSE_TRAIN = ["6x6_v5", "7x7_v1"]
REVERSE_RUNS_PER_TRIAL = 3

# Default-Groesse des Instanz-Satzes: die ~30 Instanzen mit KLEINSTER max_chain
# (Ranking-Variable, encoding-spezifisch aus instance_audit_<enc>). Kleine
# max_chain = embeddbar & loesbar -> dort hat der qa-vs-hybrid-Vergleich Signal;
# die embedding-toten Grossgitter (max_chain >> 6) fallen durch den Schnitt weg.
# Per --max_instances=N ueberschreibbar.
HYBRID_NUM_INSTANCES = 30

# Fallback-Defaults (NICHT-Penalty) je Encoding, falls keine qa_tuning-Summary
# vorliegt. Penalties (A/B/M) haben KEINEN Default -> aus Tuning/penalty_tuning.
FALLBACK = {
    "cell": {"cs_prefactor": 1.6,
             "anneal": {"mode": "standard", "annealing_time_us": 20},
             "num_reads": 1000, "cycle_max_iter": 5},
    "edge": {"cs_prefactor": 1.6,
             "anneal": {"mode": "standard", "annealing_time_us": 20},
             "num_reads": 1000, "cycle_max_iter": 5},
}


# ----------------------------------------------------------------------------
# Instanz-Satz + getunte QA-Config (analog cell_vs_edge_qa)
# ----------------------------------------------------------------------------
def load_hardness(encoding):
    """{name: path} + haertesortierte LOESBARE Namensliste + die vollen Audit-
    Zeilen (rows, mit max_chain/seed_residual/...) fuer hybrid-vs-qa.
    PRIMAER: das ENCODING-SPEZIFISCHE Audit aus dem neuesten
    results/instance_audit_<enc>/-Lauf - dort steht das per-Encoding-Embedding
    (max_chain), nach dem dieses Experiment rankt. FALLBACK: die encoding-
    unabhaengige SAT-Effort (instance_hardness.json, rows=None -> kein max_chain),
    falls noch kein Audit existiert. Gibt (name_to_path, sorted_names, rows, source)."""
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
        print(f"[!] kein instance_audit_{encoding} gefunden -> Fallback auf "
              f"SAT-Haerte (encoding-unabhaengig, KEIN max_chain-Ranking). Fuer das "
              f"korrekte max_chain-Ranking zuerst instance_audit_{encoding}/run.py "
              f"fahren (0 QPU).")
        return name_path, order, None, "SAT-Effort (Fallback, kein max_chain)"
    return {}, [], None, "keine"


def load_tuned_config(encoding):
    """Beste forward-QA-Parameter je Encoding (wie cell_vs_edge_qa): bevorzugt
    best_config aus der neuesten qa_tuning_<enc>-Summary, sonst penalty_tuning_<enc>
    (+ Defaults). Penalties OHNE stillen Default -> Abbruch falls nichts da."""
    cfg = dict(FALLBACK[encoding])
    cfg["anneal"] = dict(FALLBACK[encoding]["anneal"])

    pattern = str(ROOT / "results" / f"qa_tuning_{encoding}" /
                  "_generalization" / "*" / "summary.json")
    for sp in reversed(sorted(glob.glob(pattern))):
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

    best, src = latest_best_penalty(ROOT, encoding)
    if best is not None:
        cfg["A"], cfg["B"] = float(best["A"]), float(best["B"])
        cfg["M"] = float(best.get("M", 0.0))
        return cfg, f"penalty_tuning_{encoding} ({Path(src).parent.name}) + Defaults"
    print(f"[X] {encoding}: keine Penalty gefunden (weder qa_tuning-Summary noch "
          f"penalty_tuning_{encoding}). Zuerst penalty_tuning_{encoding}/run.py.")
    sys.exit(1)


# ----------------------------------------------------------------------------
# Embedding / Metriken (1:1 wie cell_vs_edge_qa)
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


def build_reverse_kwargs(seed_sol, s_target, num_reads, cs_prefactor):
    """reverse-Sample-kwargs: SA-Seed + Reverse-Schedule (s_target, fixe Zeiten).
    _reverse/_seed_sol werden in run_sample ausgewertet, nicht an die QPU
    durchgereicht."""
    return {"num_reads": num_reads,
            "chain_strength": partial(uniform_torque_compensation,
                                      prefactor=cs_prefactor),
            "_reverse": build_schedule(True, s_target, RA_PAUSE_US,
                                       RA_RAMP_US, RA_QUENCH_US),
            "_seed_sol": seed_sol}


# ----------------------------------------------------------------------------
# Ein Methoden-Block (num_runs CEGAR-Laeufe) -> volles Metrik-Set
# ----------------------------------------------------------------------------
def run_method(inst, encoding, allowed, A, B, M, base, emb, sample_kwargs,
               cycle_penalty, cycle_max_iter, theo_min, num_runs,
               qpu_solver_name, run_dir, label):
    """num_runs Laeufe von solve_run_penalty (forward ODER reverse, je nach
    sample_kwargs) -> aggregate/per_run-Block im cell_vs_edge_qa-Schema."""
    runs = []
    reads_gs = reads_tot = 0
    e_weighted = 0.0
    best_energy = float("inf")
    best_solution, best_violations = None, []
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
        qpu_budget.update(ROOT, res["qpu_us"], qpu_solver_name, run_dir,
                          num_calls=res.get("cycle_iterations") or 1)
        mark = "OK" if valid else (f"{len(viol)}V[cov={cats['coverage']} "
                                   f"ep={cats['endpoint']} deg={cats['degree']} "
                                   f"cyc={cats['cycle']}]")
        print(f"      [{label}] Run {r+1:>2}/{num_runs} E={res['energy']:>8.0f} "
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

    aggregate = {
        "best_energy": best_energy,
        "mean_energy": statistics.mean(r["energy"] for r in runs),
        "theoretical_min_energy": theo_min,
        "energy_gap_to_min": (best_energy - theo_min
                              if theo_min is not None else None),
        "approximation_ratio_best": approximation_ratio(best_energy, theo_min),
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
    return {
        "aggregate": aggregate, "per_run": runs, "analysis": analysis,
        "best_solution": ({f"{x},{y}": int(c) for (x, y), c in best_solution.items()}
                          if best_solution else None),
        "best_violations": best_violations,
        "_best_solution_obj": best_solution,
        "_best_energy": best_energy,
        "_valid_runs": valid_runs,
    }


def sa_to_ra_uplift(inst, seed_sol, seed_res, hybrid_block, theo_min):
    """EXPLIZITE Differenz SA-Startloesung -> RA-verfeinerte Loesung.
    Primaersignal: Verstoss-Anzahl + Validitaet (encoding- und aux-robust).
    Energie-Delta sekundaer (jede Methode auf ihrer eigenen CEGAR-finalen BQM
    -> nur grobe Orientierung; die belastbare Aussage ist Verstoss/Validitaet).
    seed_residual = normiertes SA-Seed-Defizit (die Haerte-Achse des Experiments,
    aus der ersten CEGAR-Iteration = Basis-QUBO, vgl. theo_min)."""
    seed_viol = verify(inst, seed_sol)
    seed_cats = categorize_violations(seed_viol)
    seed_n = len(seed_viol)
    seed_valid = seed_n == 0
    fe = seed_res.get("first_iter_energies") or []
    seed_base_e = min(fe) if fe else seed_res["energy"]
    if theo_min is None:
        seed_residual = None
    elif theo_min == 0:
        seed_residual = seed_base_e               # Edge: Grundzustand = 0
    else:
        seed_residual = (seed_base_e - theo_min) / abs(theo_min)

    runs = hybrid_block["per_run"]
    ra_best_n = len(hybrid_block["best_violations"])
    ra_best_valid = ra_best_n == 0
    deltas = [seed_n - r["n_violations"] for r in runs]
    return {
        "seed_energy": seed_res["energy"],
        "seed_base_energy": seed_base_e,
        "seed_residual": seed_residual,
        "seed_valid": seed_valid,
        "seed_n_violations": seed_n,
        "seed_violation_categories": seed_cats,
        "seed_cycle_iterations": seed_res.get("cycle_iterations"),
        "ra_best_energy": hybrid_block["_best_energy"],
        "ra_best_valid": ra_best_valid,
        "ra_best_n_violations": ra_best_n,
        "delta_violations_best": seed_n - ra_best_n,
        "delta_violations_mean": statistics.mean(deltas) if deltas else 0.0,
        "n_runs_improved": sum(1 for d in deltas if d > 0),
        "n_runs_rescued_to_valid": sum(1 for r in runs
                                       if (not seed_valid and r["valid"])),
        "rescued_invalid_to_valid": (not seed_valid) and ra_best_valid,
        "delta_energy_best_each_own_bqm":
            seed_res["energy"] - hybrid_block["_best_energy"],
        "note": ("Verstoss/Validitaet sind das belastbare SA->RA-Signal; "
                 "Energie-Delta nur grob (verschiedene CEGAR-finale BQMs)."),
    }


# ----------------------------------------------------------------------------
# Reverse-Tuning (nur s_target, EINMALIG; danach best_reverse.json)
# ----------------------------------------------------------------------------
def latest_best_reverse(encoding):
    pattern = str(ROOT / "results" / "hybrid_reverse_solver" /
                  f"reverse_tuning_{encoding}" / "*" / "best_reverse.json")
    cands = sorted(glob.glob(pattern))
    if not cands:
        return None, None
    p = cands[-1]
    try:
        return json.loads(Path(p).read_text(encoding="utf-8")), p
    except Exception:
        return None, None


def prep_instance(inst, encoding, A, B, M, use_filter):
    """Filter -> allowed, bqm, qstats, theo_min, ref_sol. Preprocessing IMMER
    vor dem Build (sofern use_filter)."""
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


def _score_reads(first_e, first_o, theo_min):
    """score = p_gs_read - resid (resid normiert falls theo_min<0, sonst roh)."""
    if not first_e:
        return -1e9, None, None
    tot = sum(first_o)
    if theo_min is not None:
        gs = sum(n for e, n in zip(first_e, first_o) if e <= theo_min + GS_EPS)
    else:
        gs = 0
    p_gs = gs / tot if tot else 0.0
    mean_e = sum(e * n for e, n in zip(first_e, first_o)) / tot if tot else 0.0
    if theo_min not in (None, 0):
        resid = (mean_e - theo_min) / abs(theo_min)
    else:
        resid = mean_e  # Edge (theo_min=0): rohe Residual-Energie
    return p_gs - resid, p_gs, resid


def tune_reverse(encoding, cfg, base, qpu_solver_name, use_filter, run_dir_root,
                 name_path):
    """1D-Grid ueber s_target auf REVERSE_TRAIN. Pro (Instanz, s) ein SA-Seed,
    REVERSE_RUNS_PER_TRIAL RA-Laeufe, gemittelter score = p_gs - resid.
    Schreibt reverse_tuning_<enc>/<ts>/best_reverse.json + summary.json."""
    A, B, M = cfg["A"], cfg["B"], cfg["M"]
    ts = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
    tdir = run_dir_root / f"reverse_tuning_{encoding}" / ts
    tdir.mkdir(parents=True, exist_ok=True)
    print(f"\n{'='*72}\nReverse-Tuning (s_target, {encoding})  -> {tdir}\n{'='*72}")
    print(f"TRAIN: {REVERSE_TRAIN}  Grid: {S_TARGET_GRID}  "
          f"runs/trial={REVERSE_RUNS_PER_TRIAL}")

    # Pro TRAIN-Instanz einmal vorbereiten + SA-Seed erzeugen (geteilt ueber s).
    prepared = []
    for nm in REVERSE_TRAIN:
        rel = name_path.get(nm)
        if rel is None:
            print(f"  [!] TRAIN-Instanz {nm} nicht im Haerte-Ranking - skip")
            continue
        inst = load_instance(str(ROOT / rel))
        allowed, _, _, bqm, theo_min = prep_instance(inst, encoding, A, B, M,
                                                     use_filter)
        emb, _, eseed, _ = select_best_embedding(bqm, base, EMBEDDING_SEEDS)
        if emb is None:
            print(f"  [!] {nm}: kein Embedding - skip")
            continue
        sa = solve_run_cegar_sa(inst, encoding, A, B, M, allowed,
                                SA_NUM_READS, SA_NUM_SWEEPS, SA_SEED_BASE,
                                A, cfg["cycle_max_iter"])
        prepared.append((nm, inst, allowed, emb, theo_min, sa["solution"]))
        print(f"  TRAIN {nm}: emb seed={eseed}, SA-Seed-Energie={sa['energy']:.0f}")

    if not prepared:
        print("[X] kein TRAIN-Setup -> Reverse-Tuning nicht moeglich.")
        sys.exit(1)

    grid_results = []
    best = None
    for s in S_TARGET_GRID:
        per_inst = []
        for nm, inst, allowed, emb, theo_min, seed_sol in prepared:
            rk = build_reverse_kwargs(seed_sol, s, cfg["num_reads"],
                                      cfg["cs_prefactor"])
            fe_all, fo_all = [], []
            for r in range(REVERSE_RUNS_PER_TRIAL):
                res = solve_run_penalty(inst, encoding, A, B, M, allowed, base,
                                        emb, rk, A, cfg["cycle_max_iter"],
                                        EMBEDDING_SEEDS[0] + r)
                qpu_budget.update(ROOT, res["qpu_us"], qpu_solver_name, tdir,
                                  num_calls=res.get("cycle_iterations") or 1)
                if res.get("first_iter_energies"):
                    fe_all += res["first_iter_energies"]
                    fo_all += res["first_iter_occurrences"]
            score, p_gs, resid = _score_reads(fe_all, fo_all, theo_min)
            per_inst.append({"instance": nm, "score": score,
                             "p_gs_read": p_gs, "resid": resid})
        mean_score = statistics.mean(p["score"] for p in per_inst)
        grid_results.append({"s_target": s, "mean_score": mean_score,
                             "per_instance": per_inst})
        print(f"  s_target={s:.2f}  mean_score={mean_score:+.4f}")
        if best is None or mean_score > best["mean_score"]:
            best = {"s_target": s, "mean_score": mean_score}

    boundary = best["s_target"] in (S_TARGET_GRID[0], S_TARGET_GRID[-1])
    best_reverse = {
        "encoding": encoding,
        "s_target": best["s_target"],
        "mean_score": best["mean_score"],
        "boundary_warning": boundary,
        "pause_us": RA_PAUSE_US, "ramp_us": RA_RAMP_US, "quench_us": RA_QUENCH_US,
        "grid": S_TARGET_GRID,
        "train_instances": [nm for nm, *_ in prepared],
        "runs_per_trial": REVERSE_RUNS_PER_TRIAL,
        "timestamp": datetime.now().isoformat(timespec="seconds"),
    }
    (tdir / "best_reverse.json").write_text(
        json.dumps(best_reverse, indent=2), encoding="utf-8")
    (tdir / "summary.json").write_text(json.dumps({
        "metadata": {"experiment": "reverse_tuning", "encoding": encoding,
                     "date": str(date.today()), "tuned_axis": "s_target (1D)",
                     "fixed": {"pause_us": RA_PAUSE_US, "ramp_us": RA_RAMP_US,
                               "quench_us": RA_QUENCH_US,
                               "num_reads": cfg["num_reads"],
                               "cs_prefactor": cfg["cs_prefactor"],
                               "penalties": {"A": A, "B": B, "M": M}}},
        "best_reverse": best_reverse,
        "grid_results": grid_results,
    }, indent=2), encoding="utf-8")
    if boundary:
        print(f"  [!] s_target-Gewinner {best['s_target']} liegt am Grid-Rand "
              f"- Grid ggf. erweitern.")
    print(f"  -> best s_target={best['s_target']}  ({tdir / 'best_reverse.json'})")
    return best["s_target"]


# ----------------------------------------------------------------------------
# main
# ----------------------------------------------------------------------------
def main():
    use_filter, overrides, positional = parse_cli(sys.argv[1:])
    num_runs = int(overrides.pop("num_runs", 10))
    max_instances = overrides.pop("max_instances", None)
    encoding = overrides.pop("qubo", DEFAULT_ENCODING)
    if encoding not in ENCODINGS:
        print(f"[X] --qubo={encoding} unbekannt (erlaubt: {ENCODINGS})")
        sys.exit(1)
    s_target_cli = overrides.pop("s_target", None)
    # blosse Flags ohne "=" landen in positional
    retune = "--retune" in positional
    do_analyze = "--no-analyze" not in positional
    do_visualize = "--no-visualize" not in positional
    positional = [p for p in positional if not p.startswith("--")]
    glob_over = {k: overrides[k] for k in
                 ("A", "B", "M", "cs_prefactor", "num_reads") if k in overrides}

    name_path, hardness_order, audit_rows, hardness_source = load_hardness(encoding)
    if positional:
        instances = []
        for p in positional:
            if p in name_path:                      # Name aus dem Haerte-Ranking
                instances.append((p, name_path[p]))
            else:                                   # Pfad oder WxH-Kurzform
                rp = resolve_instance_arg(p, {}, ROOT)
                instances.append((Path(rp).stem, rp))
    n = int(max_instances) if max_instances is not None else HYBRID_NUM_INSTANCES
    if audit_rows is not None and not positional:
        # ENCODING-SPEZIFISCH nach max_chain ranken (Ranking-Variable dieses
        # Experiments). Nur loesbare, embeddbare Instanzen (max_chain vorhanden),
        # aufsteigend sortiert. Tie: seed_residual, dann Name (deterministisch).
        cand = [r for r in audit_rows
                if r.get("sat_solvable") and r.get("max_chain") is not None]
        cand.sort(key=lambda r: (r["max_chain"], r.get("seed_residual") or 0.0,
                                 r["instance"]))
        # GLEICHMAESSIGER SPREAD ueber das max_chain-Spektrum (leicht -> hart,
        # inkl. beider Enden) statt der n leichtesten: zeigt den Uebergang, ab
        # dem RA das forward-QA schlaegt, und sichert x-Streuung fuer die
        # TTS-vs-max_chain-Regression.
        if len(cand) > n:
            idx = sorted({round(i * (len(cand) - 1) / (n - 1)) for i in range(n)})
            j = 0
            while len(idx) < n and j < len(cand):
                if j not in idx:
                    idx.append(j)
                j += 1
            cand = [cand[i] for i in sorted(idx)[:n]]
        instances = [(r["instance"], r["path"]) for r in cand]
        if cand:
            hardness_source += (f" -> max_chain-Spread "
                                f"[{cand[0]['max_chain']}..{cand[-1]['max_chain']}]")
    elif positional:
        pass  # instances bereits oben aus den Argumenten gesetzt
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

    run_dir_root = ROOT / "results" / "hybrid_reverse_solver"
    run_dir = run_dir_root / datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
    run_dir.mkdir(parents=True, exist_ok=True)

    cfg, src = load_tuned_config(encoding)
    for k, v in glob_over.items():
        cfg[k] = int(v) if k == "num_reads" else float(v)
    cfg["source"] = src + (" (+CLI-Override)" if glob_over else "")
    cfg["hardness_source"] = hardness_source

    print("=" * 72)
    print("hybrid_reverse_solver - Hybrid (SA+Reverse) vs. getuntes forward-QA")
    print("=" * 72)
    print(f"Output:    {run_dir}")
    print(f"Encoding:  {encoding}")
    print(f"Instanzen: {len(instances)} (haertesortiert via {hardness_source}): "
          f"{[n for n, _ in instances]}")
    print(f"Runs:      {num_runs}/Instanz/Methode, Filter={use_filter}")
    print(f"QA-Config: A={cfg['A']:.0f} B={cfg['B']:.0f} M={cfg['M']:.0f} "
          f"cs={cfg['cs_prefactor']} anneal={cfg['anneal']} "
          f"reads={cfg['num_reads']}  <- {cfg['source']}")
    print(f"SA-Seed:   {SA_NUM_READS} reads x {SA_NUM_SWEEPS} sweeps "
          f"(Penalties wie QA, CEGAR)")

    print(f"\nVerbinde zu DWaveSampler ({SOLVER_NAME})...")
    base = DWaveSampler(token=token, solver=SOLVER_NAME)
    qpu_solver_name = base.solver.name
    topology = base.properties.get("topology", {}).get("type", "?")
    print(f"  Solver: {qpu_solver_name} (topology: {topology})")

    # --- Reverse-Distanz s_target: CLI > best_reverse.json > Tuning ---
    if s_target_cli is not None:
        s_target = float(s_target_cli)
        s_source = "CLI --s_target"
    else:
        br, brp = (None, None) if retune else latest_best_reverse(encoding)
        if br is not None:
            s_target = float(br["s_target"])
            s_source = f"best_reverse.json ({Path(brp).parent.name})"
        else:
            s_target = tune_reverse(encoding, cfg, base, qpu_solver_name,
                                    use_filter, run_dir_root, name_path)
            s_source = "frisch getunt"
    print(f"\nReverse:   s_target={s_target}  (pause={RA_PAUSE_US}us, "
          f"ramp={RA_RAMP_US}us, quench={RA_QUENCH_US}us)  <- {s_source}")

    results = {}
    draws = []
    for rank, (name, rel) in enumerate(instances):
        path = str(ROOT / rel) if not Path(rel).is_absolute() else rel
        inst = load_instance(path)
        size = f"{inst.WIDTH}x{inst.HEIGHT}"
        print(f"\n[{rank+1}/{len(instances)}] {name} ({size}, "
              f"{inst.NUM_COLORS} Farben)")
        A, B, M = cfg["A"], cfg["B"], cfg["M"]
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
        if emb is None:
            print(f"    [X] kein Embedding -> Instanz uebersprungen")
            per_inst["qa"] = {"embedding_failed": True}
            per_inst["hybrid"] = {"embedding_failed": True}
            results[name] = per_inst
            write_summary(run_dir, encoding, cfg, num_runs, use_filter,
                          qpu_solver_name, topology, s_target, s_source, results)
            continue
        print(f"    Embedding: seed={emb_seed} "
              f"qubits={emb_metrics['physical_qubits']} "
              f"max_chain={emb_metrics['max_chain_length']} "
              f"mean={emb_metrics['mean_chain_length']:.2f} "
              f"std={emb_metrics['std_chain_length']:.2f}  ({emb_wall*1000:.0f} ms)")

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
        emb_block = {**emb_metrics, "chosen_seed": emb_seed,
                     "find_embedding_wall_seconds": emb_wall,
                     "candidate_seeds": EMBEDDING_SEEDS}
        cycle_penalty = A
        cycle_max_iter = cfg["cycle_max_iter"]

        # --- Methode qa: getuntes forward-QA ---
        print("  --- qa (forward) ---")
        fwd_kwargs = build_forward_kwargs(cfg["anneal"], cfg["num_reads"],
                                          cfg["cs_prefactor"])
        qa = run_method(inst, encoding, allowed, A, B, M, base, emb, fwd_kwargs,
                        cycle_penalty, cycle_max_iter, theo_min, num_runs,
                        qpu_solver_name, run_dir, "qa")

        # --- Methode hybrid: getuntes SA -> Seed -> Reverse Annealing ---
        print("  --- hybrid (SA-Seed + reverse) ---")
        sa_seed = solve_run_cegar_sa(inst, encoding, A, B, M, allowed,
                                     SA_NUM_READS, SA_NUM_SWEEPS, SA_SEED_BASE,
                                     cycle_penalty, cycle_max_iter)
        sv = verify(inst, sa_seed["solution"])
        print(f"      [seed] SA-Startloesung E={sa_seed['energy']:.0f} "
              f"{'OK' if not sv else f'{len(sv)}V'} "
              f"cyc_it={sa_seed.get('cycle_iterations')}")
        rev_kwargs = build_reverse_kwargs(sa_seed["solution"], s_target,
                                          cfg["num_reads"], cfg["cs_prefactor"])
        hybrid = run_method(inst, encoding, allowed, A, B, M, base, emb,
                            rev_kwargs, cycle_penalty, cycle_max_iter, theo_min,
                            num_runs, qpu_solver_name, run_dir, "hybrid")
        uplift = sa_to_ra_uplift(inst, sa_seed["solution"], sa_seed, hybrid,
                                 theo_min)
        print(f"      [uplift] seed {uplift['seed_n_violations']}V -> "
              f"RA-best {uplift['ra_best_n_violations']}V "
              f"(d={uplift['delta_violations_best']:+d}, "
              f"rescued={uplift['rescued_invalid_to_valid']}, "
              f"improved {uplift['n_runs_improved']}/{num_runs})")

        common = {"penalties": {"A": A, "B": B, "M": M},
                  "qubo": qubo_block, "preprocessing": prep_block,
                  "embedding": emb_block, "embedding_failed": False}
        qa_full = {**common, "method": "qa",
                   "config": {"anneal": cfg["anneal"],
                              "cs_prefactor": cfg["cs_prefactor"],
                              "num_reads": cfg["num_reads"],
                              "cycle_max_iter": cycle_max_iter,
                              "param_source": cfg["source"]},
                   **{k: qa[k] for k in ("aggregate", "per_run", "analysis",
                                         "best_solution", "best_violations")}}
        hy_full = {**common, "method": "hybrid",
                   "config": {"reverse": {"s_target": s_target,
                                          "pause_us": RA_PAUSE_US,
                                          "ramp_us": RA_RAMP_US,
                                          "quench_us": RA_QUENCH_US,
                                          "s_target_source": s_source},
                              "sa_seed": {"num_reads": SA_NUM_READS,
                                          "num_sweeps": SA_NUM_SWEEPS,
                                          "seed_base": SA_SEED_BASE},
                              "cs_prefactor": cfg["cs_prefactor"],
                              "num_reads": cfg["num_reads"],
                              "cycle_max_iter": cycle_max_iter,
                              "param_source": cfg["source"]},
                   "sa_to_ra_uplift": uplift,
                   **{k: hybrid[k] for k in ("aggregate", "per_run", "analysis",
                                             "best_solution", "best_violations")}}
        per_inst["qa"] = qa_full
        per_inst["hybrid"] = hy_full
        results[name] = per_inst
        for label, blk in (("qa", qa), ("hybrid", hybrid)):
            if blk["_best_solution_obj"] is not None:
                draws.append((name, label, inst, blk["_best_solution_obj"],
                              blk["_best_energy"], blk["_valid_runs"], num_runs))
        # inkrementell sichern (abbruchsicher)
        write_summary(run_dir, encoding, cfg, num_runs, use_filter,
                      qpu_solver_name, topology, s_target, s_source, results)

    write_summary(run_dir, encoding, cfg, num_runs, use_filter,
                  qpu_solver_name, topology, s_target, s_source, results)
    write_analysis(run_dir, results)

    for name, label, inst, sol, e, valid, total in draws:
        try:
            draw_instance(inst=inst, solution=sol, show=False,
                          out_path=str(run_dir / f"sol_{name}_{label}.png"),
                          title=f"{name} / {label}  E={e:.0f} ({valid}/{total} OK)")
        except Exception as ex:
            print(f"  [!] Zeichnen {name}/{label}: {ex}")

    print(f"\n  {qpu_budget.format_summary(qpu_budget.load(ROOT))}")
    print(f"\nSummary:  {run_dir / 'summary.json'}")
    if do_analyze:
        _run_script(SRC / "hybrid_reverse_solver" / "analyze.py", run_dir)
    if do_visualize:
        _run_script(SRC / "hybrid_reverse_solver" / "visualize.py", run_dir)


def _run_script(script, run_dir):
    try:
        subprocess.run([sys.executable, "-u", str(script), str(run_dir)],
                       check=False)
    except Exception as e:
        print(f"  [!] {script.name} fehlgeschlagen: {e}")


def write_summary(run_dir, encoding, cfg, num_runs, use_filter, qpu_solver_name,
                  topology, s_target, s_source, results):
    summary = {
        "metadata": {
            "experiment_name": "hybrid_reverse_solver",
            "date": str(date.today()),
            "timestamp": datetime.now().isoformat(timespec="seconds"),
            "solver": "QuantumAnnealing",
            "encoding": encoding,
            "methods": ["qa", "hybrid"],
            "method_description": {
                "qa": "getuntes pure forward QA (Pause-Schedule) + CEGAR",
                "hybrid": "getuntes SA -> bestes Sample seedet Reverse Annealing "
                          "(s_target getunt) + CEGAR",
            },
            "library": "dwave-system",
            "library_version": lib_version("dwave-system"),
            "qpu_solver": qpu_solver_name,
            "qpu_topology": topology,
            "source_module": "experiments/analyses/hybrid_reverse_solver/run.py",
            "embedding_selection":
                "min max_chain_length ueber Seeds (Tie: std, Qubits), 0 QPU",
            "cycle_handling": "CEGAR (add_cycle_penalty) auf der QPU",
            "hardness_source": cfg.get("hardness_source"),
            "reverse_schedule": {"s_target": s_target, "s_target_source": s_source,
                                 "pause_us": RA_PAUSE_US, "ramp_us": RA_RAMP_US,
                                 "quench_us": RA_QUENCH_US},
        },
        "config": {
            "num_runs": num_runs,
            "filter_used": use_filter,
            "embedding_seeds": EMBEDDING_SEEDS,
            "penalties": {"A": cfg["A"], "B": cfg["B"], "M": cfg["M"]},
            "cs_prefactor": cfg["cs_prefactor"],
            "qa_anneal": cfg["anneal"],
            "num_reads": cfg["num_reads"],
            "cycle_max_iter": cfg["cycle_max_iter"],
            "sa_seed": {"num_reads": SA_NUM_READS, "num_sweeps": SA_NUM_SWEEPS,
                        "seed_base": SA_SEED_BASE},
            "param_source": cfg["source"],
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
        for m in ("qa", "hybrid"):
            blk = per.get(m, {})
            if blk and not blk.get("embedding_failed"):
                analysis[name][m] = blk.get("analysis")
    (run_dir / "analysis.json").write_text(
        json.dumps(analysis, indent=2), encoding="utf-8")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n[Abbruch] QPU-Budget ist nach jedem Call verbucht; "
              "Teil-Ergebnisse stehen in summary.json.")
        sys.exit(130)

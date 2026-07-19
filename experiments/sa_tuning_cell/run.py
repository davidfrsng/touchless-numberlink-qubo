"""SA-Hyperparameter-Tuning mit Generalisierung (cell-Encoding, Simulated Annealing).

SA-Pendant zu qa_tuning_cell. Identische Tuning-Mechanik (TRAIN/TEST-Split,
kontinuierliche Zielmetrik score = p_gs - alpha*resid, Coordinate-Descent,
Baseline-Vergleich, Crash-Sicherheit, inkrementelle Outputs) - nur der Solver
unterscheidet sich: dwave.samplers.SimulatedAnnealingSampler (neal) auf CPU
statt QPU. Daher KEIN Embedding, KEIN chain_strength, KEIN Anneal-Schedule,
KEIN QPU-Budget.

Getunte Achse (genau eine): die GEKOPPELTE Aufteilung num_reads x num_sweeps
entlang einer ISO-COMPUTE-Kurve (Produkt num_reads*num_sweeps ~ konstant
= COMPUTE_REF). Variiert wird nur die Aufteilung "viele-reads/wenige-sweeps"
<-> "wenige-reads/viele-sweeps" bei gleichem Gesamt-Rechenaufwand - das isoliert
die Frage "mehr Samples vs. tieferes Annealing" von "einfach mehr Compute".
cs_prefactor (QA) entfaellt bei SA (keine Chains); beta_range/beta_schedule
bleiben auf dem neal-Default; Strafparameter A/B/M sind fix (nicht getunt).

CEGAR-Kappe dynamisch: flach im Scan (Default 2), tief in der finalen
Bestaetigung (Default 5) - bricht dank dynamischem CEGAR trotzdem frueh ab.

Zielmetrik (read-level, KONTINUIERLICH - kein Schwellensprung):
  p_gs = Anteil reads mit Energie ~ theo_min (Grundzustands-Trefferrate).
  resid = (<E>_reads - theo_min)/|theo_min|  (normierte Residual-Energie >=0).
  score_instanz = p_gs - RESID_ALPHA * resid
  Tuning-Objective = Mittel der score_instanz ueber alle TRAIN-Instanzen.

Kein QPU-Budget-Gate: SA laeuft lokal auf der CPU. Alle Configs werden gescannt.

Aufruf:
  python run.py [--no-filter] [--runs_per_trial=10] [--num_final=10]
                [--scan_cycle_max_iter=2] [--final_cycle_max_iter=5]
                [--resid_alpha=1.0] [--A=2 --B=1 --M=4]
                [--skip_scan=true ...]  (Phase 1 ueberspringen, CLI-Config nutzen)

Outputs (results/sa_tuning_cell/_generalization/<timestamp>/):
  - summary.json   (beste Config, TRAIN-/TEST-Resultate, Begruendung, Seeds,
                    Baseline-Vergleich, komplette Such-Historie)
  - analysis.json  (analyze_runs je Instanz, TRAIN+TEST)
  - sa_tuning_<instanz>.png  (beste Loesung je Instanz unter der besten Config)
"""
import sys
import os
import json
import time
import statistics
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

from sa_solver_easy import load_instance  # noqa: E402
from qubo import (  # noqa: E402
    build_bqm_fixed, theoretical_min_energy, reference_solution)
from cegar_sa import solve_run_cegar_sa  # noqa: E402
from solution_verifier import verify  # noqa: E402
from visualize import draw_instance  # noqa: E402
from analyze import analyze_runs  # noqa: E402
from benchmark_stats import categorize_violations, tts_99  # noqa: E402
from preprocessing import (  # noqa: E402
    endpoint_color_filter, manhattan_distance_filter,
    degree_consistency_filter)
from experiment_utils import parse_cli, latest_best_penalty  # noqa: E402

ENCODING = "cell"
GS_EPS = 0.5

# Strafparameter sind instanzuebergreifend gleich und werden in DIESEM Script
# NICHT getunt. Sie kommen aus dem Experiment penalty_tuning_cell (neuester Lauf
# in results/penalty_tuning_cell/) oder via --A/--B/--M. Es gibt KEINEN Default
# - das Penalty-Tuning ist klassisch und gilt fuer QA wie SA gleichermassen.

# Disjunkte Saetze, identisch zu qa_tuning_cell (maximale SA-vs-QA-
# Vergleichbarkeit auf denselben Instanzen). Auf TRAIN wird getunt, auf TEST
# nur gemessen (Generalisierung).
TRAIN_INSTANCES = [
    ("6x6_v6", "data/6x6/normal/v6.py"),    # leicht
    ("5x5_v3", "data/5x5/normal/v3.py"),    # mittel
    ("5x5_v5", "data/5x5/normal/v5.py"),    # mittel, chain-break-anfaellig
    ("6x6_v5", "data/6x6/normal/v5.py"),    # hart-Anker
]
TEST_INSTANCES = [
    ("5x5_v7",  "data/5x5/normal/v7.py"),
    ("5x5_v10", "data/5x5/normal/v10.py"),
    ("5x5_v16", "data/5x5/normal/v16.py"),
    ("5x5_v1",  "data/5x5/normal/v1.py"),
    ("5x5_v17", "data/5x5/normal/v17.py"),
    ("5x5_v18", "data/5x5/normal/v18.py"),
    ("5x7_v3",  "data/5x7/normal/v3.py"),
    ("5x5_v4",  "data/5x5/normal/v4.py"),
    ("5x5_v6",  "data/5x5/normal/v6.py"),
    ("5x5_v15", "data/5x5/normal/v15.py"),
    ("5x5_v19", "data/5x5/normal/v19.py"),
]

# CEGAR dynamisch (Obergrenze, bricht ab sobald zyklenfrei): flache Kappe im
# Scan, tiefere Kappe in der Bestaetigung.
SCAN_CYCLE_MAX_ITER = 2
FINAL_CYCLE_MAX_ITER = 5

# Gewicht der normierten Residual-Energie in score = p_gs - RESID_ALPHA*resid.
RESID_ALPHA = 1.0

# Gekoppelte Achse num_reads x num_sweeps entlang der ISO-COMPUTE-Kurve: jeder
# Kandidat haelt num_reads*num_sweeps ~ COMPUTE_REF konstant und variiert nur
# die Aufteilung. COMPUTE_REF = 1e6 (festes Compute-Budget). Reihenfolge:
# viele-reads/wenige-sweeps -> umgekehrt.
COMPUTE_REF = 1_000_000
SAMPLING_CANDIDATES = [
    {"num_reads": 2000, "num_sweeps": 500},
    {"num_reads": 1000, "num_sweeps": 1000},
    {"num_reads": 500,  "num_sweeps": 2000},
    {"num_reads": 250,  "num_sweeps": 4000},
    {"num_reads": 125,  "num_sweeps": 8000},
    {"num_reads": 62,   "num_sweeps": 16000},
    {"num_reads": 31,   "num_sweeps": 32000},
]
SEARCH_DIMS = [
    ("sampling", SAMPLING_CANDIDATES),
]
DIM_RATIONALE = {
    "sampling": "Gekoppelte Achse num_reads x num_sweeps entlang der "
                "Iso-Compute-Kurve (Produkt 1e6 fix): viele-reads/wenige-"
                "sweeps vs wenige-reads/viele-sweeps. Isoliert 'mehr Samples vs "
                "tieferes Annealing' von 'einfach mehr Compute'. Einzige getunte "
                "Achse - cs_prefactor entfaellt bei SA, beta bleibt neal-Default.",
}
# Startpunkt (Mittel-Split).
DEFAULT_PARAMS = {
    "sampling": {"num_reads": 1000, "num_sweeps": 1000},
    "cycle_max_iter": SCAN_CYCLE_MAX_ITER,
}
# Untuned Baseline: EXAKT die Parameter des Baseline-Modells
# (sat_sa_qa_cell_baseline) -> 1000 reads x 1000 sweeps. So misst der
# Vorher-Nachher-Vergleich den Tuning-Gewinn gegen genau die berichtete Baseline.
BASELINE_SAMPLING = {"num_reads": 1000, "num_sweeps": 1000}

# Globale, durch main() gesetzte Penalties (kein Default - s.o.).
_A = [None, None, None]
_RUN_SEEDS = {"train_base": 42, "final_base": 100}


def _sampling_of(params):
    return params["sampling"]


def params_key(params):
    s = params["sampling"]
    return (s["num_reads"], s["num_sweeps"], params["cycle_max_iter"])


def build_ctx(name, rel_path, A, B, M, use_filter):
    """Pro Instanz: Filter, BQM (fuer theo_min + Variablenzahl), theo_min."""
    path = str(ROOT / rel_path)
    inst = load_instance(path)
    if use_filter:
        allowed = endpoint_color_filter(inst)
        allowed = manhattan_distance_filter(inst, allowed)
        allowed = degree_consistency_filter(inst, allowed)
    else:
        allowed = None
    bqm = build_bqm_fixed(inst, encoding=ENCODING, A=A, B=B, M=M, allowed=allowed)
    ref = reference_solution(inst)
    theo_min = (theoretical_min_energy(bqm, inst, ENCODING, ref, allowed)
                if ref is not None else None)
    return {
        "name": name, "path": path, "inst": inst, "allowed": allowed,
        "bqm": bqm, "theo_min": theo_min, "ref_sol": ref,
    }


def eval_instance(ctx, params, runs_per_trial, seed_base, run_dir,
                  collect_solution=False):
    """RUNS_PER_TRIAL SA-Laeufe (CEGAR) auf EINER Instanz. Gibt Metriken
    (p_gs read-level, Residual-Energie, Erfolgsrate, Verstoesse) + optional
    Runs/Bestloesung zurueck. p_gs/Residual aus der READ-Verteilung der ersten
    CEGAR-Iteration (Basis-QUBO)."""
    A, B, M = _A
    inst, allowed, theo_min = ctx["inst"], ctx["allowed"], ctx["theo_min"]
    smp = params["sampling"]
    num_reads, num_sweeps = smp["num_reads"], smp["num_sweeps"]
    runs, reads_gs, reads_tot, e_weighted = [], 0, 0, 0.0
    best_e, best_sol = float("inf"), None
    for r in range(runs_per_trial):
        t0 = time.time()
        res = solve_run_cegar_sa(inst, ENCODING, A, B, M, allowed,
                                 num_reads, num_sweeps, seed_base + r,
                                 A, params["cycle_max_iter"])
        wall = time.time() - t0
        sol = res["solution"]
        viol = verify(inst, sol)
        runs.append({
            "run_index": r + 1, "energy": res["energy"], "wall_seconds": wall,
            # SA hat kein QPU/keine Chains -> 0, damit das analyze_runs-Schema
            # (geteiltes QA-Modul) unveraendert wiederverwendbar bleibt.
            "qpu_access_us": 0,
            "chain_break_fraction_best": 0.0,
            "chain_break_fraction_mean": 0.0,
            "chain_break_fraction_max": 0.0,
            "num_reads_effective": res.get("num_reads_effective", num_reads),
            "valid": len(viol) == 0, "n_violations": len(viol),
            "violation_categories": categorize_violations(viol),
            "cycle_iterations": res.get("cycle_iterations"),
            "repaired_by_sat": False,
        })
        fe, fo = res.get("first_iter_energies"), res.get("first_iter_occurrences")
        if fe:
            tot = sum(fo)
            reads_tot += tot
            reads_gs += sum(n for e, n in zip(fe, fo) if e <= theo_min + GS_EPS)
            e_weighted += sum(e * n for e, n in zip(fe, fo))
        if res["energy"] < best_e:
            best_e, best_sol = res["energy"], sol
    p_gs = reads_gs / reads_tot if reads_tot else 0.0
    if reads_tot and theo_min != 0:
        resid = (e_weighted / reads_tot - theo_min) / abs(theo_min)
    elif reads_tot:
        # theo_min kann 0 sein -> nicht normieren, rohe Residual-Energie.
        resid = e_weighted / reads_tot - theo_min
    else:
        resid = None
    sr = statistics.mean(1.0 if rr["valid"] else 0.0 for rr in runs)
    vio = statistics.mean(rr["n_violations"] for rr in runs)
    if resid is not None:
        score = p_gs - RESID_ALPHA * resid
    else:
        score = p_gs - RESID_ALPHA  # resid unbekannt -> pessimistisch
    out = {"score": score, "p_gs": p_gs, "resid": resid, "success_rate": sr,
           "mean_violations": vio, "best_energy": best_e}
    if collect_solution:
        out["runs"] = runs
        out["best_solution"] = best_sol
        out["best_violations"] = verify(inst, best_sol) if best_sol else []
    return out


def main():
    use_filter, overrides, positional = parse_cli(sys.argv[1:])

    RUNS_PER_TRIAL = int(overrides.get("runs_per_trial", 5))
    NUM_FINAL = int(overrides.get("num_final", 5))
    global RESID_ALPHA
    RESID_ALPHA = float(overrides.get("resid_alpha", RESID_ALPHA))
    scan_cycle = int(overrides.get("scan_cycle_max_iter", SCAN_CYCLE_MAX_ITER))
    final_cycle = int(overrides.get("final_cycle_max_iter", FINAL_CYCLE_MAX_ITER))
    DEFAULT_PARAMS["cycle_max_iter"] = scan_cycle
    measure_baseline = str(overrides.get("baseline", "true")).lower() in (
        "true", "1", "yes")
    skip_scan = str(overrides.get("skip_scan", "false")).lower() in (
        "true", "1", "yes")
    # Start-/Best-Config per CLI (z.B. fuer --skip_scan): --num_reads/--num_sweeps.
    if "num_reads" in overrides or "num_sweeps" in overrides:
        DEFAULT_PARAMS["sampling"] = {
            "num_reads": int(overrides.get("num_reads",
                                           DEFAULT_PARAMS["sampling"]["num_reads"])),
            "num_sweeps": int(overrides.get("num_sweeps",
                                            DEFAULT_PARAMS["sampling"]["num_sweeps"]))}
    # Penalty-Quelle: CLI-Override > neuester penalty_tuning_<enc>-Lauf in
    # results/. KEIN Default - ohne penalty_tuning-Ergebnis (oder vollstaendige
    # --A/--B/--M) wird abgebrochen.
    _best, _bp_src = latest_best_penalty(ROOT, ENCODING)
    has_cli = all(k in overrides for k in ("A", "B", "M"))
    if _best is None and not has_cli:
        print(f"[X] Keine Penalty gefunden: weder ein penalty_tuning_{ENCODING}-"
              "Lauf in results/ noch vollstaendige --A/--B/--M. Zuerst "
              f"'python experiments/penalty_tuning_{ENCODING}/run.py' "
              "ausfuehren.")
        sys.exit(1)
    base = _best or {}
    A = float(overrides.get("A", base.get("A")))
    B = float(overrides.get("B", base.get("B")))
    M = float(overrides.get("M", base.get("M", 0.0)))
    penalty_source = ("CLI-Override" if any(k in overrides for k in ("A", "B", "M"))
                      else f"penalty_tuning_{ENCODING} "
                           f"({Path(_bp_src).parent.name})")
    _A[0], _A[1], _A[2] = A, B, M

    RUN_DIR = (ROOT / "results" / "sa_tuning_cell" / "_generalization" /
               datetime.now().strftime("%Y-%m-%d_%H-%M-%S"))
    RUN_DIR.mkdir(parents=True, exist_ok=True)

    print(f"Output:   {RUN_DIR}")
    print(f"Encoding: {ENCODING} (Simulated Annealing, neal)")
    print(f"Penalty:  A={A:.0f} B={B:.0f} M={M:.0f} (Quelle: {penalty_source})")
    print(f"Achse:    num_reads x num_sweeps iso-compute (Produkt ~ "
          f"{COMPUTE_REF:.0e}), {len(SAMPLING_CANDIDATES)} Splits, "
          f"{RUNS_PER_TRIAL} Runs/Config")
    print(f"CEGAR:    Scan-Kappe={scan_cycle}, Final-Kappe={final_cycle} "
          f"(dynamisch: bricht ab sobald zyklenfrei)")
    print(f"TRAIN:    {[n for n, _ in TRAIN_INSTANCES]}")
    print(f"TEST:     {[n for n, _ in TEST_INSTANCES]}")

    print("\n[Setup] Instanzen laden, filtern, theo_min bestimmen...")
    train_ctx, test_ctx = [], []
    for label, items, bucket in (("TRAIN", TRAIN_INSTANCES, train_ctx),
                                 ("TEST", TEST_INSTANCES, test_ctx)):
        for name, rel in items:
            c = build_ctx(name, rel, A, B, M, use_filter)
            bucket.append(c)
            print(f"  {label} {name}: {len(c['bqm'].variables)} Vars / "
                  f"{len(c['bqm'].quadratic)} Quad, theo_min={c['theo_min']}")
    if any(c["theo_min"] is None for c in train_ctx + test_ctx):
        print("[X] Mind. eine Instanz ohne Referenzloesung (theo_min=None).")
        sys.exit(1)

    n_train = len(train_ctx)
    history, eval_cache = [], {}

    def eval_config(params):
        key = params_key(params)
        if key in eval_cache:
            return eval_cache[key]
        per_inst, scores = {}, []
        for c in train_ctx:
            m = eval_instance(c, params, RUNS_PER_TRIAL,
                              _RUN_SEEDS["train_base"], RUN_DIR)
            per_inst[c["name"]] = m
            scores.append(m["score"])
        mean_score = statistics.mean(scores) if scores else -1e9
        out = {"mean_score": mean_score, "per_instance": per_inst}
        eval_cache[key] = out
        return out

    def scan(dim, values, best_params, best_score, phase):
        print(f"\n  Scan '{dim}'  [{DIM_RATIONALE[dim]}]")
        for val in values:
            cand = dict(best_params)
            cand[dim] = val
            if params_key(cand) in eval_cache:
                continue
            res = eval_config(cand)
            tag = " *" if res["mean_score"] > best_score else ""
            pgs = {k: round(v["p_gs"], 2) for k, v in res["per_instance"].items()}
            print(f"    {dim}={val}: mean_score={res['mean_score']:.4f} "
                  f"p_gs/Inst={pgs}{tag}")
            history.append({"phase": phase, "dim": dim, "value": str(val),
                            "params": str(params_key(cand)),
                            "mean_score": res["mean_score"],
                            "per_instance": {k: {"p_gs": v["p_gs"],
                                                 "resid": v["resid"],
                                                 "success_rate": v["success_rate"]}
                                             for k, v in res["per_instance"].items()}})
            if res["mean_score"] > best_score:
                best_score, best_params = res["mean_score"], cand
        return best_params, best_score

    # Phase 1: Coordinate Descent (genau eine Achse; per --skip_scan ueberspringbar)
    best_params = dict(DEFAULT_PARAMS)
    best_score = float("nan")
    boundary_warn = []
    if skip_scan:
        print("\n[Phase 1 UEBERSPRUNGEN] --skip_scan: nutze CLI-Config direkt: "
              f"{best_params}")
    else:
        print("\n[Phase 1] Coordinate-Descent auf TRAIN (gemittelte Zielmetrik)")
        base_res = eval_config(best_params)
        best_score = base_res["mean_score"]
        history.append({"phase": "init", "params": str(params_key(best_params)),
                        "mean_score": best_score})
        print(f"  Start mean_score={best_score:.4f}")
        for dim, values in SEARCH_DIMS:
            best_params, best_score = scan(dim, values, best_params,
                                           best_score, "scan")
        print(f"\n[Phase 1 fertig] Beste Config (mean_score={best_score:.4f}): "
              f"{best_params}")

        # Boundary-Diagnose: liegt der Gewinner am Rand der Split-Liste, ist der
        # Iso-Compute-Bereich evtl. zu eng - bewusst sichtbar machen.
        reads_vals = [s["num_reads"] for s in SAMPLING_CANDIDATES]
        bp_reads = best_params["sampling"]["num_reads"]
        if bp_reads in (max(reads_vals), min(reads_vals)):
            boundary_warn.append(
                f"sampling-Split am Rand (num_reads={bp_reads}) -> "
                f"Iso-Compute-Aufteilung ggf. erweitern und erneut tunen.")
            print("  [!] BOUNDARY-WARNUNG: " + boundary_warn[0])

    # Phase 2: Bestaetigung auf TRAIN und TEST. CEGAR-Kappe auf Final-Wert.
    final_params = dict(best_params)
    final_params["cycle_max_iter"] = final_cycle
    baseline_params = {"sampling": dict(BASELINE_SAMPLING),
                       "cycle_max_iter": final_cycle}

    train_final, test_final = {}, {}
    train_baseline, test_baseline = {}, {}

    def pack(results):
        return {n: {"valid_runs": m.get("valid_runs", 0),
                    "total_runs": m.get("total_runs", 0),
                    "success_rate": (m["valid_runs"] / m["total_runs"]
                                     if m.get("total_runs") else 0.0),
                    "read_level_p_gs": m["p_gs"], "residual_energy": m["resid"],
                    "best_energy": m["best_energy"],
                    "tts_99_wall_seconds": m.get("tts_99_wall_s")}
                for n, m in results.items()}

    def write_outputs():
        """summary.json + analysis.json aus dem AKTUELLEN Stand. Voll
        abgesichert - ein Schreibfehler darf den Lauf nie killen."""
        try:
            bs = final_params["sampling"]
            summary = {
                "metadata": {
                    "experiment_name": "sa_tuning_cell_generalization",
                    "date": str(date.today()),
                    "timestamp": datetime.now().isoformat(timespec="seconds"),
                    "encoding": ENCODING,
                    "solver": "SimulatedAnnealing (neal)",
                    "optimizer": ("skip_scan (CLI-Config)" if skip_scan else
                                  "coordinate-descent (1 Achse: sampling)"),
                    "source_module": "experiments/sa_tuning_cell/run.py",
                    "complete": _DONE[0],
                },
                "objective": {
                    "metric": "score = p_gs - resid_alpha * resid (kontinuierlich)",
                    "p_gs": "read-level Grundzustands-Trefferrate (Anteil reads "
                            "mit E ~ theo_min)",
                    "resid": "(<E>_reads - theo_min)/|theo_min|, normierte "
                             "Residual-Energie (monoton mit Zielenergie, "
                             "Penalties fix)",
                    "resid_alpha": RESID_ALPHA,
                    "train_objective": "Mittel der per-Instanz-Scores ueber TRAIN",
                },
                "coordinate_descent": {
                    "order": [d for d, _ in SEARCH_DIMS],
                    "rationale": DIM_RATIONALE,
                    "skip_scan": skip_scan,
                    "tuned_axes": ["num_reads x num_sweeps (iso-compute Split)"],
                    "boundary_warning": boundary_warn,
                    "fixed_not_scanned": {
                        "compute_ref_reads_times_sweeps": COMPUTE_REF,
                        "beta": "neal-Default (automatisch aus BQM)",
                        "cycle_max_iter_scan": scan_cycle,
                        "cycle_max_iter_final": final_cycle,
                    },
                },
                "penalties": {"A": A, "B": B, "M": M,
                              "note": "instanzuebergreifend fix, nicht getunt; "
                                      "Default = getuntes QA-Cell-Ergebnis"},
                "seeds": {
                    "train_run_seed_base": _RUN_SEEDS["train_base"],
                    "final_run_seed_base": _RUN_SEEDS["final_base"],
                },
                "best_config": {
                    "num_reads": bs["num_reads"],
                    "num_sweeps": bs["num_sweeps"],
                    "cycle_max_iter_scan": scan_cycle,
                    "cycle_max_iter_final": final_cycle,
                    "A": A, "B": B, "M": M, "train_mean_score": best_score,
                },
                "train_instances": [n for n, _ in TRAIN_INSTANCES],
                "test_instances": [n for n, _ in TEST_INSTANCES],
                "train_results": pack(train_final),
                "test_results_generalization": pack(test_final),
                "baseline_results": {
                    "note": "untuned Referenz (neal-typisch: num_sweeps=1000, "
                            "reads iso-compute) - identische Bedingungen wie tuned",
                    "config": dict(BASELINE_SAMPLING),
                    "train": pack(train_baseline),
                    "test": pack(test_baseline),
                } if measure_baseline else None,
                "tuning_gain": ({
                    n: {"delta_p_gs": round(
                            train_final[n]["p_gs"] - train_baseline[n]["p_gs"], 4),
                        "delta_resid": (
                            round(train_baseline[n]["resid"]
                                  - train_final[n]["resid"], 4)
                            if train_final[n]["resid"] is not None
                            and train_baseline[n]["resid"] is not None else None)}
                    for n in train_final if n in train_baseline}
                    if measure_baseline else None),
                "search_history": history,
            }
            (RUN_DIR / "summary.json").write_text(
                json.dumps(summary, indent=2), encoding="utf-8")
            analysis = {}
            for n, m in {**train_final, **test_final}.items():
                if m.get("runs"):
                    analysis[n] = analyze_runs(m["runs"], m["best_energy"])
            (RUN_DIR / "analysis.json").write_text(
                json.dumps(analysis, indent=2), encoding="utf-8")
        except Exception as e:
            print(f"    [!] write_outputs fehlgeschlagen: "
                  f"{type(e).__name__}: {e}", flush=True)

    def safe_draw(c, m, label):
        if not m.get("best_solution"):
            return
        try:
            valid = m.get("valid_runs", 0)
            png = RUN_DIR / f"sa_tuning_{c['name']}.png"
            draw_instance(
                inst=c["inst"], solution=m["best_solution"],
                title=(f"{label} {c['name']} (cell) best E="
                       f"{m['best_energy']:.0f} ({valid}/{m.get('total_runs',0)} OK)"),
                out_path=str(png), show=False)
        except Exception as e:
            print(f"    [!] Zeichnen {c['name']} fehlgeschlagen: "
                  f"{type(e).__name__}: {e}", flush=True)

    def confirm(ctx_list, label, seed_base, results, params, tag, draw=True):
        for c in ctx_list:
            m = eval_instance(c, params, NUM_FINAL, seed_base, RUN_DIR,
                              collect_solution=True)
            runs = m.get("runs", [])
            valid = sum(1 for r in runs if r["valid"])
            mean_wall_s = (statistics.mean(r["wall_seconds"] for r in runs)
                           if runs else 0.0)
            # TTS_99 nutzt die verifizierte success_rate (Anteil Runs mit
            # gueltiger Loesung, BA-Definition eq:tts), NICHT die read-level
            # Grundzustandsrate p_gs (fruehere Fehlquelle).
            m["tts_99_wall_s"] = tts_99(mean_wall_s, m["success_rate"])
            m["valid_runs"], m["total_runs"] = valid, len(runs)
            results[c["name"]] = m
            gap = (m["best_energy"] - c["theo_min"]
                   if m["best_energy"] != float("inf") else float("nan"))
            print(f"    [{tag}] {label} {c['name']}: {valid}/{len(runs)} valid, "
                  f"p_gs={m['p_gs']:.3f}, bestE={m['best_energy']:.0f} "
                  f"(gap {gap:+.0f}), TTS_99(wall)="
                  f"{('%.3fs' % m['tts_99_wall_s']) if m['tts_99_wall_s'] else 'inf'}",
                  flush=True)
            if draw:
                safe_draw(c, m, label)
            write_outputs()   # inkrementell nach JEDER Instanz sichern

    _DONE = [False]
    print(f"\n[Phase 2] TUNED-Bestaetigung TRAIN ({NUM_FINAL} Runs/Instanz)")
    confirm(train_ctx, "TRAIN", _RUN_SEEDS["final_base"], train_final,
            final_params, "tuned")
    print(f"\n[Phase 2] GENERALISIERUNG TUNED: TEST ({NUM_FINAL} Runs/Instanz, "
          f"Config NIE auf TEST getunt)")
    confirm(test_ctx, "TEST", _RUN_SEEDS["final_base"], test_final,
            final_params, "tuned")
    if measure_baseline:
        print(f"\n[Phase 2] BASELINE (untuned: {BASELINE_SAMPLING}) zum Vergleich")
        confirm(train_ctx, "TRAIN", _RUN_SEEDS["final_base"], train_baseline,
                baseline_params, "baseline", draw=False)
        confirm(test_ctx, "TEST", _RUN_SEEDS["final_base"], test_baseline,
                baseline_params, "baseline", draw=False)
    _DONE[0] = True

    write_outputs()   # finaler, vollstaendiger Stand
    print(f"\nSummary:  {RUN_DIR / 'summary.json'}")
    print(f"Analysis: {RUN_DIR / 'analysis.json'}")
    print(f"Bilder:   {RUN_DIR} (sa_tuning_<instanz>.png)")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n[Abbruch] Durch Nutzer unterbrochen. Teil-Ergebnisse stehen "
              "in summary.json (sofern Phase 2 begonnen hat).", flush=True)
        sys.exit(130)
    except Exception as e:
        import traceback
        print(f"\n[FATAL] Unerwarteter Fehler: {type(e).__name__}: {e}",
              flush=True)
        traceback.print_exc()
        sys.exit(1)

"""Vergleichs-Auswertung fuer hybrid_reverse_solver.

Liest die summary.json eines Laufs und stellt die Methoden (qa = getuntes
forward-QA vs. hybrid = SA + Reverse Annealing) je Instanz auf den wichtigsten
Benchmark-Metriken gegenueber: pro Metrik Wert je Methode, Gewinner
(richtungsbewusst). Zusaetzlich wird der SA->RA-Uplift aggregiert (wie oft hat
Reverse Annealing die SA-Startloesung verbessert / invalid->valid gerettet) -
das belegt, dass der Hybrid mehr ist als "nur SA". Schreibt comparison.json +
eine lesbare Tabelle.

Aufruf:
  python analyze.py [run_dir]   # ohne Argument: neuester Lauf unter
                                # results/hybrid_reverse_solver/
"""
import sys
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
RESULTS = ROOT / "results" / "hybrid_reverse_solver"

# (label, pfad-tupel, richtung). "max" = groesser besser, "min" = kleiner besser.
METRICS = [
    ("success_rate",       ("aggregate", "success_rate"),                        "max"),
    ("p_gs_read_level",    ("aggregate", "ground_state_probability_read_level"), "max"),
    ("approx_ratio_best",  ("aggregate", "approximation_ratio_best"),            "max"),
    ("residual_energy",    ("aggregate", "residual_energy_normalized"),          "min"),
    ("tts99_qpu_s",        ("aggregate", "tts_99_to_solution_qpu_seconds"),      "min"),
    ("mean_qpu_s",         ("aggregate", "mean_qpu_seconds"),                    "min"),
    ("energy_gap_to_min",  ("aggregate", "energy_gap_to_min"),                   "min"),
    ("chain_break_max",    ("aggregate", "mean_chain_break_fraction_max"),       "min"),
]
METHODS = ["qa", "hybrid"]


def _dig(block, path):
    cur = block
    for k in path:
        if not isinstance(cur, dict):
            return None
        cur = cur.get(k)
    return cur


def _winner(a, b, direction):
    """Gewinner zwischen qa-Wert a und hybrid-Wert b. None = schlechtester Fall."""
    if a is None and b is None:
        return None
    if a is None:
        return "hybrid"
    if b is None:
        return "qa"
    if a == b:
        return "tie"
    if direction == "max":
        return "qa" if a > b else "hybrid"
    return "qa" if a < b else "hybrid"


def latest_run_dir():
    cands = [p for p in RESULTS.glob("*") if (p / "summary.json").exists()]
    return sorted(cands, key=lambda p: p.name)[-1] if cands else None


def analyze(run_dir):
    summary = json.loads((run_dir / "summary.json").read_text(encoding="utf-8"))
    results = summary["results"]
    order = summary["instances_sorted_by_hardness"]

    per_instance = {}
    wins = {m: 0 for m in METHODS}
    wins_by_metric = {label: {m: 0 for m in METHODS} for label, _, _ in METRICS}
    uplift_rows = {}
    uplift_agg = {"instances": 0, "rescued_invalid_to_valid": 0,
                  "instances_ra_improved_best": 0, "total_runs_improved": 0,
                  "total_runs_rescued": 0}

    for name in order:
        per = results.get(name, {})
        row = {}
        for label, path, direction in METRICS:
            vals = {}
            for m in METHODS:
                blk = per.get(m, {})
                vals[m] = None if blk.get("embedding_failed") else _dig(blk, path)
            w = _winner(vals["qa"], vals["hybrid"], direction)
            row[label] = {"values": vals, "direction": direction, "winner": w}
            if w in wins:
                wins[w] += 1
                wins_by_metric[label][w] += 1
        per_instance[name] = row

        up = _dig(per.get("hybrid", {}), ("sa_to_ra_uplift",))
        if up:
            uplift_rows[name] = {
                "seed_n_violations": up["seed_n_violations"],
                "ra_best_n_violations": up["ra_best_n_violations"],
                "delta_violations_best": up["delta_violations_best"],
                "delta_violations_mean": up["delta_violations_mean"],
                "rescued_invalid_to_valid": up["rescued_invalid_to_valid"],
                "n_runs_improved": up["n_runs_improved"],
                "n_runs_rescued_to_valid": up["n_runs_rescued_to_valid"],
            }
            uplift_agg["instances"] += 1
            uplift_agg["rescued_invalid_to_valid"] += int(
                up["rescued_invalid_to_valid"])
            uplift_agg["instances_ra_improved_best"] += int(
                up["delta_violations_best"] > 0)
            uplift_agg["total_runs_improved"] += up["n_runs_improved"]
            uplift_agg["total_runs_rescued"] += up["n_runs_rescued_to_valid"]

    comparison = {
        "run_dir": str(run_dir),
        "methods": METHODS,
        "metrics": [{"label": m[0], "direction": m[2]} for m in METRICS],
        "per_instance": per_instance,
        "aggregate_wins": wins,
        "wins_by_metric": wins_by_metric,
        "sa_to_ra_uplift_per_instance": uplift_rows,
        "sa_to_ra_uplift_aggregate": uplift_agg,
    }
    (run_dir / "comparison.json").write_text(
        json.dumps(comparison, indent=2), encoding="utf-8")
    _print_table(order, per_instance, wins, uplift_rows, uplift_agg, run_dir)
    return comparison


def _fmt(v):
    if v is None:
        return "  n/a"
    if isinstance(v, bool):
        return "yes" if v else "no"
    if isinstance(v, float):
        if v != 0 and (abs(v) < 1e-2 or abs(v) >= 1e4):
            return f"{v:.2e}"
        return f"{v:.3f}"
    return str(v)


def _print_table(order, per_instance, wins, uplift_rows, uplift_agg, run_dir):
    print("=" * 80)
    print(f"hybrid_reverse_solver - qa (forward) vs hybrid (SA+reverse)  "
          f"({run_dir.name})")
    print("=" * 80)
    for name in order:
        if name not in per_instance:
            continue
        print(f"\n{name}")
        print(f"  {'Metrik':<20} {'qa':>12} {'hybrid':>12}  {'Gewinner':>9}")
        for label, entry in per_instance[name].items():
            vals = entry["values"]
            print(f"  {label:<20} {_fmt(vals['qa']):>12} "
                  f"{_fmt(vals['hybrid']):>12}  {entry['winner'] or '-':>9}")
        if name in uplift_rows:
            u = uplift_rows[name]
            print(f"  SA->RA-Uplift: seed {u['seed_n_violations']}V -> "
                  f"RA-best {u['ra_best_n_violations']}V "
                  f"(d={u['delta_violations_best']:+}, "
                  f"rescued={_fmt(u['rescued_invalid_to_valid'])}, "
                  f"improved {u['n_runs_improved']})")
    print("\n" + "-" * 80)
    print(f"Metrik-Siege ueber alle Instanzen: {wins}")
    print(f"SA->RA-Uplift gesamt: {uplift_agg}")
    print(f"comparison.json: {run_dir / 'comparison.json'}")


def main():
    run_dir = Path(sys.argv[1]) if len(sys.argv) > 1 else latest_run_dir()
    if run_dir is None or not (run_dir / "summary.json").exists():
        print("[X] keine summary.json. Aufruf: python analyze.py [run_dir]")
        sys.exit(1)
    analyze(run_dir)


if __name__ == "__main__":
    main()

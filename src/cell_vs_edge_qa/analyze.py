"""Vergleichs-Auswertung fuer cell_vs_edge_qa.

Liest die summary.json eines Laufs und stellt die Encodings (cell vs edge) je
Instanz auf den wichtigsten Benchmark-Metriken gegenueber: pro Metrik Wert je
Encoding, Delta und Gewinner (richtungsbewusst). Aggregiert die Gewinner ueber
alle Instanzen und schreibt comparison.json + eine lesbare Tabelle.

Aufruf:
  python analyze.py [run_dir]      # ohne Argument: neuester Lauf unter
                                   # results/cell_vs_edge_qa/
"""
import sys
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
RESULTS = ROOT / "results" / "cell_vs_edge_qa"

# (label, pfad-tupel, richtung). richtung "max" = groesser ist besser,
# "min" = kleiner ist besser. None-Werte gelten als schlechtester Fall.
METRICS = [
    ("success_rate",          ("aggregate", "success_rate"),                     "max"),
    ("p_gs_read_level",       ("aggregate", "ground_state_probability_read_level"), "max"),
    ("approx_ratio_best",     ("aggregate", "approximation_ratio_best"),         "max"),
    ("residual_energy",       ("aggregate", "residual_energy_normalized"),       "min"),
    ("tts99_qpu_s",           ("aggregate", "tts_99_to_solution_qpu_seconds"),   "min"),
    ("max_chain_length",      ("embedding", "max_chain_length"),                 "min"),
    ("mean_chain_length",     ("embedding", "mean_chain_length"),                "min"),
    ("chain_break_max",       ("aggregate", "mean_chain_break_fraction_max"),    "min"),
    ("physical_qubits",       ("embedding", "physical_qubits"),                  "min"),
    ("vars_after_fixing",     ("qubo", "num_variables_after_fixing"),            "min"),
]


def _dig(block, path):
    cur = block
    for k in path:
        if not isinstance(cur, dict):
            return None
        cur = cur.get(k)
    return cur


def _winner(a, b, direction):
    """Gewinner zwischen cell-Wert a und edge-Wert b. None = schlechtester Fall."""
    if a is None and b is None:
        return None
    if a is None:
        return "edge"
    if b is None:
        return "cell"
    if a == b:
        return "tie"
    if direction == "max":
        return "cell" if a > b else "edge"
    return "cell" if a < b else "edge"


def latest_run_dir():
    cands = [p for p in RESULTS.glob("*") if (p / "summary.json").exists()]
    if not cands:
        return None
    return sorted(cands, key=lambda p: p.name)[-1]


def analyze(run_dir):
    summary = json.loads((run_dir / "summary.json").read_text(encoding="utf-8"))
    encodings = summary["metadata"]["encodings"]
    results = summary["results"]
    order = summary["instances_sorted_by_hardness"]

    per_instance = {}
    wins = {e: 0 for e in encodings}
    wins_by_metric = {label: {e: 0 for e in encodings} for label, _, _ in METRICS}

    for name in order:
        per_enc = results.get(name, {})
        row = {}
        for label, path, direction in METRICS:
            vals = {}
            for e in encodings:
                blk = per_enc.get(e, {})
                vals[e] = None if blk.get("embedding_failed") else _dig(blk, path)
            entry = {"values": vals, "direction": direction}
            if len(encodings) == 2:
                w = _winner(vals[encodings[0]], vals[encodings[1]], direction)
                entry["winner"] = w
                if w in wins:
                    wins[w] += 1
                    wins_by_metric[label][w] += 1
            row[label] = entry
        per_instance[name] = row

    comparison = {
        "run_dir": str(run_dir),
        "encodings": encodings,
        "metrics": [{"label": m[0], "direction": m[2]} for m in METRICS],
        "per_instance": per_instance,
        "aggregate_wins": wins,
        "wins_by_metric": wins_by_metric,
    }
    (run_dir / "comparison.json").write_text(
        json.dumps(comparison, indent=2), encoding="utf-8")
    _print_table(order, per_instance, encodings, wins, run_dir)
    return comparison


def _fmt(v):
    if v is None:
        return "  n/a"
    if isinstance(v, float):
        if v != 0 and (abs(v) < 1e-2 or abs(v) >= 1e4):
            return f"{v:.2e}"
        return f"{v:.3f}"
    return str(v)


def _print_table(order, per_instance, encodings, wins, run_dir):
    print("=" * 78)
    print(f"cell_vs_edge_qa - Vergleich  ({run_dir.name})")
    print("=" * 78)
    for name in order:
        print(f"\n{name}")
        print(f"  {'Metrik':<20} " +
              " ".join(f"{e:>12}" for e in encodings) + f"  {'Gewinner':>9}")
        for label, entry in per_instance[name].items():
            vals = entry["values"]
            cells = " ".join(f"{_fmt(vals[e]):>12}" for e in encodings)
            win = entry.get("winner") or "-"
            print(f"  {label:<20} {cells}  {win:>9}")
    print("\n" + "-" * 78)
    print(f"Gesamt-Gewinner (Metrik-Siege ueber alle Instanzen): {wins}")
    print(f"comparison.json: {run_dir / 'comparison.json'}")


def main():
    run_dir = Path(sys.argv[1]) if len(sys.argv) > 1 else latest_run_dir()
    if run_dir is None or not (run_dir / "summary.json").exists():
        print("[X] keine summary.json gefunden. Aufruf: python analyze.py [run_dir]")
        sys.exit(1)
    analyze(run_dir)


if __name__ == "__main__":
    main()

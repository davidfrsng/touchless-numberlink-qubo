"""Vergleichs-Auswertung fuer sa_vs_qa.

Liest die summary.json eines Laufs und stellt die Solver (sa = getuntes
Simulated Annealing auf der CPU vs. qa = getuntes pure forward Quantum Annealing
auf der QPU) je Instanz auf den wichtigsten Benchmark-Metriken gegenueber: pro
Metrik Wert je Solver, Delta und Gewinner (richtungsbewusst). Aggregiert die
Gewinner ueber alle Instanzen und schreibt comparison.json + eine lesbare Tabelle.

WICHTIG (Fairness): SA und QA loesen dasselbe QUBO (identische Penalties/Filter/
CEGAR/Endpunkt-Fixierung) -> Energien direkt vergleichbar. Die QPU-Zeit ist
QA-spezifisch, daher nutzt der Speed-Vergleich TTS_99 (WALL), die fuer beide
Solver definiert ist. Chain-Break/Embedding sind QA-only und gehoeren nicht in
den Solver-Kopf-an-Kopf-Vergleich.

Aufruf:
  python analyze.py [run_dir]   # ohne Argument: neuester Lauf unter
                                # results/sa_vs_qa/
"""
import sys
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
RESULTS = ROOT / "results" / "sa_vs_qa"

# (label, pfad-tupel, richtung). "max" = groesser besser, "min" = kleiner besser.
# Nur Metriken, die fuer BEIDE Solver sinnvoll definiert sind (kein QA-only
# Chain-Break/Qubits; kein QPU-only TTS - der Speed-Vergleich laeuft ueber WALL).
METRICS = [
    ("success_rate",       ("aggregate", "success_rate"),                        "max"),
    ("p_gs_read_level",    ("aggregate", "ground_state_probability_read_level"), "max"),
    ("approx_ratio_best",  ("aggregate", "approximation_ratio_best"),            "max"),
    ("residual_energy",    ("aggregate", "residual_energy_normalized"),          "min"),
    ("energy_gap_to_min",  ("aggregate", "energy_gap_to_min"),                   "min"),
    ("tts99_wall_s",       ("aggregate", "tts_99_to_solution_wall_seconds"),     "min"),
    ("mean_wall_s",        ("aggregate", "mean_wall_seconds"),                    "min"),
]
SOLVERS = ["sa", "qa"]


def _dig(block, path):
    cur = block
    for k in path:
        if not isinstance(cur, dict):
            return None
        cur = cur.get(k)
    return cur


def _winner(a, b, direction):
    """Gewinner zwischen sa-Wert a und qa-Wert b. None = schlechtester Fall."""
    if a is None and b is None:
        return None
    if a is None:
        return "qa"
    if b is None:
        return "sa"
    if a == b:
        return "tie"
    if direction == "max":
        return "sa" if a > b else "qa"
    return "sa" if a < b else "qa"


def latest_run_dir():
    cands = [p for p in RESULTS.glob("*") if (p / "summary.json").exists()]
    return sorted(cands, key=lambda p: p.name)[-1] if cands else None


def analyze(run_dir):
    summary = json.loads((run_dir / "summary.json").read_text(encoding="utf-8"))
    results = summary["results"]
    order = summary["instances_sorted_by_hardness"]

    per_instance = {}
    wins = {s: 0 for s in SOLVERS}
    wins_by_metric = {label: {s: 0 for s in SOLVERS} for label, _, _ in METRICS}
    qa_unsolved = []   # Instanzen, die QA gar nicht embedden konnte

    for name in order:
        per = results.get(name, {})
        if _dig(per.get("qa", {}), ("embedding_failed",)):
            qa_unsolved.append(name)
        row = {}
        for label, path, direction in METRICS:
            vals = {}
            for s in SOLVERS:
                blk = per.get(s, {})
                vals[s] = None if blk.get("embedding_failed") else _dig(blk, path)
            w = _winner(vals["sa"], vals["qa"], direction)
            row[label] = {"values": vals, "direction": direction, "winner": w}
            if w in wins:
                wins[w] += 1
                wins_by_metric[label][w] += 1
        per_instance[name] = row

    comparison = {
        "run_dir": str(run_dir),
        "encoding": summary["metadata"].get("encoding"),
        "solvers": SOLVERS,
        "metrics": [{"label": m[0], "direction": m[2]} for m in METRICS],
        "per_instance": per_instance,
        "aggregate_wins": wins,
        "wins_by_metric": wins_by_metric,
        "qa_embedding_unsolved": qa_unsolved,
    }
    (run_dir / "comparison.json").write_text(
        json.dumps(comparison, indent=2), encoding="utf-8")
    _print_table(order, per_instance, wins, qa_unsolved, run_dir, summary)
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


def _print_table(order, per_instance, wins, qa_unsolved, run_dir, summary):
    enc = summary["metadata"].get("encoding")
    print("=" * 80)
    print(f"sa_vs_qa - sa (CPU) vs qa (forward QPU)  [{enc}, {run_dir.name}]")
    print("=" * 80)
    for name in order:
        if name not in per_instance:
            continue
        print(f"\n{name}")
        print(f"  {'Metrik':<20} {'sa':>12} {'qa':>12}  {'Gewinner':>9}")
        for label, entry in per_instance[name].items():
            vals = entry["values"]
            print(f"  {label:<20} {_fmt(vals['sa']):>12} "
                  f"{_fmt(vals['qa']):>12}  {entry['winner'] or '-':>9}")
    print("\n" + "-" * 80)
    print(f"Metrik-Siege ueber alle Instanzen: {wins}")
    if qa_unsolved:
        print(f"QA ohne Embedding (nur SA loesbar): {qa_unsolved}")
    print(f"comparison.json: {run_dir / 'comparison.json'}")


def main():
    run_dir = Path(sys.argv[1]) if len(sys.argv) > 1 else latest_run_dir()
    if run_dir is None or not (run_dir / "summary.json").exists():
        print("[X] keine summary.json. Aufruf: python analyze.py [run_dir]")
        sys.exit(1)
    analyze(run_dir)


if __name__ == "__main__":
    main()

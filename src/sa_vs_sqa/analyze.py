"""Vergleichs-Auswertung fuer sa_vs_sqa.

Liest die summary.json eines Laufs und stellt die Solver (sa = Simulated
Annealing vs. sqa = Simulated Quantum Annealing / Pfadintegral-QMC) je Instanz
auf den wichtigsten Benchmark-Metriken gegenueber: pro Metrik Wert je Solver und
Gewinner (richtungsbewusst). Aggregiert die Gewinner ueber alle Flow-Free-
Instanzen und wertet die WEAK-STRONG-CLUSTER-Positivkontrolle separat aus
(dort MUSS sqa gewinnen, sonst ist der Mechanismus-Test nicht aussagekraeftig).

Beide Solver sind klassisch (CPU) und loesen dasselbe QUBO bei gematchtem
Compute-Budget -> alle Metriken sind direkt vergleichbar (TTS ueber Wall-Zeit,
da keine QPU im Spiel).

Aufruf:
  python analyze.py [run_dir]   # ohne Argument: neuester Lauf unter
                                # results/sa_vs_sqa/
"""
import sys
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
RESULTS = ROOT / "results" / "sa_vs_sqa"

# (label, pfad-tupel, richtung). "max" = groesser besser, "min" = kleiner besser.
METRICS = [
    ("success_rate",       ("aggregate", "success_rate"),                        "max"),
    ("p_gs_read_level",    ("aggregate", "ground_state_probability_read_level"), "max"),
    ("approx_ratio_best",  ("aggregate", "approximation_ratio_best"),            "max"),
    ("residual_energy",    ("aggregate", "residual_energy_normalized"),          "min"),
    ("energy_gap_to_min",  ("aggregate", "energy_gap_to_min"),                   "min"),
    ("tts99_wall_s",       ("aggregate", "tts_99_to_solution_wall_seconds"),     "min"),
    ("mean_wall_s",        ("aggregate", "mean_wall_seconds"),                    "min"),
]
SOLVERS = ["sa", "sqa"]


def _dig(block, path):
    cur = block
    for k in path:
        if not isinstance(cur, dict):
            return None
        cur = cur.get(k)
    return cur


def _winner(a, b, direction):
    """Gewinner zwischen sa-Wert a und sqa-Wert b. None = schlechtester Fall."""
    if a is None and b is None:
        return None
    if a is None:
        return "sqa"
    if b is None:
        return "sa"
    if a == b:
        return "tie"
    if direction == "max":
        return "sa" if a > b else "sqa"
    return "sa" if a < b else "sqa"


def latest_run_dir():
    cands = [p for p in RESULTS.glob("*") if (p / "summary.json").exists()]
    return sorted(cands, key=lambda p: p.name)[-1] if cands else None


def _row(per):
    """Metrik-Zeile (values/winner je Metrik) fuer einen Instanz-Block."""
    row = {}
    for label, path, direction in METRICS:
        vals = {}
        for s in SOLVERS:
            blk = per.get(s, {})
            vals[s] = None if blk.get("embedding_failed") else _dig(blk, path)
        row[label] = {"values": vals, "direction": direction,
                      "winner": _winner(vals["sa"], vals["sqa"], direction)}
    return row


def analyze(run_dir):
    summary = json.loads((run_dir / "summary.json").read_text(encoding="utf-8"))
    results = summary["results"]
    order = summary["instances_sorted_by_hardness"]

    per_instance = {}
    wins = {s: 0 for s in SOLVERS}
    wins_by_metric = {label: {s: 0 for s in SOLVERS} for label, _, _ in METRICS}
    for name in order:
        row = _row(results.get(name, {}))
        per_instance[name] = row
        for label, entry in row.items():
            w = entry["winner"]
            if w in wins:
                wins[w] += 1
                wins_by_metric[label][w] += 1

    # WEAK-STRONG-CLUSTER-Positivkontrolle separat (kein Flow-Free).
    control = None
    if "WSC_control" in results:
        ctl = results["WSC_control"]
        crow = _row(ctl)
        sa_p = _dig(ctl.get("sa", {}),
                    ("aggregate", "ground_state_probability_read_level"))
        sqa_p = _dig(ctl.get("sqa", {}),
                     ("aggregate", "ground_state_probability_read_level"))
        control = {
            "metrics": crow,
            "sa_p_gs": sa_p, "sqa_p_gs": sqa_p,
            "sqa_beats_sa": (sqa_p is not None and sa_p is not None
                             and sqa_p > sa_p),
            "ground_state_energy": _dig(ctl, ("instance", "ground_state_energy")),
        }

    comparison = {
        "run_dir": str(run_dir),
        "encoding": summary["metadata"].get("encoding"),
        "solvers": SOLVERS,
        "metrics": [{"label": m[0], "direction": m[2]} for m in METRICS],
        "per_instance": per_instance,
        "aggregate_wins": wins,
        "wins_by_metric": wins_by_metric,
        "wsc_control": control,
    }
    (run_dir / "comparison.json").write_text(
        json.dumps(comparison, indent=2), encoding="utf-8")
    _print_table(order, per_instance, wins, control, run_dir, summary)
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


def _print_table(order, per_instance, wins, control, run_dir, summary):
    enc = summary["metadata"].get("encoding")
    print("=" * 80)
    print(f"sa_vs_sqa - sa (thermisch) vs sqa (Tunneln)  [{enc}, {run_dir.name}]")
    print("=" * 80)
    for name in order:
        if name not in per_instance:
            continue
        print(f"\n{name}")
        print(f"  {'Metrik':<20} {'sa':>12} {'sqa':>12}  {'Gewinner':>9}")
        for label, entry in per_instance[name].items():
            vals = entry["values"]
            print(f"  {label:<20} {_fmt(vals['sa']):>12} "
                  f"{_fmt(vals['sqa']):>12}  {entry['winner'] or '-':>9}")
    print("\n" + "-" * 80)
    print(f"Metrik-Siege ueber alle Flow-Free-Instanzen: {wins}")
    if control is not None:
        verdict = ("OK (SQA > SA -> Tunneln wirkt, Kontrolle gueltig)"
                   if control["sqa_beats_sa"]
                   else "WARNUNG: SQA schlaegt SA NICHT -> Kontrolle ungueltig, "
                        "Gamma0/WSC-Parameter pruefen")
        print(f"WSC-Positivkontrolle: SA p_gs={_fmt(control['sa_p_gs'])} vs "
              f"SQA p_gs={_fmt(control['sqa_p_gs'])}  -> {verdict}")
    print(f"comparison.json: {run_dir / 'comparison.json'}")


def main():
    run_dir = Path(sys.argv[1]) if len(sys.argv) > 1 else latest_run_dir()
    if run_dir is None or not (run_dir / "summary.json").exists():
        print("[X] keine summary.json. Aufruf: python analyze.py [run_dir]")
        sys.exit(1)
    analyze(run_dir)


if __name__ == "__main__":
    main()

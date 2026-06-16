"""Auswertung fuer phase_transitioning_sa (RQ3 Phase Transition).

Liest summary.json und fasst je (Encoding, Gittergroesse) die Kurve
Terminal-Paare (Farben) -> TTS_99 zusammen. Da pro Farbzahl jetzt MEHRERE
Instanzen vorliegen koennen, wird pro Farbzahl ueber die Instanzen aggregiert
(Mittel + Streuung min/max/std + Anzahl geloester Instanzen). Bestimmt das
Optimum (kleinste mittlere TTS_99) und charakterisiert die Form des
Phasenuebergangs (monoton steigend/fallend oder inneres Optimum =
"easy-hard-easy"). Schreibt comparison.json + Tabelle.

Aufruf:
  python analyze.py [run_dir]   # ohne Argument: neuester Lauf
"""
import sys
import json
import math
import statistics
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
RESULTS = ROOT / "results" / "phase_transitioning_sa"


def latest_run_dir():
    cands = [p for p in RESULTS.glob("*") if (p / "summary.json").exists()]
    return sorted(cands, key=lambda p: p.name)[-1] if cands else None


def _finite(v):
    return v is not None and isinstance(v, (int, float)) and math.isfinite(v)


def _stat(values):
    """mean/median/min/max/std ueber endliche, nicht-None Werte (+ n)."""
    vals = [v for v in values if _finite(v)]
    if not vals:
        return {"mean": None, "median": None, "min": None, "max": None,
                "std": None, "n": 0}
    return {
        "mean": statistics.mean(vals),
        "median": statistics.median(vals),
        "min": min(vals), "max": max(vals),
        "std": statistics.pstdev(vals) if len(vals) > 1 else 0.0,
        "n": len(vals),
    }


# Metriken, die pro Farbzahl ueber die Instanzen aggregiert werden.
_AGG_KEYS = ["tts_99_wall", "success_rate", "mean_wall_seconds",
             "median_wall_seconds", "p_gs_read", "energy_gap_to_min",
             "vars_after_fixing"]


def aggregate_by_color(curve):
    """curve = Liste per-Instanz-dicts (num_colors, instance, + Metriken).
    Gibt aufsteigend nach Farbzahl aggregierte Records:
      {num_colors, terminal_fill_ratio, n_instances, n_solved, instances,
       <metrik>: {mean,median,min,max,std,n}, raw: [per-Instanz-dicts]}."""
    by_color = {}
    for d in curve:
        by_color.setdefault(d["num_colors"], []).append(d)
    agg = []
    for nc in sorted(by_color):
        items = by_color[nc]
        rec = {
            "num_colors": nc,
            "terminal_fill_ratio": items[0]["terminal_fill_ratio"],
            "n_instances": len(items),
            "n_solved": sum(1 for d in items if (d["success_rate"] or 0) > 0),
            "instances": [d["instance"] for d in items],
            "raw": items,
        }
        for k in _AGG_KEYS:
            rec[k] = _stat([d.get(k) for d in items])
        agg.append(rec)
    return agg


def _shape(tts_mean_by_color):
    """Kurvenform anhand der Lage des Minimums der MITTLEREN TTS.
    tts_mean_by_color: Liste (num_colors, tts_mean) aufsteigend. Gibt
    (form, argmin_colors)."""
    pts = [(c, t) for c, t in tts_mean_by_color if _finite(t)]
    if len(pts) < 2:
        return ("zu wenig Daten", pts[0][0] if pts else None)
    argmin = min(pts, key=lambda p: p[1])[0]
    first, last = pts[0][0], pts[-1][0]
    if argmin == first:
        return ("monoton steigend (wenige Paare optimal)", argmin)
    if argmin == last:
        return ("monoton fallend (viele Paare optimal)", argmin)
    return ("inneres Optimum (easy-hard-easy / Phasenuebergang)", argmin)


def build_curve(per):
    """Aus results[encoding] -> {size: [per-Instanz-dict]} (unaggregiert)."""
    by_size = {}
    for name, blk in per.items():
        inst, agg, qubo = blk["instance"], blk["aggregate"], blk["qubo"]
        by_size.setdefault(inst["grid_size"], []).append({
            "instance": inst["name"],
            "num_colors": inst["num_colors"],
            "terminal_fill_ratio": inst["terminal_fill_ratio"],
            "tts_99_wall": agg["tts_99_to_solution_wall_seconds"],
            "success_rate": agg["success_rate"],
            "mean_wall_seconds": agg["mean_wall_seconds"],
            "median_wall_seconds": agg.get("median_wall_seconds"),
            "p_gs_read": agg.get("ground_state_probability_read_level"),
            "vars_after_fixing": qubo["num_variables_after_fixing"],
            "energy_gap_to_min": agg.get("energy_gap_to_min"),
        })
    for size in by_size:
        by_size[size].sort(key=lambda d: d["num_colors"])
    return by_size


def analyze(run_dir):
    summary = json.loads((run_dir / "summary.json").read_text(encoding="utf-8"))
    results = summary["results"]
    out = {"run_dir": str(run_dir), "encodings": list(results.keys()),
           "per_encoding": {}}

    for enc, per in results.items():
        by_size = build_curve(per)
        size_blocks = {}
        for size, curve in by_size.items():
            agg = aggregate_by_color(curve)
            form, argmin = _shape([(r["num_colors"], r["tts_99_wall"]["mean"])
                                   for r in agg])
            # Optimum: kleinste mittlere TTS unter Farbzahlen mit >=1 geloester
            # Instanz; Rueckfall hoechste mittlere Erfolgsrate.
            solv = [r for r in agg if r["n_solved"] > 0
                    and _finite(r["tts_99_wall"]["mean"])]
            best = (min(solv, key=lambda r: r["tts_99_wall"]["mean"]) if solv
                    else max(agg, key=lambda r: (r["success_rate"]["mean"] or 0)))
            size_blocks[size] = {
                "best_num_colors": best["num_colors"],
                "best_tts_99_wall_mean": best["tts_99_wall"]["mean"],
                "best_success_rate_mean": best["success_rate"]["mean"],
                "curve_shape": form,
                "argmin_num_colors": argmin,
                "curve_by_color": agg,
            }
        out["per_encoding"][enc] = size_blocks

    (run_dir / "comparison.json").write_text(
        json.dumps(out, indent=2), encoding="utf-8")
    _print_table(out, run_dir)
    return out


def _fmt(v):
    if v is None:
        return "n/a"
    if isinstance(v, float):
        if not math.isfinite(v):
            return "inf"
        if v != 0 and (abs(v) < 1e-2 or abs(v) >= 1e4):
            return f"{v:.2e}"
        return f"{v:.3f}"
    return str(v)


def _print_table(out, run_dir):
    print("=" * 86)
    print(f"phase_transitioning_sa - RQ3 Phase Transition  ({run_dir.name})")
    print("=" * 86)
    for enc, sb in out["per_encoding"].items():
        print(f"\n### Encoding: {enc}")
        for size, blk in sorted(sb.items()):
            print(f"\n  {size}  -> beste Farbzahl = {blk['best_num_colors']} "
                  f"(mittl. TTS_99={_fmt(blk['best_tts_99_wall_mean'])}s)  "
                  f"[{blk['curve_shape']}]")
            print(f"    {'Farben':>6} {'geloest':>8} {'TTS99 mean':>11} "
                  f"{'±std':>9} {'succ mean':>9} {'wall mean':>10} "
                  f"{'vars':>6}")
            for r in blk["curve_by_color"]:
                t = r["tts_99_wall"]
                print(f"    {r['num_colors']:>6} "
                      f"{str(r['n_solved'])+'/'+str(r['n_instances']):>8} "
                      f"{_fmt(t['mean']):>11} {_fmt(t['std']):>9} "
                      f"{_fmt(r['success_rate']['mean']):>9} "
                      f"{_fmt(r['mean_wall_seconds']['mean']):>10} "
                      f"{_fmt(r['vars_after_fixing']['mean']):>6}")
    print(f"\ncomparison.json: {run_dir / 'comparison.json'}")


def main():
    run_dir = Path(sys.argv[1]) if len(sys.argv) > 1 else latest_run_dir()
    if run_dir is None or not (run_dir / "summary.json").exists():
        print("[X] keine summary.json. Aufruf: python analyze.py [run_dir]")
        sys.exit(1)
    analyze(run_dir)


if __name__ == "__main__":
    main()

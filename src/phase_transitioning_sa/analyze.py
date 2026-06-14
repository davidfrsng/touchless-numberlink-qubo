"""Auswertung fuer phase_transitioning_sa (RQ3 Phase Transition).

Liest summary.json und fasst je (Encoding, Gittergroesse) die Kurve
Terminal-Paare (Farben) -> TTS_99 zusammen, bestimmt das Optimum (min TTS_99)
und charakterisiert die Form des Phasenuebergangs (monoton steigend/fallend
oder mit innerem Optimum = "easy-hard-easy"). Schreibt comparison.json + Tabelle.

Aufruf:
  python analyze.py [run_dir]   # ohne Argument: neuester Lauf
"""
import sys
import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
RESULTS = ROOT / "results" / "phase_transitioning_sa"


def latest_run_dir():
    cands = [p for p in RESULTS.glob("*") if (p / "summary.json").exists()]
    return sorted(cands, key=lambda p: p.name)[-1] if cands else None


def _shape(tts_by_color):
    """Charakterisiere die Kurvenform anhand der Lage des Minimums.
    tts_by_color: Liste (num_colors, tts) aufsteigend nach num_colors, endliche
    TTS. Gibt (form, argmin_colors)."""
    pts = [(c, t) for c, t in tts_by_color
           if t is not None and math.isfinite(t)]
    if len(pts) < 2:
        return ("zu wenig Daten", pts[0][0] if pts else None)
    argmin = min(pts, key=lambda p: p[1])[0]
    first, last = pts[0][0], pts[-1][0]
    if argmin == first:
        return ("monoton steigend (wenige Paare optimal)", argmin)
    if argmin == last:
        return ("monoton fallend (viele Paare optimal)", argmin)
    return ("inneres Optimum (easy-hard-easy / Phasenuebergang)", argmin)


def analyze(run_dir):
    summary = json.loads((run_dir / "summary.json").read_text(encoding="utf-8"))
    results = summary["results"]
    out = {"run_dir": str(run_dir), "encodings": list(results.keys()),
           "per_encoding": {}}

    for enc, per in results.items():
        by_size = {}
        for name, blk in per.items():
            inst, agg = blk["instance"], blk["aggregate"]
            by_size.setdefault(inst["grid_size"], []).append({
                "num_colors": inst["num_colors"],
                "terminal_fill_ratio": inst["terminal_fill_ratio"],
                "tts_99_wall": agg["tts_99_to_solution_wall_seconds"],
                "success_rate": agg["success_rate"],
                "mean_wall_seconds": agg["mean_wall_seconds"],
                "median_wall_seconds": agg.get("median_wall_seconds"),
                "p_gs_read": agg["ground_state_probability_read_level"],
                "vars_after_fixing": blk["qubo"]["num_variables_after_fixing"],
                "energy_gap_to_min": agg["energy_gap_to_min"],
            })
        size_blocks = {}
        for size, curve in by_size.items():
            curve.sort(key=lambda d: d["num_colors"])
            form, argmin = _shape([(d["num_colors"], d["tts_99_wall"])
                                   for d in curve])
            finite = [d for d in curve
                      if d["tts_99_wall"] is not None
                      and math.isfinite(d["tts_99_wall"])
                      and d["success_rate"] > 0]
            best = (min(finite, key=lambda d: d["tts_99_wall"]) if finite
                    else max(curve, key=lambda d: d["success_rate"]))
            size_blocks[size] = {
                "best_num_colors": best["num_colors"],
                "best_tts_99_wall": best["tts_99_wall"],
                "best_success_rate": best["success_rate"],
                "curve_shape": form,
                "argmin_num_colors": argmin,
                "curve": curve,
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
    print("=" * 78)
    print(f"phase_transitioning_sa - RQ3 Phase Transition  ({run_dir.name})")
    print("=" * 78)
    for enc, sb in out["per_encoding"].items():
        print(f"\n### Encoding: {enc}")
        for size, blk in sorted(sb.items()):
            print(f"\n  {size}  -> beste Farbzahl = {blk['best_num_colors']} "
                  f"(TTS_99={_fmt(blk['best_tts_99_wall'])}s)  "
                  f"[{blk['curve_shape']}]")
            print(f"    {'Farben':>6} {'TTS99(s)':>10} {'success':>8} "
                  f"{'mean_wall':>10} {'vars':>6}")
            for d in blk["curve"]:
                print(f"    {d['num_colors']:>6} {_fmt(d['tts_99_wall']):>10} "
                      f"{_fmt(d['success_rate']):>8} "
                      f"{_fmt(d['mean_wall_seconds']):>10} "
                      f"{d['vars_after_fixing']:>6}")
    print(f"\ncomparison.json: {run_dir / 'comparison.json'}")


def main():
    run_dir = Path(sys.argv[1]) if len(sys.argv) > 1 else latest_run_dir()
    if run_dir is None or not (run_dir / "summary.json").exists():
        print("[X] keine summary.json. Aufruf: python analyze.py [run_dir]")
        sys.exit(1)
    analyze(run_dir)


if __name__ == "__main__":
    main()

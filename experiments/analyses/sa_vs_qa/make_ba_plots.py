"""BA-Plots fuer sa_vs_qa (quadratisch, beschriftete Achsen, kein Titel -
Caption kommt in LaTeX). Vier Plots in den Lauf-Ordner:

  1 success_vs_maxchain  - mean success rate vs QA-max_chain je Solver,
                           pro max_chain aggregiert (Mittel +/- Bootstrap-CI)
  2 tts_vs_maxchain      - TTS_99(wall) vs max_chain, log-y, log-lin. Regression
  3 arpd_vs_maxchain     - mean ARPD vs max_chain je Solver (graduelle
                           QA-Degradierung), pro max_chain aggregiert
  4 success_profile      - success rate sortiert (Profil je Solver)

max_chain ist eine INSTANZ-Haerte (Kettenlaenge des QA-Embeddings); SA wird zur
Referenz gegen dieselbe Achse aufgetragen (flach = SA immun gegen die QA-Haerte).

Aufruf:  python make_ba_plots.py [results/sa_vs_qa/<ts>]
"""
import sys
import json
import glob
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parent.parent.parent.parent
SA_C, QA_C = "#4c72b0", "#dd8452"      # SA blau, QA orange
FIG = (5.0, 5.0)
DPI = 160
XLABEL = "max. chain length of QA embedding (instance hardness)"


def bootstrap_ci(vals, n=2000, seed=0):
    """95%-Bootstrap-CI des Mittelwerts (n>=2), sonst (mean, mean)."""
    vals = np.asarray(vals, float)
    if len(vals) < 2:
        return float(vals.mean()), float(vals.mean())
    rng = np.random.default_rng(seed)
    means = vals[rng.integers(0, len(vals), (n, len(vals)))].mean(axis=1)
    return float(np.percentile(means, 2.5)), float(np.percentile(means, 97.5))


def _agg_by_mc(rows, key):
    """Pro max_chain: (mc, mean, lo, hi) ueber die Instanzen."""
    out = {}
    for r in rows:
        out.setdefault(r["mc"], []).append(r[key])
    res = []
    for mc in sorted(out):
        v = out[mc]
        lo, hi = bootstrap_ci(v)
        res.append((mc, float(np.mean(v)), lo, hi))
    return res


def plot_metric_by_mc(rows, sa_key, qa_key, ylabel, out, ylim=None,
                      pct=False):
    """Aggregierte Linie je Solver (Mittel +/- Bootstrap-CI) ueber max_chain."""
    fig, ax = plt.subplots(figsize=FIG)
    scale = 100.0 if pct else 1.0
    for key, c, lab in ((sa_key, SA_C, "SA"), (qa_key, QA_C, "QA")):
        agg = _agg_by_mc(rows, key)
        x = np.array([a[0] for a in agg], float)
        y = np.array([a[1] for a in agg]) * scale
        lo = np.array([a[2] for a in agg]) * scale
        hi = np.array([a[3] for a in agg]) * scale
        ax.plot(x, y, "-o", color=c, label=lab, ms=6, mec="black", mew=0.5,
                lw=2, zorder=3)
        ax.fill_between(x, lo, hi, color=c, alpha=0.18, zorder=1)
    ax.set_xlabel(XLABEL)
    ax.set_ylabel(ylabel)
    ax.set_xticks(sorted(set(int(r["mc"]) for r in rows)))
    if ylim:
        ax.set_ylim(*ylim)
    ax.legend(loc="best", frameon=True)
    ax.grid(True, alpha=0.3)
    fig.tight_layout()
    fig.savefig(out, dpi=DPI)
    plt.close(fig)


def latest_run():
    cands = sorted(glob.glob(str(ROOT / "results" / "sa_vs_qa" / "*" / "summary.json")))
    cands = [c for c in cands if "2026-06-13" not in c]
    return Path(cands[-1]).parent


def load(run_dir):
    d = json.loads((run_dir / "summary.json").read_text(encoding="utf-8"))
    rows = []
    for nm, r in d["results"].items():
        sa, qa = r["sa"]["aggregate"], r["qa"]["aggregate"]
        mc = r["qa"]["embedding"]["max_chain_length"]
        rows.append({
            "name": nm, "mc": mc,
            "sa_sr": sa["success_rate"], "qa_sr": qa["success_rate"],
            "sa_ci": sa["success_rate_ci95_wilson"],
            "qa_ci": qa["success_rate_ci95_wilson"],
            "sa_tts": sa["tts_99_to_solution_wall_seconds"],
            "qa_tts": qa["tts_99_to_solution_wall_seconds"],
            "sa_arpd": sa["arpd_best_percent"], "qa_arpd": qa["arpd_best_percent"],
            "nvars": r["qa"]["qubo"]["num_variables_after_fixing"],
        })
    return rows


def plot_tts_vs_vars(rows, out):
    """TTS_99(wall) vs Anzahl Variablen (solver-NEUTRALE Groessenachse). log-y +
    log-lineare Regression je Solver."""
    fig, ax = plt.subplots(figsize=FIG)
    for key, c, lab in (("sa_tts", SA_C, "SA"), ("qa_tts", QA_C, "QA")):
        pts = [(r["nvars"], r[key]) for r in rows
               if r[key] is not None and np.isfinite(r[key]) and r[key] > 0]
        if not pts:
            continue
        x = np.array([p[0] for p in pts], float)
        y = np.array([p[1] for p in pts], float)
        ax.scatter(x, y, color=c, s=30, edgecolor="black", lw=0.4,
                   alpha=0.8, label=lab)
        if len(set(x)) >= 2:
            a, b = np.polyfit(x, np.log10(y), 1)
            xs = np.linspace(x.min(), x.max(), 50)
            r = np.corrcoef(x, np.log10(y))[0, 1]
            ax.plot(xs, 10 ** (a * xs + b), color=c, lw=1.5,
                    label=f"{lab} fit (r={r:.2f})")
    ax.set_yscale("log")
    ax.set_xlabel("number of logical variables (after endpoint fixing)")
    ax.set_ylabel(r"TTS$_{99}$ (wall-clock) [s]")
    ax.legend(loc="upper left", frameon=True, fontsize=8)
    ax.grid(True, which="both", alpha=0.3)
    fig.tight_layout()
    fig.savefig(out, dpi=DPI)
    plt.close(fig)


def plot_tts_vs_maxchain(rows, out):
    fig, ax = plt.subplots(figsize=FIG)
    for key, c, lab, off in (("sa_tts", SA_C, "SA", -0.10),
                             ("qa_tts", QA_C, "QA", 0.10)):
        pts = [(r["mc"], r[key]) for r in rows
               if r[key] is not None and np.isfinite(r[key]) and r[key] > 0]
        if not pts:
            continue
        x = np.array([p[0] for p in pts], float)
        y = np.array([p[1] for p in pts], float)
        ax.scatter(x + off, y, color=c, s=30, edgecolor="black", lw=0.4,
                   alpha=0.8, label=lab)
        if len(set(x)) >= 2:
            a, b = np.polyfit(x, np.log10(y), 1)
            xs = np.linspace(x.min(), x.max(), 50)
            r = np.corrcoef(x, np.log10(y))[0, 1]
            ax.plot(xs, 10 ** (a * xs + b), color=c, lw=1.5,
                    label=f"{lab} fit (r={r:.2f})")
    ax.set_yscale("log")
    ax.set_xlabel(XLABEL)
    ax.set_ylabel(r"TTS$_{99}$ (wall-clock) [s]")
    ax.set_xticks(sorted(set(int(r["mc"]) for r in rows)))
    ax.legend(loc="upper left", frameon=True, fontsize=8)
    ax.grid(True, which="both", alpha=0.3)
    fig.tight_layout()
    fig.savefig(out, dpi=DPI)
    plt.close(fig)


def plot_success_profile(rows, out):
    fig, ax = plt.subplots(figsize=FIG)
    for key, c, lab in (("sa_sr", SA_C, "SA"), ("qa_sr", QA_C, "QA")):
        ys = sorted((r[key] for r in rows), reverse=True)
        ax.step(range(1, len(ys) + 1), ys, where="post", color=c, lw=2,
                label=lab)
        ax.fill_between(range(1, len(ys) + 1), ys, step="post", color=c,
                        alpha=0.12)
    ax.set_ylim(-0.05, 1.05)
    ax.set_xlabel("instances (sorted by success rate, per solver)")
    ax.set_ylabel("success rate")
    ax.legend(loc="lower left", frameon=True)
    ax.grid(True, alpha=0.3)
    fig.tight_layout()
    fig.savefig(out, dpi=DPI)
    plt.close(fig)


def main():
    run_dir = Path(sys.argv[1]) if len(sys.argv) > 1 else latest_run()
    rows = load(run_dir)
    plot_metric_by_mc(rows, "sa_sr", "qa_sr", "mean success rate",
                      run_dir / "ba_success_vs_maxchain.png", ylim=(-0.05, 1.05))
    plot_tts_vs_maxchain(rows, run_dir / "ba_tts_vs_maxchain.png")
    plot_tts_vs_vars(rows, run_dir / "ba_tts_vs_vars.png")
    plot_metric_by_mc(rows, "sa_arpd", "qa_arpd", "mean ARPD [%]",
                      run_dir / "ba_arpd_vs_maxchain.png")
    plot_success_profile(rows, run_dir / "ba_success_profile.png")
    # alten paired-Plot entfernen (ersetzt durch ARPD)
    old = run_dir / "ba_paired_success.png"
    if old.exists():
        old.unlink()
    print(f"4 BA-Plots in {run_dir} (ba_*.png), quadratisch, beschriftete Achsen.")


if __name__ == "__main__":
    main()

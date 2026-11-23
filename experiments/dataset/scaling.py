"""Solution quality vs. instance size for SA and QA (one plot per solver, both encodings).

Scatter of the single instances with a fitted curve per encoding:
- success rate (solved runs / 10 runs, all 103 instances, not embeddable = 0 of 10):
  binomial logistic regression success ~ x (final_experiment.analyze.logit_fit, the
  pre-registered fit); x50 = size at which the fitted success rate is 50 %.
- ARPD of the best read [%] (QA only on the embeddable instances): LOWESS smoother
  (Cleveland 1979; local linear, tricube weights on the nearest 2/3 of the points, no
  robustness iterations), since ARPD has no upper bound and levels off (no linear trend).
  ARPD is relative to E_min of the respective encoding, so cell and edge values are not
  directly comparable, only their trends.
- correct cells of the best read (QA only, korrekte_zellen_vs_N_qa.png): fraction of the free
  cells that carry the colour of the solution in the lowest-energy read, mean over the runs;
  independent of the energy scale, so cell and edge are comparable. LOWESS as for the ARPD.
- TTS99 [s] per read (SA: CPU time, QA: QPU access time; different time bases, so only the
  trend within a solver is meaningful): exponential scaling fit, i.e. least squares of
  log10 TTS on x, over the solved instances only (unsolved = infinite, not plotted).
- shaded band: 95% percentile bootstrap over the instances (BOOT resamples, seed 0); the
  runs of one instance stay together, so the band includes the variation between instances.
Success-rate points are bubbles: one marker per distinct (x, success rate), area ~ number of
instances there, cell and edge dodged slightly; erfolgsrate_vs_{N,L}_sa_qa.png shows SA
(dashed, hollow) and QA (solid, filled) in one plot.
x: grid size N (ARPD/TTS points jittered by +-0.4 for visibility, fit on the true N) or hardness
L = (N - 2k)/k. QA at 400 us (as in all comparisons); blue = edge, orange = cell (as RQ1).

Output: results/final_dataset_analysis/scaling/{erfolgsrate,arpd,tts99}_vs_{N,L}_{sa,qa}.png and
tabellen/scaling_fits.{md,csv}. With --paper=<dir>: the same plots without axis labels (set
in LaTeX) into <dir>.

Usage (repo root): python experiments/dataset/scaling.py [--paper=<dir>]"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import optimize, stats
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
from final_experiment.analyze import logit_fit  # noqa: E402

QA_T = 400
BOOT = 1000          # bootstrap resamples of the instances for the 95% bands
ENC = (("cell", "#ff7f0e", "s", "Cell encoding"), ("edge", "#1f77b4", "o", "Edge encoding"))
METRICS = (("success", "success_rate", "erfolgsrate", "Success rate"),
           ("arpd", "arpd_best_pct", "arpd", "ARPD of the best read [%]"),
           ("tts", "tts99_s", "tts99", r"TTS$_{99}$ [s]"))
SOLVED = {"sa_cell": 58, "sa_edge": 94, "qa_cell": 19, "qa_edge": 26}    # finite TTS99 (RQ1 figure)
XS = (("N", "Grid size $N$"), ("L", "Hardness $L$"))
RC = {"font.size": 17, "axes.labelsize": 18, "xtick.labelsize": 16, "ytick.labelsize": 16}


def load():
    d = ROOT / "results" / "dataset"
    ia = pd.read_parquet(d / "instance_arm.parquet",
                         columns=["instance", "arm", "annealing_time_us", "embeddable", "n_runs",
                                  "n_solved", "success_rate", "arpd_best_pct", "tts99_s"])
    inst = pd.read_parquet(d / "instances.parquet", columns=["instance", "N", "L", "free_cells"])
    it = pd.read_parquet(d / "iterations.parquet",
                         columns=["instance", "arm", "annealing_time_us", "branch", "best_correct_cells"])
    it = it[it.branch == "base"]                     # main run: lowest-energy read of each run
    rows = {}
    for solver in ("sa", "qa"):
        for enc, *_ in ENC:
            arm = f"{solver}_{enc}"
            r = ia[(ia.arm == arm) & ((ia.annealing_time_us == QA_T) if solver == "qa"
                                      else ia.annealing_time_us.isna())].merge(inst, on="instance")
            assert len(r) == 103 and r.instance.is_unique and (r.n_runs == 10).all(), arm
            r["tts99_s"] = r.tts99_s.where(np.isfinite(r.tts99_s))      # unsolved (inf) -> not plotted
            assert r.tts99_s.notna().sum() == SOLVED[arm], arm
            b = it[(it.arm == arm) & ((it.annealing_time_us == QA_T) if solver == "qa"
                                      else it.annealing_time_us.isna())]
            r["correct_frac"] = r.instance.map(b.groupby("instance").best_correct_cells.mean()) / r.free_cells
            rows[arm] = r
    return rows


def _local_linear(x0, x, y, rw, frac):
    """Locally weighted linear fit at the points x0 (tricube weights on the nearest
    ceil(frac*n) points, times the robustness weights rw)."""
    d = np.abs(x0[:, None] - x[None, :])
    q = min(len(x), int(np.ceil(frac * len(x))))
    h = np.partition(d, q - 1, axis=1)[:, q - 1:q]
    w = np.clip(1 - (d / np.where(h > 0, h, 1)) ** 3, 0, None) ** 3 * rw[None, :]
    sw = w.sum(1)
    mx, my = (w * x).sum(1) / sw, (w * y).sum(1) / sw
    vx = (w * (x - mx[:, None]) ** 2).sum(1)
    b = np.where(vx > 1e-12, (w * (x - mx[:, None]) * (y - my[:, None])).sum(1) / np.where(vx > 1e-12, vx, 1), 0)
    return my + b * (x0 - mx)


def lowess(x, y, grid, frac=2 / 3, it=0):
    """LOWESS (Cleveland 1979), optionally with bisquare robustness iterations; returns the
    curve on grid and the fitted values at x. Used with it=0: the robust variant pulls the
    edge curves onto the many zeros and gives empty neighbourhoods in bootstrap samples."""
    rw = np.ones(len(x))
    for _ in range(it):
        res = y - _local_linear(x, x, y, rw, frac)
        s = np.median(np.abs(res))
        rw = np.clip(1 - (res / (6 * s)) ** 2, 0, None) ** 2 if s > 0 else np.ones(len(x))
    return _local_linear(grid, x, y, rw, frac), _local_linear(x, x, y, rw, frac)


def _curve(m, xv, yv, k, n, grid):
    """One fit: (slope, intercept, x50, curve on grid, fit quality, converged)."""
    if m == "success":
        f = logit_fit(xv, k, n)
        curve = 1.0 / (1.0 + np.exp(-(f["intercept"] + f["slope"] * grid)))
        return f["slope"], f["intercept"], f["x50"], curve, f["mcfadden_r2"], f["converged"]
    if m == "tts":                                   # exponential scaling: log10 TTS linear in x
        lr = stats.linregress(xv, np.log10(yv))
        return lr.slope, lr.intercept, None, 10 ** (lr.intercept + lr.slope * grid), lr.rvalue ** 2, True
    r2 = lambda fitted: 1 - np.sum((yv - fitted) ** 2) / np.sum((yv - yv.mean()) ** 2)  # noqa: E731
    if m == "frac_logit":                            # fractional logit: quasi-binomial ML, y in [0, 1]
        def nll(p):
            q = 1.0 / (1.0 + np.exp(-np.clip(p[0] + p[1] * xv, -30, 30)))
            q = np.clip(q, 1e-12, 1 - 1e-12)
            return -np.sum(yv * np.log(q) + (1 - yv) * np.log(1 - q))
        res = optimize.minimize(nll, x0=[0.0, 0.0], method="BFGS")
        a, b = res.x
        h = lambda t: 1.0 / (1.0 + np.exp(-(a + b * t)))  # noqa: E731
        return b, a, None, h(grid), r2(h(xv)), bool(res.success)
    if m == "linear":
        lr = stats.linregress(xv, yv)
        return lr.slope, lr.intercept, None, lr.intercept + lr.slope * grid, lr.rvalue ** 2, True
    if m == "exp":                                   # a * exp(b x), nonlinear least squares
        pos = yv > 0                                 # start from the log-linear fit
        lr = stats.linregress(xv[pos], np.log(yv[pos]))
        (a, b), _ = optimize.curve_fit(lambda t, a, b: a * np.exp(b * t), xv, yv,
                                       p0=(np.exp(lr.intercept), lr.slope), maxfev=20000)
        return b, a, None, a * np.exp(b * grid), r2(a * np.exp(b * xv)), True
    curve, fitted = lowess(xv, yv, grid)
    return None, None, None, curve, r2(fitted), True


def fit(r, x, m, col):
    """Fitted curve, its 95% band and the fit parameters of one encoding. The band is a
    percentile bootstrap over the instances (runs of one instance stay together)."""
    r = r.dropna(subset=[col])
    xv, yv = r[x].to_numpy(float), r[col].to_numpy(float)
    k, n = r.n_solved.to_numpy(float), r.n_runs.to_numpy(float)
    grid = np.linspace(xv.min(), xv.max(), 300)
    slope, icpt, x50, curve, quality, conv = _curve(m, xv, yv, k, n, grid)
    rng = np.random.default_rng(0)                                   # fixed, reproducible
    bs = [_curve(m, xv[i], yv[i], k[i], n[i], grid)
          for i in (rng.integers(0, len(xv), len(xv)) for _ in range(BOOT))]
    band = np.percentile(np.vstack([b[3] for b in bs]), [2.5, 97.5], axis=0)
    ci = lambda v: np.percentile([u for u in v if u is not None and np.isfinite(u)], [2.5, 97.5])
    s_lo, s_hi = ci([b[0] for b in bs]) if m not in ("arpd", "correct") else (None, None)
    x_lo, x_hi = ci([b[2] for b in bs]) if m == "success" else (None, None)
    rho, p = stats.spearmanr(xv, yv)
    par = {"model": {"success": "logistic", "tts": "log-linear", "frac_logit": "fractional logit",
                     "linear": "linear", "exp": "exponential"}.get(m, "lowess"), "n": len(xv),
           "slope": slope, "slope_ci_lo": s_lo, "slope_ci_hi": s_hi, "intercept": icpt,
           "x50": x50, "x50_ci_lo": x_lo, "x50_ci_hi": x_hi, "fit_quality": quality,
           "converged": conv, "spearman_rho": rho, "spearman_p": p}
    return grid, curve, band, par


_FITS = {}


def fit_cached(rows, arm, x, m, col):
    """fit() once per arm, x and metric (the bootstrap is the expensive part)."""
    if (arm, x, m) not in _FITS:
        _FITS[arm, x, m] = fit(rows[arm], x, m, col)
    return _FITS[arm, x, m]


def bubbles(ax, r, x, enc, color, mk, filled):
    """Success rates: one marker per distinct (x, success) with area ~ number of instances;
    cell and edge slightly dodged so that they do not cover each other."""
    c = r.groupby([x, "success_rate"]).size().reset_index(name="count")
    dx = (0.5 if x == "N" else 0.04) * (-1 if enc == "cell" else 1)
    ax.scatter(c[x] + dx, c.success_rate, s=12 * c["count"], marker=mk, zorder=2,
               color=color if filled else "none", edgecolors=color, alpha=0.45 if filled else 0.7,
               lw=0 if filled else 1.0)


def plot_combined(out, rows, labels=True):
    """Success rate vs. x with SA (dashed, hollow) and QA (solid, filled) in one plot."""
    for x, xlabel in XS:
        with plt.rc_context(RC):
            fig, ax = plt.subplots(figsize=(6.4, 6.4))
            for solver, ls, filled in (("sa", "--", False), ("qa", "-", True)):
                for enc, color, mk, name in ENC:
                    arm = f"{solver}_{enc}"
                    bubbles(ax, rows[arm], x, enc, color, mk, filled)
                    grid, yv, band, _ = fit_cached(rows, arm, x, "success", "success_rate")
                    ax.fill_between(grid, band[0], band[1], color=color, alpha=0.15, lw=0, zorder=1)
                    ax.plot(grid, yv, ls, color=color, lw=2.0, zorder=3,
                            label=f"{solver.upper()}, {name.split()[0].lower()}")
            ax.set_ylim(-0.03, 1.03)
            if labels:
                ax.set_xlabel(xlabel)
                ax.set_ylabel("Success rate")
            ax.grid(alpha=0.3)
            ax.legend(loc="upper right", frameon=True, framealpha=0.9, fontsize=11)
            fig.tight_layout(pad=0.3)
            fig.tight_layout(pad=0.3)
            fig.savefig(out / f"erfolgsrate_vs_{x}_sa_qa.png", dpi=300)
            plt.close(fig)


ZOOMS = (("qa", "N", (24, 70), (0, 0.8)),)     # (solver, x, xlim, ylim): curves only, no points


def stats_label(name, par):
    """Legend label with Spearman rho and its p-value (paper figures)."""
    p = par["spearman_p"]
    return (f"{name} ($\\rho$ = {par['spearman_rho']:.2f}".replace("-", "−") + ", "
            + ("$p$ < 0.001)" if p < 0.001 else f"$p$ = {p:.3f})"))


def plot_zoom(out, rows, labels=True, bands=(True, False), fname=None, points=False, stats=False):
    """Success-rate fits (with and without their bands) on a zoomed axis range; fname overrides
    the file name (paper figure, one zoom and one band setting). points=True adds the success
    rate of every instance (jittered in N; the y range then extends to 1). stats=True puts
    Spearman rho and its p-value into the legend."""
    for (solver, x, xlim, ylim), with_band in ((z, b) for z in ZOOMS for b in bands):
        with plt.rc_context(RC):
            fig, ax = plt.subplots(figsize=(6.4, 6.4))
            for enc, color, mk, name in ENC:
                grid, yv, band, par = fit_cached(rows, f"{solver}_{enc}", x, "success", "success_rate")
                lab = stats_label(name, par) if stats else name
                if stats:
                    print(f"{fname}: {enc} n = {par['n']}, rho = {par['spearman_rho']:.4f}, "
                          f"p = {par['spearman_p']:.3g}, McFadden R2 = {par['fit_quality']:.3f}")
                if with_band:
                    ax.fill_between(grid, band[0], band[1], color=color, alpha=0.2, lw=0, zorder=1)
                if points:
                    r = rows[f"{solver}_{enc}"]
                    jit = np.random.default_rng(0).uniform(-0.4, 0.4, len(r))            # fixed, reproducible
                    ax.scatter(r[x] + jit, r.success_rate, s=16, marker=mk, color=color, alpha=0.45, lw=0,
                               zorder=2)
                ax.plot(grid, yv, "-", color=color, lw=2.0, zorder=3, label=None if points else lab)
                if points:
                    ax.plot([], [], "-" + mk, color=color, lw=2.0, ms=5, label=lab)     # legend handle
            ax.set_xlim(*xlim)
            ax.set_ylim(*((-0.03, 1.03) if points else ylim))
            if labels:
                ax.set_xlabel(dict(XS)[x])
                ax.set_ylabel("Success rate")
            ax.grid(alpha=0.3)
            ax.legend(loc="upper right", frameon=True, framealpha=0.9, fontsize=11)
            fig.tight_layout(pad=0.3)
            fig.tight_layout(pad=0.3)
            fig.savefig(out / (fname or f"erfolgsrate_vs_{x}_{solver}_zoom{'' if with_band else '_ohne_band'}.png"),
                        dpi=300)
            plt.close(fig)


CORRECT_FITS = (("correct", ""), ("frac_logit", "_logit"), ("linear", "_linear"), ("exp", "_exp"))


def plot_correct(out, rows, labels=True, model="correct", suffix=""):
    """QA: fraction of correctly coloured free cells in the lowest-energy read vs. N (embeddable
    instances, mean over the runs). Independent of the energy scale, so cell and edge are
    comparable, unlike the ARPD. Fit: LOWESS as for the ARPD (model "correct"), or a fractional
    logit, a straight line or an exponential decay; bootstrap band in every case."""
    with plt.rc_context(RC):
        fig, ax = plt.subplots(figsize=(6.4, 6.4))
        for enc, color, mk, name in ENC:
            r = rows[f"qa_{enc}"].dropna(subset=["correct_frac"])
            jit = np.random.default_rng(0).uniform(-0.4, 0.4, len(r))                # fixed, reproducible
            ax.scatter(r.N + jit, r.correct_frac, s=16, marker=mk, color=color, alpha=0.45, lw=0, zorder=2)
            grid, yv, band, _ = fit_cached(rows, f"qa_{enc}", "N", model, "correct_frac")
            ax.fill_between(grid, band[0], band[1], color=color, alpha=0.2, lw=0, zorder=1)
            ax.plot(grid, yv, "-", color=color, lw=2.0, zorder=3)
            ax.plot([], [], "-" + mk, color=color, lw=2.0, ms=5, label=name)          # legend handle
        ax.set_ylim(0, 1.03)
        if labels:
            ax.set_xlabel(dict(XS)["N"])
            ax.set_ylabel("Correct cells of the best read")
        ax.grid(alpha=0.3)
        ax.legend(loc="lower left", frameon=True, framealpha=0.9, fontsize=11)
        fig.tight_layout(pad=0.3)
        fig.tight_layout(pad=0.3)
        fig.savefig(out / f"korrekte_zellen_vs_N_qa{suffix}.png", dpi=300)
        plt.close(fig)


def plot(rows, out, labels=True):
    out.mkdir(parents=True, exist_ok=True)
    table = []
    for m, col, mname, ylabel in METRICS:
        for x, xlabel in XS:
            for solver in ("sa", "qa"):
                with plt.rc_context(RC):
                    fig, ax = plt.subplots(figsize=(6.4, 6.4))
                    top, ys = 0.0, []
                    for enc, color, mk, name in ENC:
                        r = rows[f"{solver}_{enc}"].dropna(subset=[col])
                        if m == "success":
                            bubbles(ax, r, x, enc, color, mk, filled=True)
                        else:
                            jit = (np.random.default_rng(0).uniform(-0.4, 0.4, len(r))   # fixed, reproducible
                                   if x == "N" else 0.0)
                            ax.scatter(r[x] + jit, r[col], s=16, marker=mk, color=color, alpha=0.45, lw=0,
                                       zorder=2)
                        grid, yv, band, par = fit_cached(rows, f"{solver}_{enc}", x, m, col)
                        ax.fill_between(grid, band[0], band[1], color=color, alpha=0.2, lw=0, zorder=1)
                        ax.plot(grid, yv, "-", color=color, lw=2.0, zorder=3)
                        label = f"{name} ({len(r)} solved)" if m == "tts" else name
                        ax.plot([], [], "-" + mk, color=color, lw=2.0, ms=5, label=label)  # legend handle
                        top = max(top, float(r[col].max()), float(band[1].max()))   # data and band visible
                        ys += [*r[col], *band[0], *band[1]]
                        table.append({"metric": m, "x": x, "solver": solver.upper(), "encoding": enc, **par})
                    if m == "success":
                        ax.set_ylim(-0.03, 1.03)
                    elif m == "tts":                                 # log axis, full decades (as RQ1)
                        ax.set_yscale("log")
                        ax.set_ylim(10.0 ** np.floor(np.log10(min(ys))), 10.0 ** np.ceil(np.log10(max(ys))))
                        ax.yaxis.set_minor_formatter(matplotlib.ticker.NullFormatter())
                    else:
                        ax.set_ylim(0, top * 1.05)
                    if labels:
                        ax.set_xlabel(xlabel)
                        ax.set_ylabel(ylabel)
                    ax.grid(alpha=0.3)
                    ax.legend(loc="upper right" if m == "success" else "upper left",
                              frameon=True, framealpha=0.9, fontsize=11)
                    fig.tight_layout(pad=0.3)
                    fig.tight_layout(pad=0.3)
                    fig.savefig(out / f"{mname}_vs_{x}_{solver}.png", dpi=300)
                    plt.close(fig)
    return pd.DataFrame(table)


def check(rows):
    """Same data and fit as the pre-registered predictor analysis (QA, embeddable instances)."""
    lim = ROOT / "results" / "final_dataset_analysis" / "limitations" / "tabellen"
    for enc, *_ in ENC:
        ref = pd.read_csv(lim / f"rq3_{enc}_praediktoren.csv", sep=";", encoding="utf-8-sig").set_index("praediktor")
        r = rows[f"qa_{enc}"]
        r = r[r.embeddable.astype(bool)]
        for x, name in (("L", "Härte L"), ("N", "Gittergröße N")):
            f = logit_fit(r[x], r.n_solved, r.n_runs)
            assert abs(f["x50"] - ref.loc[name, "x50"]) < 1e-6 * abs(ref.loc[name, "x50"]), (enc, x)
    for arm, want in (("sa_cell", 0.436), ("sa_edge", 0.799), ("qa_cell", 0.149), ("qa_edge", 0.219)):
        assert abs(rows[arm].success_rate.mean() - want) < 5e-4, arm     # RQ2 table, all 103
    for arm, want in (("qa_cell", 0.462), ("qa_edge", 0.460)):         # RQ2 table, embeddable
        assert abs(rows[arm].correct_frac.mean() - want) < 5e-4, arm


def main():
    rows = load()
    check(rows)
    paper = next((a.split("=", 1)[1] for a in sys.argv[1:] if a.startswith("--paper=")), None)
    if paper:
        plot(rows, Path(paper), labels=False)
        plot_combined(Path(paper), rows, labels=False)
        plot_zoom(Path(paper), rows, labels=False)
        for model, suffix in CORRECT_FITS:
            plot_correct(Path(paper), rows, labels=False, model=model, suffix=suffix)
        print("paper plots ->", paper)
        return
    out = ROOT / "results" / "final_dataset_analysis" / "scaling"
    t = plot(rows, out)
    plot_combined(out, rows)
    plot_zoom(out, rows)
    plot_zoom(out, rows, bands=(False,), fname="erfolgsrate_vs_N_qa_zoom_punkte.png", points=True)
    for model, suffix in CORRECT_FITS:
        plot_correct(out, rows, model=model, suffix=suffix)
    (out / "tabellen").mkdir(exist_ok=True)
    for old in ("scaling.md", "scaling.csv"):                     # replaced by scaling_fits.*
        (out / "tabellen" / old).unlink(missing_ok=True)
    t.to_csv(out / "tabellen" / "scaling_fits.csv", index=False)
    with open(out / "tabellen" / "scaling_fits.md", "w", encoding="utf-8") as f:
        f.write(f"# Fits of solution quality vs. N and L (QA at {QA_T} us)\n\n"
                "Success rate: binomial logistic regression over all 103 instances (not embeddable = "
                "0 of 10 runs), fit quality = McFadden R^2, x50 = size at 50 % fitted success. "
                "ARPD of the best read: LOWESS (frac 2/3, no robustness iterations; QA only "
                "embeddable), fit quality = R^2 of the smoothed values. "
                "TTS99 [s] (per read; SA CPU time, QA QPU access time, so not comparable between "
                "the solvers): least squares of log10 TTS on x over the solved instances only, "
                "slope = decades per unit of x, fit quality = R^2 on log10. "
                f"Spearman rho for reference. 95% CIs (and the bands in the plots): percentile "
                f"bootstrap over the instances, {BOOT} resamples, seed 0.\n\n"
                "| metric | x | solver | encoding | model | n | slope [95% CI] | intercept | "
                "x50 [95% CI] | fit quality | Spearman rho |\n|---|---|---|---|---|---|---|---|---|---|---|\n")
        for _, r in t.iterrows():
            logi, par = r.model == "logistic", r.model != "lowess"
            x50 = f"{r.x50:.2f} [{r.x50_ci_lo:.2f}, {r.x50_ci_hi:.2f}]" if logi else "–"
            slope = f"{r.slope:.4f} [{r.slope_ci_lo:.4f}, {r.slope_ci_hi:.4f}]" if par else "–"
            icpt = f"{r.intercept:.3f}" if par else "–"
            f.write(f"| {r.metric} | {r.x} | {r.solver} | {r.encoding} | {r.model} | {int(r.n)} | "
                    f"{slope} | {icpt} | {x50} | {r.fit_quality:.3f} | {r.spearman_rho:.2f} |\n")
    print("checks ok ->", out)


if __name__ == "__main__":
    main()

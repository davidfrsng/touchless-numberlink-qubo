"""RQ1-RQ3 und Preprocessing auf dem Datensatz: Plots (quadratisch) und
Tabellen (Markdown, CSV, LaTeX im Stil der Bachelorarbeit).

Die vorab festgelegten Tests werden exakt wie in src/final_experiment/analyze.py
gerechnet (dieselben Funktionen, dieselben Instanzen, dieselben Holm-Familien)
und Zahl fuer Zahl mit dessen analysis.json verglichen. Neue Metriken aus den
Reads (korrekte Zellen, Verletzungen des besten Reads, Zeiten) stehen als
zusaetzliche Zeilen mit eigener Holm-Familie in den Tabellen.

QA immer bei der fest gewaehlten Annealing-Zeit QA_T = 400 µs (Abweichung von
der Vorab-Regel, siehe METHODS.md Abschnitt 13); nicht einbettbar =
nicht geloest (Erfolgsrate 0, TTS unendlich), Embedding-Metriken nur auf
einbettbaren Instanzen.
"""
import json
import math
import random
from pathlib import Path

import numpy as np
import matplotlib
import matplotlib.pyplot as plt

from final_experiment.analyze import (auc_lower_is_better, finite, holm, logit_fit, median,
                                      paired, rq3_for, spearman, tts99, wilcoxon)

QA_T = 400   # fest gewaehlt; analyze.py mit --qa-time=400 rechnen
CELL_COL, EDGE_COL = "#d62728", "#1f77b4"     # wie in der Bachelorarbeit
SA_COL, QA_COL = "#2ca02c", "#9467bd"
ENC_STYLE = {"cell": (CELL_COL, "s", "cell"), "edge": (EDGE_COL, "o", "edge")}
SOL_STYLE = {"SA": (SA_COL, "s", "SA"), "QA": (QA_COL, "o", f"QA ({QA_T} µs)")}


# ------------------------------------------------------------ Daten

def build(T, rm):
    """Q[arm][instanz] wie analyze.aggregate_cell + Zusatzmetriken; insts wie
    die Manifest-Records, die analyze.rq3_for erwartet; ids wie analyze.main."""
    ia, it = T["instance_arm"], T["iterations"]
    inst = T["instances"].set_index("instance")
    emb = T["embeddings"].set_index("embedding_sha256")
    rmi = rm.set_index(["instance", "arm", "T"])
    base = it[it.branch == "base"]
    Q, insts = {}, {}
    for i, r in inst.iterrows():
        insts[i] = {"id": i, "L": float(r.L), "N": int(r.N), "k": int(r.k), "F": int(r.free_cells), "width": int(r.width),
                    "height": int(r.height), "embedding": {}, "qubo": {},
                    "sat_propagations": float(r.sat_propagations)}
    for arm in ("sa_cell", "sa_edge", "qa_cell", "qa_edge"):
        qa = arm.startswith("qa_")
        enc = arm.split("_")[1]
        rows = ia[(ia.arm == arm) & ((ia.annealing_time_us == QA_T) if qa
                                     else ia.annealing_time_us.isna())].set_index("instance")
        b = base[(base.arm == arm) & ((base.annealing_time_us == QA_T) if qa
                                      else base.annealing_time_us.isna())]
        g = b.groupby("instance")
        per_call = {"qpu_s": g.qpu_access_time_us.mean() / 1e6, "cpu_s": g.cpu_time_s.mean(),
                    "cbf": g.chain_break_fraction_mean.mean()}
        Q[arm] = {}
        for i, r in rows.iterrows():
            t_key = QA_T if qa else -1
            m = rmi.loc[(i, arm, t_key)] if (i, arm, t_key) in rmi.index else None
            d = {"n_runs": int(r.n_runs), "n_solved": int(r.n_solved), "success": float(r.success_rate),
                 "p_gs": float(r.p_gs), "tts_qpu": float(r.tts99_s),
                 "embeddable": bool(r.embeddable) if qa else True,
                 "arpd": None if r.arpd_best_pct is None or np.isnan(r.arpd_best_pct) else float(r.arpd_best_pct),
                 "variables": int(r.qubo_after_variables)}
            for k in ("qpu_s", "cpu_s", "cbf"):
                v = per_call[k].get(i, np.nan)
                d[k] = None if v is None or np.isnan(v) else float(v)
            if m is not None:
                for k in ("best_correct_frac", "best_cycle_share", "best_coverage_share",
                          "best_degree_share", "mean_correct_frac", "cycle_read_share",
                          "mean_arpd_reads"):
                    d[k] = float(m[k])
            Q[arm][i] = d
            insts[i]["qubo"][enc] = {"after_preprocessing": {
                k: r[f"qubo_after_{k}"] for k in ("variables", "logical", "aux", "quadratic_terms",
                                                  "density", "coef_min_abs", "coef_max_abs")},
                "before_preprocessing": {
                k: r[f"qubo_before_{k}"] for k in ("variables", "logical", "aux", "quadratic_terms",
                                                   "density", "coef_min_abs", "coef_max_abs")},
                "variable_reduction_pct": r.qubo_variable_reduction_pct}
            if qa:
                e = {"embeddable": bool(r.embeddable)}
                if r.embeddable:
                    e.update({"max_chain_length": int(r.embedding_max_chain_length),
                              "physical_qubits": int(r.embedding_physical_qubits),
                              "mean_chain_length": float(r.embedding_mean_chain_length)})
                    ps = json.loads(emb.loc[r.embedding_sha256, "per_seed"])
                    e["embedding_search_s"] = float(np.mean([s["wall_s"] for s in ps]))
                insts[i]["embedding"][enc] = e
    ids = sorted(insts, key=lambda i: (insts[i]["N"], insts[i]["L"], i))
    return Q, insts, ids


def preregistered(Q, insts, ids):
    """Exakt wie analyze.main (RQ1, RQ2, RQ3 inkl. Holm-Familien)."""
    both_emb = [i for i in ids if all(insts[i]["embedding"][e]["embeddable"] for e in ("cell", "edge"))]
    qs = lambda i, e, k: insts[i]["qubo"][e]["after_preprocessing"][k]  # noqa: E731
    es = lambda i, e, k: insts[i]["embedding"][e][k]  # noqa: E731
    structure = {k: wilcoxon([qs(i, "cell", k) for i in ids], [qs(i, "edge", k) for i in ids])
                 for k in ("variables", "aux", "quadratic_terms", "coef_max_abs")}
    structure.update({k: wilcoxon([es(i, "cell", k) for i in both_emb], [es(i, "edge", k) for i in both_emb])
                      for k in ("physical_qubits", "max_chain_length", "mean_chain_length")})
    rq1 = dict(structure=structure, qa=paired(Q["qa_cell"], Q["qa_edge"], ids),
               qa_both_embeddable=paired(Q["qa_cell"], Q["qa_edge"], both_emb),
               sa=paired(Q["sa_cell"], Q["sa_edge"], ids))
    fin4 = [i for i in ids if finite(*(Q[a][i]["tts_qpu"] for a in Q))]
    rq1["interaction"] = dict(
        delta_p_gs=wilcoxon([Q["qa_edge"][i]["p_gs"] - Q["qa_cell"][i]["p_gs"] for i in ids],
                            [Q["sa_edge"][i]["p_gs"] - Q["sa_cell"][i]["p_gs"] for i in ids]),
        log10_tts_ratio=wilcoxon(
            [math.log10(Q["qa_cell"][i]["tts_qpu"] / Q["qa_edge"][i]["tts_qpu"]) for i in fin4],
            [math.log10(Q["sa_cell"][i]["tts_qpu"] / Q["sa_edge"][i]["tts_qpu"]) for i in fin4]))
    fam = {f"structure_{k}": v for k, v in structure.items()}
    for grp in ("qa", "sa"):
        for k, v in rq1[grp].items():
            if isinstance(v, dict) and "p" in v:
                fam[f"{grp}_{k}"] = v
    fam.update({f"interaction_{k}": v for k, v in rq1["interaction"].items()})
    holm(fam)
    rq2, fam = {}, {}
    for enc in ("cell", "edge"):
        DS, DQ = Q[f"sa_{enc}"], Q[f"qa_{enc}"]
        pr = paired(DS, DQ, ids)
        both = [i for i in ids if finite(DS[i]["tts_qpu"], DQ[i]["tts_qpu"])]
        gap = dict(tts=spearman([insts[i]["L"] for i in both],
                                [math.log10(DQ[i]["tts_qpu"]) - math.log10(DS[i]["tts_qpu"]) for i in both]),
                   p_gs=spearman([insts[i]["L"] for i in ids], [DS[i]["p_gs"] - DQ[i]["p_gs"] for i in ids]))
        rq2[enc] = dict(paired=pr, gap_vs_L=gap)
        fam.update({f"{enc}_{k}": v for k, v in pr.items() if isinstance(v, dict) and "p" in v})
        fam.update({f"{enc}_gap_{k}": v for k, v in gap.items()})
    holm(fam)
    rq3 = {enc: rq3_for(Q[f"qa_{enc}"], ids, insts, enc) for enc in ("cell", "edge")}
    holm({f"{enc}_{n}": p["spearman_success"] for enc in ("cell", "edge")
          for n, p in rq3[enc]["predictors"].items()})
    return {"rq1": rq1, "rq2": rq2, "rq3": rq3}, both_emb


def compare(a, b, path=""):
    """Rekursiver Vergleich (Zahlen relativ 1e-9). -> Liste abweichender Pfade."""
    out = []
    if isinstance(a, dict) and isinstance(b, dict):
        for k in set(a) | set(b):
            if k not in a or k not in b:
                out.append(f"{path}/{k} fehlt")
            else:
                out += compare(a[k], b[k], f"{path}/{k}")
    elif isinstance(a, (list, tuple)) and isinstance(b, (list, tuple)):
        if len(a) != len(b):
            out.append(f"{path}: Laenge")
        else:
            for j, (x, y) in enumerate(zip(a, b)):
                out += compare(x, y, f"{path}[{j}]")
    elif isinstance(a, (int, float)) and isinstance(b, (int, float)) and not isinstance(a, bool):
        if not (a == b or (math.isinf(a) and math.isinf(b)) or
                abs(a - b) <= 1e-9 * max(1.0, abs(a), abs(b))):
            out.append(f"{path}: {a} != {b}")
    elif (a is None and isinstance(b, float) and math.isinf(b)) or \
            (b is None and isinstance(a, float) and math.isinf(a)):
        pass                                          # analysis.json speichert inf als null
    elif a != b:
        out.append(f"{path}: {a!r} != {b!r}")
    return out


def clean(o):
    if isinstance(o, dict):
        return {k: clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [clean(v) for v in o]
    if isinstance(o, float) and math.isinf(o):
        return None
    return o


# ------------------------------------------------------------ Tabellen

def stars(p):
    if p is None or (isinstance(p, float) and math.isnan(p)):
        return ""
    return "***" if p < 1e-3 else "**" if p < 1e-2 else "*" if p < 0.05 else "n.s."


def fp(p):
    if p is None or (isinstance(p, float) and math.isnan(p)):
        return "–"
    return "<0.001" if p < 1e-3 else f"{p:.3f}"


def fnum(v, nd=3):
    if v is None or (isinstance(v, float) and math.isnan(v)):
        return "–"
    if isinstance(v, float) and math.isinf(v):
        return "∞"
    if isinstance(v, (int, np.integer)):
        return str(int(v))
    if abs(v) >= 100:
        return f"{v:.0f}"
    return f"{v:.{nd}f}"


def row(metric, x, y, p, p_holm=None, higher_better=False, test="Wilcoxon", nd=3, raw=None):
    better = None
    if p is not None and not (isinstance(p, float) and math.isnan(p)) and p < 0.05 \
            and x is not None and y is not None and x != y:
        better = ("x" if x > y else "y") if higher_better else ("x" if x < y else "y")
    return {"metric": metric, "x": fnum(x, nd), "y": fnum(y, nd), "test": test, "p": p,
            "p_holm": p_holm, "better": better, "raw": raw}


def write_table(stem, title, xl, yl, rows, note=""):
    stem.parent.mkdir(parents=True, exist_ok=True)
    md = [f"# {title}", "", f"| Metrik | {xl} | {yl} | Test | p | p (Holm) |", "|---|---|---|---|---|---|"]
    for r in rows:
        x = f"**{r['x']}**" if r["better"] == "x" else r["x"]
        y = f"**{r['y']}**" if r["better"] == "y" else r["y"]
        md.append(f"| {r['metric']} | {x} | {y} | {r['test']} | {fp(r['p'])} {stars(r['p'])} | "
                  f"{fp(r['p_holm'])} |")
    if note:
        md += ["", note]
    stem.with_suffix(".md").write_text("\n".join(md) + "\n", encoding="utf-8")
    csv = ["metrik;" + xl + ";" + yl + ";test;p;p_holm;besser"]
    for r in rows:
        csv.append(";".join([r["metric"], r["x"], r["y"], r["test"],
                             "" if r["p"] is None else f"{r['p']:.6g}",
                             "" if r["p_holm"] is None else f"{r['p_holm']:.6g}",
                             {"x": xl, "y": yl}.get(r["better"], "")]))
    stem.with_suffix(".csv").write_text("\n".join(csv) + "\n", encoding="utf-8-sig")

    def tex(s):
        s = s.replace("p_gs", "@PGS@").replace("TTS99", "@TTS@")   # vor dem Maskieren von "_"
        s = s.replace("%", r"\%").replace("#", r"\#").replace("_", r"\_").replace("µs", r"$\mu$s")
        s = s.replace("@PGS@", "p_gs").replace("@TTS@", "TTS99")
        s = s.replace("≥", r"$\geq$").replace(">", r"$>$").replace("<", r"$<$").replace("∞", r"$\infty$")
        s = s.replace("ρ", r"$\rho$").replace("−", "-").replace("²", r"$^2$")
        return s.replace("p_gs", r"$p_\text{gs}$").replace("TTS99", r"TTS$_{99}$")
    t = [r"\begin{table}[t]\centering", r"\begin{tabular}{l rr r}", r"\toprule",
         f"Metric & {tex(xl)} & {tex(yl)} & $p$ \\\\", r"\midrule"]
    for r in rows:
        x = rf"\textbf{{{tex(r['x'])}}}" if r["better"] == "x" else tex(r["x"])
        y = rf"\textbf{{{tex(r['y'])}}}" if r["better"] == "y" else tex(r["y"])
        st = stars(r["p"])
        ps = tex(fp(r["p"])) + (r"\,n.s." if st == "n.s." else rf"\textsuperscript{{{st}}}" if st else "")
        t.append(f"  {tex(r['metric'])} & {x} & {y} & {ps} \\\\")
    t += [r"\bottomrule", r"\end{tabular}", rf"\caption{{{tex(title)}}}",
          rf"\label{{tab:{stem.name}}}", r"\end{table}"]
    stem.with_suffix(".tex").write_text("\n".join(t) + "\n", encoding="utf-8")


# ------------------------------------------------------------ Plots

def nice(s):
    """'p = <0.001' -> 'p < 0.001' in Titeln und Legenden."""
    return s.replace("p = <0.001", "p < 0.001")


def _log_axis(ax, vals):
    ax.set_yscale("log")
    v = [x for x in vals if x is not None and np.isfinite(x) and x > 0]
    if v:
        lo = 10.0 ** np.floor(np.log10(min(v)))
        hi = 10.0 ** np.ceil(np.log10(max(v) * 1.01))
        ax.set_ylim(lo, max(hi, lo * 10))
    ax.yaxis.set_minor_formatter(matplotlib.ticker.NullFormatter())


def cactus(path, title, sub, ylab, curves, log=False, finite_only=False, n_total=None,
           legend="upper left"):
    """Quadratischer Plot, jede Kurve fuer sich aufsteigend sortiert und verbunden."""
    fig, ax = plt.subplots(figsize=(6.4, 6.4))
    xmax, allv = 0, []
    for vals, col, mk, label in curves:
        v = np.sort(np.asarray([x for x in vals if x is not None], float))
        if finite_only:
            v = v[np.isfinite(v)]
        xmax = max(xmax, len(v))
        allv += list(v)
        ax.plot(np.arange(1, len(v) + 1), v, "-" + mk, color=col, ms=3.5 if len(v) <= 60 else 2.2,
                lw=1.6, label=nice(label))
    if log:
        _log_axis(ax, allv)
    ax.set_xlim(0.5, max(xmax, 1) + 0.5)
    if xmax <= 15:
        ax.xaxis.set_major_locator(matplotlib.ticker.MaxNLocator(integer=True))
    what = "gelöste Instanzen" if finite_only else "Instanzen"
    ax.set_xlabel(f"{what}{f' (von n = {n_total})' if n_total else ''}, "
                  "jede Kurve für sich aufsteigend sortiert")
    ax.set_ylabel(ylab)
    ax.set_title(nice(f"{title}\n{sub}" if sub else title), fontsize=10)
    ax.grid(alpha=0.3)
    ax.legend(loc=legend, frameon=True, framealpha=0.9, fontsize=9)
    fig.tight_layout()
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=150)
    plt.close(fig)


def success_by_chain(path, title, sub, chains, series):
    """Mittlere Erfolgsrate je max. Chain-Laenge (x), eine Linie pro Solver."""
    fig, ax = plt.subplots(figsize=(6.4, 6.4))
    cs = sorted(set(chains))
    for vals, col, mk, label in series:
        y = [np.mean([v for c, v in zip(chains, vals) if c == k]) for k in cs]
        ax.plot(cs, y, "-" + mk, color=col, ms=5, lw=1.8, label=label)
    for k in cs:
        ax.text(k, -0.075, str(sum(c == k for c in chains)), ha="center", va="top", fontsize=7,
                color="grey")
    ax.set_ylim(-0.12, 1.05)
    ax.xaxis.set_major_locator(matplotlib.ticker.MaxNLocator(integer=True))
    ax.set_xlabel("max. Chain-Länge des QA-Embeddings (graue Zahl = Instanzen)")
    ax.set_ylabel("mittlere Erfolgsrate (gelöste Runs / Runs)")
    ax.set_title(nice(f"{title}\n{sub}"), fontsize=10)
    ax.grid(alpha=0.3)
    ax.legend(loc="upper right", frameon=True, framealpha=0.9, fontsize=9)
    fig.tight_layout()
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=150)
    plt.close(fig)


def _boot(rng, n, B=300):
    return [rng.integers(0, n, n) for _ in range(B)]


def boot_ci_mean(values, B=20000, seed=0):
    """Mittelwert und 95-%-Bootstrap-Intervall (Perzentile, Resampling ueber die Instanzen).
    Die Werte werden sortiert, damit das Ergebnis nicht von ihrer Reihenfolge abhaengt."""
    x = np.sort(np.asarray(values, float))
    means = x[np.random.default_rng(seed).integers(0, len(x), (B, len(x)))].mean(axis=1)
    return float(x.mean()), float(np.percentile(means, 2.5)), float(np.percentile(means, 97.5))


def success_effect_note(DX, DY, ids):
    """Effektgroesse der Erfolgsrate (edge - cell in Prozentpunkten) fuer die Tabellennotiz;
    steht so im Paper (Abschnitt Cell vs. Edge Encoding)."""
    m, lo, hi = boot_ci_mean([100 * (DY[i]["success"] - DX[i]["success"]) for i in ids])
    return (f" Erfolgsrate edge − cell: {m:+.1f} Punkte, 95-%-Bootstrap-Intervall "
            f"[{lo:.1f}, {hi:.1f}] (gepaart über die {len(ids)} Instanzen, 20000 Resamples, Seed 0).")


def scatter_fit(path, title, xlab, ylab, series, kind, logx=False, jitter=0.0, xmax=None):
    """Instanzen als Punkte, Trend als Linie mit 95-%-Bootstrap-Band.
    kind 'logit': Erfolgsrate, binomial-logistisch ueber die Runs (wie analyze.logit_fit);
    kind 'loglin': TTS99 der geloesten Instanzen, log10(TTS) linear in x."""
    rng = np.random.default_rng(11)
    fig, ax = plt.subplots(figsize=(6.4, 6.4))
    allx, ally = [], []
    for x, y, k, n, col, mk, name in series:
        x, y = np.asarray(x, float), np.asarray(y, float)
        if kind == "loglin":
            ok = np.isfinite(y)
            x, y = x[ok], y[ok]
        if len(x) < 3:
            ax.plot(x, y, mk, color=col, ms=4, alpha=0.75, label=f"{name} (n = {len(x)})")
            allx += list(x)
            ally += list(y)
            continue
        jx = x + (rng.uniform(-jitter, jitter, len(x)) if jitter else 0)
        sp = spearman(list(x), list(y))
        ax.plot(jx, y, mk, color=col, ms=4, alpha=0.55, mew=0)
        grid = (np.logspace(np.log10(x.min()), np.log10(x.max()), 200) if logx
                else np.linspace(x.min(), x.max(), 200))
        if kind == "logit":
            kk, nn = np.asarray(k, float), np.asarray(n, float)

            def curve(idx):
                f = logit_fit(x[idx], kk[idx], nn[idx])
                return 1 / (1 + np.exp(-(f["intercept"] + f["slope"] * grid)))
        else:
            ly = np.log10(y)

            def curve(idx):
                b, a = np.polyfit(x[idx], ly[idx], 1)
                return 10 ** (a + b * grid)
        main = curve(np.arange(len(x)))
        boots = []
        for idx in _boot(rng, len(x)):
            if len(set(x[idx])) > 1:
                try:
                    boots.append(curve(idx))
                except Exception:
                    pass
        if boots:
            lo, hi = np.percentile(np.array(boots), [2.5, 97.5], axis=0)
            ax.fill_between(grid, lo, hi, color=col, alpha=0.15, lw=0)
        rho = "–" if sp["rho"] is None else f"{sp['rho']:.2f}"
        ax.plot(grid, main, "-", color=col, lw=2,
                label=nice(f"{name} (n = {len(x)}): Spearman ρ = {rho}, p = {fp(sp['p'])}"))
        allx += list(x)
        ally += list(y)
    if logx:
        ax.set_xscale("log")
        if allx and max(allx) / max(min(allx), 1e-9) < 8:     # kurzer Bereich: lesbare Ticks statt 2x10^1
            from matplotlib import ticker
            lo_, hi_ = min(allx), max(allx)
            ax.set_xticks([c for c in (10, 15, 20, 25, 30, 40, 50, 60, 70, 80, 100, 150, 200, 300, 400, 600, 800, 1000)
                           if lo_ * 0.95 <= c <= hi_ * 1.05])
            ax.xaxis.set_major_formatter(ticker.ScalarFormatter())
            ax.xaxis.set_minor_formatter(ticker.NullFormatter())
    if xmax is not None:                  # Achse rechts begrenzen (Fit und Spearman ueber alle Instanzen)
        ax.set_xlim(right=xmax)
    if kind == "loglin":
        _log_axis(ax, ally)
    else:
        ax.set_ylim(-0.05, 1.05)
    ax.set_xlabel(xlab)
    ax.set_ylabel(ylab)
    ax.set_title(title, fontsize=10)
    ax.grid(alpha=0.3)
    ax.legend(loc="upper right" if kind == "logit" else "lower right", frameon=True,
              framealpha=0.9, fontsize=8)
    fig.tight_layout()
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=150)
    plt.close(fig)


# ------------------------------------------------------------ RQ1

TTS_NOTE = ("TTS99 = t_read · ln(0.01) / ln(1 − p_gs) mit t_read = Zeit pro Read (QA: QPU-Access-Zeit "
            "eines Aufrufs / 1000 Reads, SA: CPU-Zeit / 100 Reads) und p_gs gepoolt über die Runs "
            "(vorab festgelegte Definition); TTS99 kann daher kürzer sein als ein einzelner Aufruf.")

EXTRA = [("best_correct_frac", "korrekte Zellen, bester Read [%]", True, 100),
         ("best_cycle_share", "Runs mit echtem Zyklus im besten Read [%]", False, 100),
         ("best_coverage_share", "Runs mit Coverage-Verletzung im besten Read [%]", False, 100),
         ("best_degree_share", "Runs mit Grad-Verletzung im besten Read [%]", False, 100)]


def _extra_rows(DX, DY, ids, specs, fam_name, fam):
    out = []
    for k, lab, hb, scale in specs:
        sel = [i for i in ids if DX[i].get(k) is not None and DY[i].get(k) is not None]
        w = wilcoxon([DX[i][k] for i in sel], [DY[i][k] for i in sel])     # Test auf den Rohwerten
        w["mean_x"], w["mean_y"] = w["mean_x"] * scale, w["mean_y"] * scale  # Anzeige in %
        fam[f"{fam_name}_{k}"] = w
        out.append((f"{lab} (n = {len(sel)})", w, hb))
    return out


def _pre_rows(pr, sel_n, solver):
    t = "QPU" if solver == "QA" else "CPU"
    rows = []
    for name, key in (("> 0 %", "mcnemar_gt0"), ("≥ 50 %", "mcnemar_ge50"), ("100 %", "mcnemar_all")):
        m = pr[key]
        rows.append(row(f"# Instanzen gelöst ({name})", m["x_yes"], m["y_yes"], m["p"],
                        m.get("p_holm"), True, "McNemar"))
    s, g = pr["success"], pr["p_gs"]
    rows.append(row(f"mittlere Erfolgsrate [%] (alle {sel_n})", s["mean_x"] * 100, s["mean_y"] * 100,
                    s["p"], s.get("p_holm"), True, nd=1))
    rows.append(row(f"mittleres p_gs (alle {sel_n})", g["mean_x"], g["mean_y"], g["p"],
                    g.get("p_holm"), True, nd=4))
    lt = pr["log10_tts_qpu"]
    return rows, lt, t


def _quantile_inf(vals, q):
    """Empirisches q-Quantil (kleinster Wert mit Anteil >= q, keine Interpolation), inf erlaubt."""
    v = np.sort(np.asarray(vals, float))
    return v[max(int(np.ceil(q * len(v))) - 1, 0)]


def _logit_poly(x, k, n, deg):
    """Binomiale logistische Regression success ~ Polynom(x) vom Grad deg (wie analyze.logit_fit,
    x standardisiert). Rueckgabe: Log-Likelihood, Vorhersagefunktion, Koeffizienten, mu, sd."""
    from scipy import optimize
    x, k, n = (np.asarray(v, float) for v in (x, k, n))
    mu, sd = x.mean(), x.std() or 1.0

    def design(v):
        z = (np.asarray(v, float) - mu) / sd
        return np.vstack([z ** j for j in range(deg + 1)]).T

    X = design(x)

    def nll(b):
        eta = X @ b
        return -np.sum(k * eta - n * np.logaddexp(0, eta))

    res = optimize.minimize(nll, np.zeros(deg + 1), method="BFGS")
    return -res.fun, (lambda g: 1 / (1 + np.exp(-(design(g) @ res.x)))), res.x, mu, sd


def success_vs_k(Q, insts, ids, d):
    """RQ1/SA/1_erfolgsrate_vs_k.png: SA-Erfolgsrate gegen die Farbanzahl k, cell und edge.
    Punkte: Instanzen; Linie mit Fehlerbalken: Mittel der Instanz-Erfolgsraten je k mit
    95-%-Bootstrap-KI ueber die Instanzen; gestrichelt: quadratischer binomialer Logit-Fit.
    Kruemmungstest: quadratisch gegen linear, Likelihood-Quotient mit Quasi-Binomial-Korrektur
    (Dispersion aus dem quadratischen Modell, F-Test), weil die Runs einer Instanz nicht
    unabhaengig sind. Scheitel nur genannt, wenn er im Datenbereich liegt."""
    from scipy import stats as st
    rng = np.random.default_rng(7)
    ks = sorted({insts[i]["k"] for i in ids})
    cnt = {kk: sum(insts[i]["k"] == kk for i in ids) for kk in ks}
    fig, ax = plt.subplots(figsize=(6.4, 6.4))
    for enc, off in (("cell", -0.12), ("edge", 0.12)):
        D = Q[f"sa_{enc}"]
        col, mk = ENC_STYLE[enc][:2]
        x = np.array([insts[i]["k"] for i in ids], float)
        y = np.array([D[i]["success"] for i in ids], float)
        kk_ = np.array([D[i]["n_solved"] for i in ids], float)
        nn_ = np.array([D[i]["n_runs"] for i in ids], float)
        ax.plot(x + off + rng.uniform(-0.06, 0.06, len(x)), y, mk, color=col, ms=3.5,
                alpha=0.3, mew=0)
        means, lo, hi = [], [], []
        for kv in ks:
            v = y[x == kv]
            means.append(v.mean())
            if len(v) > 1:
                bs = [rng.choice(v, len(v)).mean() for _ in range(2000)]
                lo.append(v.mean() - np.percentile(bs, 2.5))
                hi.append(np.percentile(bs, 97.5) - v.mean())
            else:
                lo.append(0.0)
                hi.append(0.0)
        sp = spearman(list(x), list(y))
        ax.errorbar(np.array(ks) + off, means, yerr=[lo, hi], fmt="-" + mk, color=col, lw=2,
                    ms=7, capsize=3, label=nice(f"SA {enc}: Mittel je k (95-%-KI), "
                                                f"ρ = {sp['rho']:.2f}, p = {fp(sp['p'])}"))
        ll1 = _logit_poly(x, kk_, nn_, 1)[0]
        ll2, pred, b, mu, sd = _logit_poly(x, kk_, nn_, 2)
        p2 = np.clip(pred(x), 1e-9, 1 - 1e-9)
        phi = max(1.0, float(np.sum((kk_ - nn_ * p2) ** 2 / (nn_ * p2 * (1 - p2)))) / (len(x) - 3))
        Fv = max(0.0, 2 * (ll2 - ll1)) / phi
        pq = float(st.f.sf(Fv, 1, len(x) - 3))
        vert = mu - sd * b[1] / (2 * b[2]) if b[2] != 0 else None
        shape = ("∩-förmig" if b[2] < 0 else "∪-förmig") if pq < 0.05 else "keine sign. Krümmung"
        vtxt = (f", Scheitel k ≈ {vert:.1f}" if pq < 0.05 and vert is not None
                and min(ks) <= vert <= max(ks) else "")
        grid = np.linspace(min(ks), max(ks), 300)
        ax.plot(grid, pred(grid), "--", color=col, lw=1.4,
                label=nice(f"SA {enc}: quadr. Logit-Fit, Krümmung p = {fp(pq)} ({shape}{vtxt})"))
        print(f"KPLOT {enc} spearman={sp['rho']:.3f} p={sp['p']:.3g} quad_p={pq:.3g} b2={b[2]:.3f} "
              f"phi={phi:.2f} vertex={vert} means=" + ", ".join(f"{kv}:{m:.2f}(n={cnt[kv]})"
                                                               for kv, m in zip(ks, means)))
    ax.set_xticks(ks)
    ax.set_xticklabels([f"{kv}\n({cnt[kv]})" for kv in ks])
    ax.set_ylim(-0.05, 1.12)
    ax.set_xlabel("Farbanzahl k (in Klammern: Instanzen je k)")
    ax.set_ylabel("Erfolgsrate (gelöste Runs / Runs)")
    ax.set_title("RQ1 SA: Erfolgsrate gegen die Farbanzahl k\n(alle 103 Instanzen, cell und edge)",
                 fontsize=10)
    ax.grid(alpha=0.3)
    ax.legend(loc="upper right", frameon=True, framealpha=0.9, fontsize=7)
    fig.tight_layout()
    path = d / "SA" / "1_erfolgsrate_vs_k.png"
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=150)
    plt.close(fig)


FREE_LAB = "freie Zellen N_free = m·n − 2k"


def free_cells_plots(Q, insts, ids, out):
    """Encoding-unabhaengiges Groessenmass N_free = m·n − 2k (Zellen ohne Endpunkt, die gefuellt
    werden muessen). In RQ1/free_cell/ (lineare x-Achse) und RQ1/free_cell_log/ (logarithmische
    x-Achse, staucht den duennen Bereich grosser N_free; Fits unveraendert, nur die Achse):
    1_erfolgsrate_<enc>_sa_vs_qa.png: Erfolgsrate SA und QA je Encoding, logistischer Fit
    (Limitations, SA gegen QA); 2_tts99_<solver>_cell_vs_edge.png: TTS99 cell und edge je
    Solver, nur geloeste Instanzen, log-linearer Fit (cell gegen edge)."""
    for logx, sub in ((False, "free_cell"), (True, "free_cell_log")):
        xl = FREE_LAB + (" (log. Achse)" if logx else "")
        for enc in ("cell", "edge"):
            series = []
            for solver in ("SA", "QA"):
                D = Q[f"{solver.lower()}_{enc}"]
                series.append(([insts[i]["F"] for i in ids], [D[i]["success"] for i in ids],
                               [D[i]["n_solved"] for i in ids], [D[i]["n_runs"] for i in ids],
                               *SOL_STYLE[solver]))
            scatter_fit(out / "RQ1" / sub / f"1_erfolgsrate_{enc}_sa_vs_qa.png",
                        f"RQ2 {enc}: Erfolgsrate gegen {FREE_LAB}, SA und QA\n"
                        f"(alle {len(ids)} Instanzen, QA: nicht einbettbar = ungelöst)",
                        xl, "Erfolgsrate (gelöste Runs / Runs)", series, "logit",
                        logx=logx, jitter=0.0 if logx else 0.4, xmax=70)
        for solver in ("SA", "QA"):
            t = "QPU" if solver == "QA" else "CPU"
            series = [([insts[i]["F"] for i in ids], [Q[f"{solver.lower()}_{enc}"][i]["tts_qpu"] for i in ids],
                       None, None, *ENC_STYLE[enc]) for enc in ("cell", "edge")]
            scatter_fit(out / "RQ1" / sub / f"2_tts99_{solver.lower()}_cell_vs_edge.png",
                        f"RQ1 {solver}{f' ({QA_T} µs)' if solver == 'QA' else ''}: TTS99 {t} gegen "
                        f"{FREE_LAB}\n(nur gelöste Instanzen)",
                        xl, f"TTS99 {t} [s]", series, "loglin", logx=logx)


N_CLASSES = ((25, 25), (30, 36), (40, 49), (54, 64), (81, 100))    # Groessenklassen der Gitter


def tts_quantile_by_n(Q, insts, ids, d):
    """TTS99 je Groessenklasse von N, belastbarer als ein Fit ueber die geloesten Instanzen:
    Median (und 25-%-Quantil) ueber ALLE Instanzen der Klasse, ungeloeste (QA: auch nicht
    einbettbare) als unendlich; ein Punkt erscheint nur, solange das Quantil endlich ist. Klassen
    statt einzelner N, weil viele Gittergroessen nur 1-5 Instanzen haben. Dateien: SA/ und
    QA/2_tts99_vs_N_quantile.png (Median und 25-%-Quantil), 2_tts99_vs_N_quantile_sa_qa.png
    (Median, SA und QA)."""
    cls = [(lo, hi, [i for i in ids if lo <= insts[i]["N"] <= hi]) for lo, hi in N_CLASSES]
    cls = [c for c in cls if c[2]]
    pos = np.arange(len(cls))
    labels = [(f"{lo}" if lo == hi else f"{lo}–{hi}") + f"\n(n = {len(m)})" for lo, hi, m in cls]
    for solvers, rel in ((("SA",), "SA/2_tts99_vs_N_quantile.png"), (("QA",), "QA/2_tts99_vs_N_quantile.png"),
                         (("SA", "QA"), "2_tts99_vs_N_quantile_sa_qa.png")):
        fig, ax = plt.subplots(figsize=(6.4, 6.4))
        ally = []
        for solver in solvers:
            for enc in ("cell", "edge"):
                D = Q[f"{solver.lower()}_{enc}"]
                col, mk = ENC_STYLE[enc][:2]
                for q in ((0.5,) if len(solvers) > 1 else (0.5, 0.25)):
                    ys = []
                    for _, _, members in cls:     # unendliches Quantil -> NaN, die Linie bricht dort ab
                        v = [D[i]["tts_qpu"] if finite(D[i]["tts_qpu"]) else np.inf for i in members]
                        val = _quantile_inf(v, q)
                        ys.append(val if np.isfinite(val) else np.nan)
                    if not np.isfinite(ys).any():
                        continue
                    ls = ("-" if solver == "SA" else "--") if q == 0.5 else ":"
                    lab = (f"{solver}{f' ({QA_T} µs)' if solver == 'QA' else ''} {enc}: "
                           + ("Median" if q == 0.5 else "25-%-Quantil"))
                    hollow = q != 0.5 or (len(solvers) > 1 and solver == "QA")
                    ax.plot(pos, ys, ls + mk, color=col, lw=1.8, ms=6,
                            mfc="white" if hollow else col, label=lab)
                    ally += [y for y in ys if np.isfinite(y)]
        _log_axis(ax, ally)
        ax.set_xticks(pos)
        ax.set_xticklabels(labels)
        ax.set_xlim(-0.4, len(cls) - 0.6)
        ax.set_xlabel("Gittergröße N (Zellen), Größenklassen")
        ax.set_ylabel("TTS99 [s]" + (" (SA: CPU, QA: QPU)" if len(solvers) > 1
                                      else (" QPU" if solvers == ("QA",) else " CPU")))
        what = "Median" if len(solvers) > 1 else "Median und 25-%-Quantil"
        ax.set_title(f"RQ1 {'SA und QA' if len(solvers) > 1 else solvers[0]}: {what} der TTS99 je Größenklasse\n"
                     "über alle Instanzen, ungelöst = ∞; kein Punkt = Quantil unendlich", fontsize=10)
        ax.grid(alpha=0.3)
        ax.legend(loc="upper left", frameon=True, framealpha=0.9, fontsize=8)
        fig.tight_layout()
        path = d / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        fig.savefig(path, dpi=150)
        plt.close(fig)


def tts_combined(Q, insts, ids, d):
    """RQ1/2_tts99_vs_<N|L>_sa_qa.png: TTS99 gegen N bzw. L, SA und QA, beide Encodings in einem
    Plot. Nur geloeste Instanzen als blasse Punkte; Linie: log10(TTS99) linear in x je Arm (wie
    scatter_fit 'loglin'); SA durchgezogen (CPU-Zeit), QA gestrichelt (QPU-Zeit), Zeiten der
    beiden Solver nicht direkt vergleichbar; Spearman rho in der Legende."""
    for key, xlab in (("N", "Gittergröße N (Zellen)"), ("L", "Härte L")):
        fig, ax = plt.subplots(figsize=(6.4, 6.4))
        ally = []
        for solver, ls in (("SA", "-"), ("QA", "--")):
            for enc in ("cell", "edge"):
                D = Q[f"{solver.lower()}_{enc}"]
                pts = [(insts[i][key], D[i]["tts_qpu"]) for i in ids if finite(D[i]["tts_qpu"])]
                x = np.array([a for a, _ in pts], float)
                y = np.array([b for _, b in pts], float)
                col, mk = ENC_STYLE[enc][:2]
                ax.plot(x, y, mk, color=col, ms=3.5, alpha=0.35, mew=0,
                        mfc=col if solver == "SA" else "none", mec=col)
                sp = spearman(list(x), list(y))
                rho = "–" if sp["rho"] is None else f"{sp['rho']:.2f}"
                lab = (f"{solver}{f' ({QA_T} µs)' if solver == 'QA' else ''} {enc} (n = {len(x)}): "
                       f"ρ = {rho}, p = {fp(sp['p'])}")
                if len(set(x)) > 1:
                    b, a = np.polyfit(x, np.log10(y), 1)
                    grid = np.linspace(x.min(), x.max(), 200)
                    ax.plot(grid, 10 ** (a + b * grid), ls, color=col, lw=2.2, label=nice(lab))
                ally += list(y)
        _log_axis(ax, ally)
        ax.set_xlabel(xlab)
        ax.set_ylabel("TTS99 [s] (SA: CPU, QA: QPU)")
        ax.set_title(f"RQ1: TTS99 gegen {xlab}, SA und QA (nur gelöste Instanzen)\n"
                     "SA-CPU- und QA-QPU-Zeiten nicht direkt vergleichbar", fontsize=10)
        ax.grid(alpha=0.3)
        ax.legend(loc="lower right", frameon=True, framealpha=0.9, fontsize=7.5)
        fig.tight_layout()
        path = d / f"2_tts99_vs_{key}_sa_qa.png"
        path.parent.mkdir(parents=True, exist_ok=True)
        fig.savefig(path, dpi=150)
        plt.close(fig)


def success_combined(Q, insts, ids, d):
    """RQ1/1_erfolgsrate_vs_<N|L>_sa_qa.png: Erfolgsrate gegen N bzw. L, SA und QA, beide
    Encodings in einem Plot. Logistische Fits ueber alle Instanzen (binomial ueber die Runs wie
    analyze.logit_fit; QA: nicht einbettbar = 0 von 10 Runs), ohne Punkte; SA durchgezogen,
    QA gestrichelt; Spearman rho der Erfolgsrate je Instanz in der Legende."""
    for key, xlab in (("N", "Gittergröße N (Zellen)"), ("L", "Härte L")):
        x = np.array([insts[i][key] for i in ids], float)
        grid = np.linspace(x.min(), x.max(), 300)
        fig, ax = plt.subplots(figsize=(6.4, 6.4))
        for solver, ls in (("SA", "-"), ("QA", "--")):
            for enc in ("cell", "edge"):
                D = Q[f"{solver.lower()}_{enc}"]
                k = [D[i]["n_solved"] for i in ids]
                n = [D[i]["n_runs"] for i in ids]
                f = logit_fit(x, k, n)
                yv = 1 / (1 + np.exp(-(f["intercept"] + f["slope"] * grid)))
                sp = spearman(list(x), [D[i]["success"] for i in ids])
                rho = "–" if sp["rho"] is None else f"{sp['rho']:.2f}"
                lab = f"{solver}{f' ({QA_T} µs)' if solver == 'QA' else ''} {enc}: ρ = {rho}, p = {fp(sp['p'])}"
                ax.plot(grid, yv, ls, color=ENC_STYLE[enc][0], lw=2.2, label=nice(lab))
        ax.set_xlabel(xlab)
        ax.set_ylabel("Erfolgsrate (gelöste Runs / Runs)")
        ax.set_ylim(-0.03, 1.03)
        ax.set_title(f"RQ1: Erfolgsrate gegen {xlab}, SA und QA\n"
                     f"logistische Fits über alle {len(ids)} Instanzen (QA: nicht einbettbar = ungelöst)",
                     fontsize=10)
        ax.grid(alpha=0.3)
        ax.legend(loc="upper right", frameon=True, framealpha=0.9, fontsize=8)
        fig.tight_layout()
        path = d / f"1_erfolgsrate_vs_{key}_sa_qa.png"
        path.parent.mkdir(parents=True, exist_ok=True)
        fig.savefig(path, dpi=150)
        plt.close(fig)


RQ1_NOTE = ("McNemar für gelöste Instanzen, sonst Wilcoxon gepaart; fett = signifikant besser "
            "(p < 0.05). p (Holm): vorab festgelegte Zeilen in der Holm-Familie von RQ1, "
            "zusätzliche Metriken (Zeiten, Reads, Embedding-Suche) in einer eigenen Familie. "
            "Nicht einbettbar zählt als nicht gelöst. " + TTS_NOTE)


def _rq1_rows(Q, insts, ids, R, both_emb, solver):
    """Tabellenzeilen cell gegen edge für einen Solver; fam = zusätzliche Tests (eigene Holm-Familie)."""
    DX, DY = Q[f"{solver.lower()}_cell"], Q[f"{solver.lower()}_edge"]
    pr = R["rq1"][solver.lower()]
    fam = {}
    rows, lt, t = _pre_rows(pr, len(ids), solver)
    both = [i for i in ids if finite(DX[i]["tts_qpu"], DY[i]["tts_qpu"])]
    rows.append(row(f"Median TTS99 {t} (beide gelöst, n = {len(both)}) [s]",
                    median([DX[i]["tts_qpu"] for i in both]), median([DY[i]["tts_qpu"] for i in both]),
                    lt["p"], lt.get("p_holm"), False, "Wilcoxon (log)", nd=3))
    sel = both_emb if solver == "QA" else ids
    k_time = "qpu_s" if solver == "QA" else "cpu_s"
    w = wilcoxon([DX[i][k_time] for i in sel], [DY[i][k_time] for i in sel])
    fam["time"] = w
    extra = [(f"mittlere {t}-Zeit pro Aufruf [s] (n = {len(sel)})", w, False)]
    extra += _extra_rows(DX, DY, sel, EXTRA, solver, fam)
    if solver == "QA":
        w = wilcoxon([DX[i]["cbf"] for i in both_emb], [DY[i]["cbf"] for i in both_emb])
        w["mean_x"], w["mean_y"] = w["mean_x"] * 100, w["mean_y"] * 100
        fam["cbf"] = w
        extra.append((f"mittlerer Chain-Break-Anteil [%] (n = {len(both_emb)})", w, False))
        e = [insts[i]["embedding"] for i in both_emb]
        w = wilcoxon([x["cell"]["embedding_search_s"] for x in e],
                     [x["edge"]["embedding_search_s"] for x in e])
        fam["emb_search"] = w
        extra.append((f"mittlere Embedding-Suche [s] (n = {len(both_emb)})", w, False))
    holm(fam)
    for lab, w, hb in extra:
        rows.append(row(lab, w["mean_x"], w["mean_y"], w["p"], w["p_holm"], hb,
                        nd=1 if "%" in lab else 3))
    st = R["rq1"]["structure"]
    if solver == "QA":
        for k, lab in (("max_chain_length", "mittlere max. Chain-Länge"),
                       ("mean_chain_length", "mittlere Chain-Länge"),
                       ("physical_qubits", "mittlere physikalische Qubits")):
            rows.append(row(f"{lab} (n = {st[k]['n']})", st[k]["mean_x"], st[k]["mean_y"],
                            st[k]["p"], st[k]["p_holm"], False, nd=2))
    for k, lab in (("variables", "mittlere QUBO-Variablen"), ("aux", "mittlere Hilfsvariablen"),
                   ("quadratic_terms", "mittlere quadratische Terme")):
        rows.append(row(f"{lab} (n = {st[k]['n']})", st[k]["mean_x"], st[k]["mean_y"], st[k]["p"],
                        st[k]["p_holm"], False, nd=1))
    return rows, fam


def rq1(Q, insts, ids, R, both_emb, out):
    d = out / "RQ1"
    rows_by = {}
    for solver in ("QA", "SA"):
        DX, DY = Q[f"{solver.lower()}_cell"], Q[f"{solver.lower()}_edge"]
        pr = R["rq1"][solver.lower()]
        lt, t = pr["log10_tts_qpu"], "QPU" if solver == "QA" else "CPU"
        st = R["rq1"]["structure"]
        rows, _ = _rq1_rows(Q, insts, ids, R, both_emb, solver)
        rows_by[solver] = rows
        title = (f"cell gegen edge unter {solver}" + (f" ({QA_T} µs)" if solver == "QA" else "")
                 + f", {len(ids)} Instanzen")
        write_table(d / "tabellen" / f"rq1_{solver}", title, "cell", "edge", rows,
                    RQ1_NOTE + success_effect_note(DX, DY, ids))
        # Plots
        sub_s = (f"Mittel: cell {pr['success']['mean_x']:.3f} / edge {pr['success']['mean_y']:.3f}, "
                 f"Wilcoxon p = {fp(pr['success']['p'])}")
        cactus(d / solver / "1_erfolgsrate.png",
               f"RQ1 {solver}{f' ({QA_T} µs)' if solver == 'QA' else ''}: Erfolgsrate, cell gegen edge",
               sub_s, "Erfolgsrate (gelöste Runs / Runs)",
               [([DX[i]["success"] for i in ids], *ENC_STYLE["cell"][:2], f"cell ({len(ids)} Instanzen)"),
                ([DY[i]["success"] for i in ids], *ENC_STYLE["edge"][:2], f"edge ({len(ids)} Instanzen)")])
        nx = sum(finite(DX[i]["tts_qpu"]) for i in ids)
        ny = sum(finite(DY[i]["tts_qpu"]) for i in ids)
        cactus(d / solver / "2_tts99.png",
               f"RQ1 {solver}{f' ({QA_T} µs)' if solver == 'QA' else ''}: TTS99 {t} (nur gelöste Instanzen)",
               f"pro Instanz, beide gelöst ({lt['n']}): Wilcoxon (log) p = {fp(lt['p'])}",
               f"TTS99 {t} [s]",
               [([DX[i]["tts_qpu"] for i in ids], *ENC_STYLE["cell"][:2], f"cell: {nx} von {len(ids)} gelöst"),
                ([DY[i]["tts_qpu"] for i in ids], *ENC_STYLE["edge"][:2], f"edge: {ny} von {len(ids)} gelöst")],
               log=True, finite_only=True, n_total=len(ids), legend="lower right")
        # TTS99 gegen Instanzmerkmale: dieselben Werte wie 2_tts99 (nur geloeste Instanzen), x =
        # Merkmal statt Rang; Linie: log10(TTS99) linear in x mit 95-%-Bootstrap-Band. SAT-Aufwand
        # = Propagationen (Konflikte sind bei 87 von 103 Instanzen 0, Entscheidungen meist 2).
        feats = [("L", "Härte L", lambda i, enc: insts[i]["L"], False),
                 ("N", "Gittergröße N (Zellen)", lambda i, enc: insts[i]["N"], False),
                 ("qubo_variablen", "QUBO-Variablen nach Preprocessing",
                  lambda i, enc: Q[f"{solver.lower()}_{enc}"][i]["variables"], True),
                 ("sat_aufwand", "Aufwand des SAT-Solvers (Propagationen)",
                  lambda i, enc: insts[i]["sat_propagations"], True)]
        if solver == "QA":
            feats.append(("max_chain", "max. Chain-Länge des Embeddings",
                          lambda i, enc: insts[i]["embedding"][enc].get("max_chain_length", np.nan), False))
        # Erfolgsrate gegen N und L, cell und edge, Instanzen als Punkte, logistischer Fit
        for key, xlab, jit in (("N", "Gittergröße N (Zellen)", 0.4), ("L", "Härte L", 0.04)):
            series = [([insts[i][key] for i in ids], [D[i]["success"] for i in ids],
                       [D[i]["n_solved"] for i in ids], [D[i]["n_runs"] for i in ids],
                       *ENC_STYLE[enc][:2], enc) for enc, D in (("cell", DX), ("edge", DY))]
            scatter_fit(d / solver / f"1_erfolgsrate_vs_{key}.png",
                        f"RQ1 {solver}{f' ({QA_T} µs)' if solver == 'QA' else ''}: Erfolgsrate gegen "
                        f"{xlab}\n(alle {len(ids)} Instanzen" + (", nicht einbettbar = ungelöst)"
                                                                  if solver == "QA" else ")"),
                        xlab, "Erfolgsrate (gelöste Runs / Runs)", series, "logit", jitter=jit)
        for fname, xlab, fx, logx in feats:
            series = []
            for enc, D in (("cell", DX), ("edge", DY)):
                pts = [(fx(i, enc), D[i]["tts_qpu"]) for i in ids]
                pts = [(a, b) for a, b in pts if a is not None and np.isfinite(a)]
                series.append(([a for a, _ in pts], [b for _, b in pts], None, None,
                               *ENC_STYLE[enc][:2], enc))
            scatter_fit(d / solver / f"2_tts99_vs_{fname}.png",
                        f"RQ1 {solver}{f' ({QA_T} µs)' if solver == 'QA' else ''}: TTS99 {t} gegen "
                        f"{xlab}\n(nur gelöste Instanzen)",
                        xlab, f"TTS99 {t} [s]", series, "loglin", logx=logx)
        if solver == "QA":
            for k, fname, lab in (("max_chain_length", "3_max_chain_laenge.png", "max. Chain-Länge"),
                                  ("physical_qubits", "4_physikalische_qubits.png", "physikalische Qubits")):
                vals = {e: [insts[i]["embedding"][e][k] for i in ids if insts[i]["embedding"][e]["embeddable"]]
                        for e in ("cell", "edge")}
                w = st[k]
                cactus(d / solver / fname, f"RQ1 QA: {lab} des Embeddings, cell gegen edge",
                       f"Mittel (beide einbettbar, n = {w['n']}): cell {w['mean_x']:.1f} / edge "
                       f"{w['mean_y']:.1f}, Wilcoxon p = {fp(w['p'])}", lab,
                       [(vals["cell"], *ENC_STYLE["cell"][:2], f"cell ({len(vals['cell'])} einbettbar)"),
                        (vals["edge"], *ENC_STYLE["edge"][:2], f"edge ({len(vals['edge'])} einbettbar)")],
                       log=(k == "physical_qubits"))
    success_combined(Q, insts, ids, d)
    tts_combined(Q, insts, ids, d)
    tts_quantile_by_n(Q, insts, ids, d)
    success_vs_k(Q, insts, ids, d)
    free_cells_plots(Q, insts, ids, d.parent)
    return rows_by


# ------------------------------------------------------------ RQ1 ohne Trainingsinstanzen

# Benchmark-Instanzen, die auch Trainingsinstanzen des Tunings waren (METHODS.md, Abschnitt 13):
# TRAIN_INSTANCES in experiments/{sa,qa}_tuning_{cell,edge}/run.py (5x5 v3, v5; 6x6 v5, v6) und
# TUNE_INSTANCES in experiments/penalty_tuning_{cell,edge}/run.py (5x5 v1, 6x6 v6; 4x4 v1 ist
# nicht im Benchmark).
TRAINING = ("5x5_normal_v1", "5x5_normal_v3", "5x5_normal_v5", "6x6_normal_v5", "6x6_normal_v6")


def _table3(Q, ids, R, fam_qa):
    """Zeilen der Paper-Tabelle cell vs. edge (Table 3): Wert cell/edge, n, p, Gewinner, signifikant."""
    def entry(stat, x, y, n, p, higher_better):
        win = "gleich" if x == y else ("cell" if (x > y) == higher_better else "edge")
        return dict(stat=stat, cell=x, edge=y, n=n, p=p, winner=win, significant=bool(p < 0.05))
    out = {}
    for s in ("sa", "qa"):
        pr, DX, DY = R["rq1"][s], Q[f"{s}_cell"], Q[f"{s}_edge"]
        both = [i for i in ids if finite(DX[i]["tts_qpu"], DY[i]["tts_qpu"])]
        sr, g, lt = pr["success"], pr["p_gs"], pr["log10_tts_qpu"]
        m = {"success_rate_pct": entry("mean", sr["mean_x"] * 100, sr["mean_y"] * 100, sr["n"], sr["p"], True),
             "p_gs": entry("mean", g["mean_x"], g["mean_y"], g["n"], g["p"], True),
             "tts99_s": entry("median", median([DX[i]["tts_qpu"] for i in both]),
                              median([DY[i]["tts_qpu"] for i in both]), len(both), lt["p"], False)}
        if s == "qa":
            st = R["rq1"]["structure"]
            for k in ("physical_qubits", "mean_chain_length", "max_chain_length"):
                m[k] = entry("mean", st[k]["mean_x"], st[k]["mean_y"], st[k]["n"], st[k]["p"], False)
            c = fam_qa["cbf"]
            m["chain_break_pct"] = entry("mean", c["mean_x"], c["mean_y"], c["n"], c["p"], False)
        out[s.upper()] = m
    return out


def rq1_without_training(Q, insts, ids, R, both_emb, out):
    """Robustheit von RQ1 (Table 3): cell gegen edge ohne die Trainingsinstanzen des Tunings,
    mit denselben Tests (preregistered, _rq1_rows) auf den übrigen Instanzen."""
    assert all(i in ids for i in TRAINING), [i for i in TRAINING if i not in ids]
    ids_wo = [i for i in ids if i not in TRAINING]
    R_wo, both_emb_wo = preregistered(Q, insts, ids_wo)
    fam_wo = {}
    for solver in ("QA", "SA"):
        rows, fam_wo[solver] = _rq1_rows(Q, insts, ids_wo, R_wo, both_emb_wo, solver)
        title = (f"cell gegen edge unter {solver}" + (f" ({QA_T} µs)" if solver == "QA" else "")
                 + f", {len(ids_wo)} Instanzen (ohne die {len(TRAINING)} Trainingsinstanzen)")
        write_table(out / "RQ1" / "tabellen" / f"rq1_{solver}_without_training", title, "cell", "edge", rows,
                    RQ1_NOTE + " Ohne die Trainingsinstanzen des Tunings (" + ", ".join(TRAINING)
                    + "); alle Tests und Holm-Familien neu auf den übrigen Instanzen.")
    full = _table3(Q, ids, R, _rq1_rows(Q, insts, ids, R, both_emb, "QA")[1])
    wo = _table3(Q, ids_wo, R_wo, fam_wo["QA"])
    rows = {s: {k: dict(full=full[s][k], without_training=wo[s][k],
                        same_winner=full[s][k]["winner"] == wo[s][k]["winner"],
                        same_significance=full[s][k]["significant"] == wo[s][k]["significant"])
                for k in full[s]} for s in full}
    return dict(training_instances=list(TRAINING), n_instances=len(ids_wo),
                n_both_embeddable=len(both_emb_wo), table3=rows,
                unchanged=all(r["same_winner"] and r["same_significance"]
                              for m in rows.values() for r in m.values()))


# ------------------------------------------------------------ RQ2

def rq2(Q, insts, ids, R, out):
    d = out / "RQ2"
    for enc in ("cell", "edge"):
        DS, DQ = Q[f"sa_{enc}"], Q[f"qa_{enc}"]
        pr, gap = R["rq2"][enc]["paired"], R["rq2"][enc]["gap_vs_L"]
        rows, lt, _ = _pre_rows(pr, len(ids), "SA")
        both = [i for i in ids if finite(DS[i]["tts_qpu"], DQ[i]["tts_qpu"])]
        rows.append(row(f"Median TTS99 (SA CPU, QA QPU; beide gelöst, n = {len(both)}) [s]",
                        median([DS[i]["tts_qpu"] for i in both]), median([DQ[i]["tts_qpu"] for i in both]),
                        lt["p"], lt.get("p_holm"), False, "Wilcoxon (log)"))
        for k, lab in (("tts", "Spearman(L, log10 TTS QA − SA)"), ("p_gs", "Spearman(L, p_gs SA − QA)")):
            g = gap[k]
            rows.append({"metric": f"{lab} (n = {g['n']})", "x": "ρ = " + fnum(g["rho"], 2), "y": "",
                         "test": "Spearman", "p": g["p"], "p_holm": g.get("p_holm"), "better": None})
        fam, extra = {}, []
        emb = [i for i in ids if DQ[i]["embeddable"]]
        w = wilcoxon([DS[i]["arpd"] for i in emb if DQ[i]["arpd"] is not None],
                     [DQ[i]["arpd"] for i in emb if DQ[i]["arpd"] is not None])
        fam["arpd"] = w
        extra.append((f"mittlere ARPD bester Read [%] (n = {w['n']})", w, False))
        extra += _extra_rows(DS, DQ, emb, EXTRA, "rq2", fam)
        sel = [i for i in emb if DS[i].get("mean_arpd_reads") is not None
               and DQ[i].get("mean_arpd_reads") is not None]
        w = wilcoxon([DS[i]["mean_arpd_reads"] for i in sel], [DQ[i]["mean_arpd_reads"] for i in sel])
        fam["arpd_reads"] = w
        extra.append((f"mittlere ARPD aller Reads [%] (n = {len(sel)})", w, False))
        holm(fam)
        for lab, w, hb in extra:
            rows.append(row(lab, w["mean_x"], w["mean_y"], w["p"], w["p_holm"], hb,
                            nd=1 if "%" in lab else 3))
        write_table(d / "tabellen" / f"rq2_{enc}", f"SA gegen QA ({QA_T} µs), {enc}, {len(ids)} Instanzen",
                    "SA", "QA", rows,
                    "McNemar für gelöste Instanzen, sonst Wilcoxon gepaart; fett = signifikant besser "
                    "(p < 0.05). p (Holm): vorab festgelegte Zeilen in der Holm-Familie von RQ2, "
                    "zusätzliche Metriken in einer eigenen Familie. Read-Metriken nur auf in QA "
                    "einbettbaren Instanzen. " + TTS_NOTE)
        s = pr["success"]
        cactus(d / enc / "1_erfolgsrate_vs_instanzen.png", f"RQ2 {enc}: Erfolgsrate, SA gegen QA",
               f"Mittel: SA {s['mean_x']:.3f} / QA {s['mean_y']:.3f}, Wilcoxon p = {fp(s['p'])}",
               "Erfolgsrate (gelöste Runs / Runs)",
               [([DS[i]["success"] for i in ids], *SOL_STYLE["SA"][:2], f"SA ({len(ids)} Instanzen)"),
                ([DQ[i]["success"] for i in ids], *SOL_STYLE["QA"][:2], f"QA {QA_T} µs ({len(ids)} Instanzen)")])
        ch = [insts[i]["embedding"][enc]["max_chain_length"] for i in emb]
        success_by_chain(d / enc / "2_erfolgsrate_vs_max_chain.png",
                         f"RQ2 {enc}: mittlere Erfolgsrate je max. Chain-Länge",
                         f"{len(emb)} in QA einbettbare Instanzen\nSA nutzt kein Embedding, "
                         "die Chain-Länge dient nur als Härte-Achse", ch,
                         [([DS[i]["success"] for i in emb], *SOL_STYLE["SA"][:2], "SA"),
                          ([DQ[i]["success"] for i in emb], *SOL_STYLE["QA"][:2], f"QA ({QA_T} µs)")])


# ------------------------------------------------------------ RQ3

def rq3(Q, insts, ids, R, out):
    d = out / "limitations"
    axes = [("max_chain", "max. Chain-Länge des Embeddings", False, 0.15),
            ("variables", "QUBO-Variablen (nach Preprocessing)", True, 0.0),
            ("N", "Gittergröße N (Zellen)", False, 0.0), ("L", "Härte L", False, 0.0)]

    def xval(i, enc, ax):
        if ax == "max_chain":
            return insts[i]["embedding"][enc]["max_chain_length"]
        if ax == "variables":
            return insts[i]["qubo"][enc]["after_preprocessing"]["variables"]
        return insts[i][ax]
    k = 1
    for metric in ("success", "tts"):
        for ax, lab, logx, jit in axes:
            series = []
            for enc in ("cell", "edge"):
                D = Q[f"qa_{enc}"]
                E = [i for i in ids if D[i]["embeddable"]]
                series.append(([xval(i, enc, ax) for i in E],
                               [D[i]["success"] if metric == "success" else D[i]["tts_qpu"] for i in E],
                               [D[i]["n_solved"] for i in E], [D[i]["n_runs"] for i in E],
                               ENC_STYLE[enc][0], ENC_STYLE[enc][1], enc))
            if metric == "success":
                scatter_fit(d / f"{k}_erfolgsrate_vs_{ax}.png",
                            f"RQ3 QA ({QA_T} µs): Erfolgsrate gegen {lab}\n"
                            "Punkte = einbettbare Instanzen, Linie = logistischer Trend, Band = 95 % Bootstrap",
                            lab, "Erfolgsrate (gelöste Runs / Runs)", series, "logit", logx, jit)
            else:
                scatter_fit(d / f"{k}_tts99_vs_{ax}.png",
                            f"RQ3 QA ({QA_T} µs): TTS99 QPU gegen {lab}\n"
                            "Punkte = gelöste Instanzen, Linie = log-linearer Trend, Band = 95 % Bootstrap",
                            lab, "TTS99 QPU [s]", series, "loglin", logx, jit)
            k += 1
    # Tabellen
    write_limits(Q, insts, ids, d)
    for enc in ("cell", "edge"):
        r3 = R["rq3"][enc]
        D = Q[f"qa_{enc}"]
        E = [i for i in ids if D[i]["embeddable"]]
        md = [f"# RQ3 Grenzen von QA ({QA_T} µs), {enc}", "",
              f"{r3['n_embeddable']} einbettbare Instanzen (von {len(ids)}).", "",
              "## Vorhersagekraft der Prädiktoren", "",
              "| Prädiktor | n | Spearman ρ (Erfolg) | p | p (Holm) | logistisch: x bei 50 % | McFadden R² | "
              "AUC (je gelöst) | Spearman ρ (TTS, gelöste) | p |", "|---|---|---|---|---|---|---|---|---|---|"]
        csv = ["praediktor;n;rho_erfolg;p;p_holm;x50;mcfadden_r2;auc;rho_tts;p_tts"]
        preds = dict(r3["predictors"])
        x = [insts[i]["qubo"][enc]["after_preprocessing"]["variables"] for i in E]
        preds["variables"] = dict(spearman_success=spearman(x, [D[i]["success"] for i in E]),
                                  logit=logit_fit(x, [D[i]["n_solved"] for i in E], [D[i]["n_runs"] for i in E]),
                                  auc_ever_solved=auc_lower_is_better(x, [D[i]["n_solved"] > 0 for i in E]))
        names = {"max_chain": "max. Chain-Länge", "physical_qubits": "physikalische Qubits",
                 "variables": "QUBO-Variablen", "N": "Gittergröße N", "L": "Härte L"}
        for name, p in preds.items():
            solved = [i for i in E if finite(D[i]["tts_qpu"])]
            xs = [xval(i, enc, name) if name != "physical_qubits"
                  else insts[i]["embedding"][enc]["physical_qubits"] for i in solved]
            st = spearman(xs, [math.log10(D[i]["tts_qpu"]) for i in solved])
            s, lg = p["spearman_success"], p["logit"]
            ph = s.get("p_holm")
            md.append(f"| {names[name]} | {s['n']} | {fnum(s['rho'], 2)} | {fp(s['p'])} | "
                      f"{fp(ph) if ph is not None else 'nicht vorab'} | {fnum(lg['x50'], 2)} | "
                      f"{fnum(lg['mcfadden_r2'], 2)} | {fnum(p['auc_ever_solved'], 2)} | "
                      f"{fnum(st['rho'], 2)} | {fp(st['p'])} |")
            csv.append(";".join(str(v) for v in (names[name], s["n"], s["rho"], s["p"], ph, lg["x50"],
                                                 lg["mcfadden_r2"], p["auc_ever_solved"], st["rho"], st["p"])))
        md += ["", "AUC = Wahrscheinlichkeit, dass eine nie gelöste Instanz einen größeren Wert hat als eine "
               "gelöste (1 = trennt perfekt). Spearman der TTS nur auf gelösten Instanzen.", "",
               "## Erfolgsrate je max. Chain-Länge", "",
               "| max. Chain | Instanzen | gelöste Runs / Runs | Rate | Wilson-95-%-KI | Instanzen gelöst > 0 |",
               "|---|---|---|---|---|---|"]
        for b in r3["by_max_chain"]:
            md.append(f"| {b['max_chain']} | {b['n_inst']} | {b['solved']} / {b['runs']} | {b['rate']:.3f} | "
                      f"[{b['wilson'][0]:.3f}, {b['wilson'][1]:.3f}] | {b['inst_gt0']} |")
        md += ["", "## Grenzen: größte gelöste Instanz und die Wand dahinter", "",
               "| Achse | größte gelöste (Instanz, Wert) | erste nie gelöste (Instanz, Wert) | "
               "größte einbettbare (Instanz, Wert) |", "|---|---|---|---|"]
        for name, ex in r3["extremes"].items():
            f = lambda t: "–" if not t else f"{t[0]} ({fnum(t[1], 2)})"  # noqa: E731
            md.append(f"| {names.get(name, name)} | {f(ex['largest_solved'])} | {f(ex['first_unsolved'])} | "
                      f"{f(ex['largest_embeddable'])} |")
        (d / "tabellen").mkdir(parents=True, exist_ok=True)
        (d / "tabellen" / f"rq3_{enc}.md").write_text("\n".join(md) + "\n", encoding="utf-8")
        (d / "tabellen" / f"rq3_{enc}_praediktoren.csv").write_text("\n".join(csv) + "\n", encoding="utf-8-sig")


def short(i):
    """7x7_normal_v1 -> 7x7_v1 (Schreibweise der Thesis)."""
    return i.replace("_normal", "")


def limits(Q, insts, ids, enc):
    """Rekorde und Wand wie in der Thesis (Tabelle limitations_records):
    geloest = mindestens ein gueltiger Run (QA, QA_T); Wand = erste nie
    geloeste Instanz mit groesserem Wert als der Rekord; bei 'embeddable' ist
    die Wand die kleinste nicht einbettbare Instanz (nach BQM-Variablen).
    Gleichstaende: Reihenfolge der Instanzen wie analyze.py (N, L, id)."""
    D = Q[f"qa_{enc}"]
    E = [i for i in ids if D[i]["embeddable"]]
    solved = [i for i in E if D[i]["n_solved"] > 0]
    unsolved = [i for i in ids if D[i]["n_solved"] == 0]
    emb = lambda i, k: insts[i]["embedding"][enc][k]  # noqa: E731
    axes = [("Largest grid solved", lambda i: insts[i]["N"], ids, "{} cells"),
            ("Largest max chain solved", lambda i: emb(i, "max_chain_length"), E, "{}"),
            ("Most qubits solved", lambda i: emb(i, "physical_qubits"), E, "{}"),
            ("Largest hardness L solved", lambda i: insts[i]["L"], ids, "{:.2f}")]
    rows = []
    for name, f, pool, fmt_ in axes:
        rec = max(solved, key=f)
        beyond = [i for i in unsolved if i in pool and f(i) > f(rec)]
        wall = min(beyond, key=f) if beyond else None
        rows.append((name, (rec, fmt_.format(f(rec))), (wall, fmt_.format(f(wall))) if wall else None))
    not_emb = [i for i in ids if not D[i]["embeddable"]]
    first_ne = min(not_emb, key=lambda i: insts[i]["qubo"][enc]["after_preprocessing"]["variables"]) \
        if not_emb else None
    for name, k in (("Largest embeddable (qubits)", "physical_qubits"),
                    ("Largest embeddable (max chain)", "max_chain_length")):
        rec = max(E, key=lambda i: emb(i, k))
        rows.append((name, (rec, str(emb(rec, k))), (first_ne, "None") if first_ne else None))
    return rows, len(solved), len(E), len(ids)


def write_limits(Q, insts, ids, d):
    for enc in ("cell", "edge"):
        rows, n_s, n_e, n = limits(Q, insts, ids, enc)
        cell = lambda t: "–" if t is None else f"{short(t[0])} ({t[1]})"  # noqa: E731
        md = [f"# Largest solved / embeddable instances and the wall beyond them ({enc}, QA {QA_T} µs)", "",
              f"{n} instances, {n_e} embeddable, {n_s} solved (at least one valid run out of 10).", "",
              "| Metric | Record (instance, value) | Wall (instance, value) |", "|---|---|---|"]
        md += [f"| {r[0]} | {cell(r[1])} | {cell(r[2])} |" for r in rows]
        md += ["", "Wall = first never-solved instance beyond the record; for 'embeddable' the smallest "
               "instance (by BQM variables) that could not be embedded."]
        tex = [r"\begin{table}[htbp]\centering",
               rf"\caption{{Largest solved/embeddable instances and the wall beyond them ({enc} encoding, "
               rf"QA at {QA_T}\,$\mu$s).}}",
               rf"\label{{tab:limitations_records_{enc}}}", r"\begin{tabular}{l l l}", r"\toprule",
               r"Metric & Record (instance, value) & Wall (instance, value) \\", r"\midrule"]
        tex += [f"{r[0]} & {cell(r[1])} & {cell(r[2])} \\\\".replace("_", r"\_") for r in rows]
        tex += [r"\bottomrule", r"\end{tabular}", r"\end{table}"]
        (d / "tabellen").mkdir(parents=True, exist_ok=True)
        (d / "tabellen" / f"rq3_limits_{enc}.md").write_text("\n".join(md) + "\n", encoding="utf-8")
        (d / "tabellen" / f"rq3_limits_{enc}.tex").write_text("\n".join(tex) + "\n", encoding="utf-8")


# ------------------------------------------------------------ Annealing-Zeit

TIMES = (20, 50, 100, 200, 400)
X_C, X_K = 400 * 1.05, 400 * 1.11   # Lage der Punkte "nach CEGAR" und "Kontrolle" (400 µs)
VIOL_STYLE = [("coverage", "Coverage", "#2ca02c", "s"), ("degree", "Grad", "#9467bd", "o"),
              ("n_cycles", "echte Zyklen", "#d62728", "^")]


def _gm(v):
    return float(10 ** np.mean(np.log10(v))) if len(v) else None


def annealing(T, best, out):
    """annealing_experiment/<enc>/{ohne_cegar,mit_cegar}/: Erfolgsrate, TTS99,
    Verletzungen gesamt und getrennt gegen die Annealing-Zeit (QA, 5 Zeiten).
    mit_cegar: zusaetzlich bei 400 µs die Werte nach den CEGAR-Wiederholungen
    und nach der gleich langen Kontrolle (cycle_static_local, nur 400 µs).
    Rueckgabe: Liste von Pruefungen (name, ok, detail)."""
    ia, runs, it, cr = T["instance_arm"], T["runs"], T["iterations"], T["cycle_runs"]
    base = it[it.branch == "base"].set_index("run_uid")
    checks, summary, d = [], {}, out / "annealing_experiment"
    for enc in ("cell", "edge"):
        arm = f"qa_{enc}"
        a = ia[ia.arm == arm]
        emb = sorted(set(a[a.embeddable.fillna(False)].instance))
        r = runs[(runs.arm == arm) & runs.instance.isin(emb)].copy()
        r = r.join(base[["qpu_access_time_us"]], on="run_uid")   # best_* stehen schon in runs
        r["total"] = r.best_coverage + r.best_degree + r.best_n_cycles
        res = {"base": {}}
        for t in TIMES:
            x = r[r.annealing_time_us == t]
            res["base"][t] = {"success": float(x.groupby("instance").success.mean().mean()),
                              **{k: float(x[f"best_{k}"].mean()) for k, *_ in VIOL_STYLE},
                              "total": float(x.total.mean())}
        # TTS99 ohne CEGAR (vorab festgelegt): t_read-basiert, geom. Mittel auf ueberall loesbaren
        tts = {t: a[a.annealing_time_us == t].set_index("instance").tts99_s for t in TIMES}
        common = [i for i in emb if all(np.isfinite(tts[t][i]) for t in TIMES)]
        for t in TIMES:
            res["base"][t]["tts_read"] = _gm([tts[t][i] for i in common])
        # mit CEGAR bei 400 µs: Runs nach den Wiederholungen (gueltiger Zyklus-Lauf)
        r4 = r[r.annealing_time_us == 400].set_index("run_uid")
        c = cr[(cr.arm == arm) & cr.primary].set_index("run_uid")
        # CEGAR-Varianten nur, wenn der Datensatz QA-Zyklus-Laeufe enthaelt (seit
        # 2026-11-15 nicht: der einzige QA-Lauf nutzte die fruehere Iterationsregel)
        branches = ("cegar", "control") if len(c) else ()
        bb = best[(best.arm == arm)].set_index(["run_uid", "branch"])
        for br in branches:
            x = r4.copy()
            done = c[c.status == "done"]
            ok = done[f"{br}_success"].astype(bool)
            x.loc[ok.index, "success"] = x.loc[ok.index, "success"] | ok
            for k, *_ in VIOL_STYLE:
                v = bb.xs(br, level="branch")[k]
                x.loc[v.index, f"best_{k}"] = v
            x["total"] = x.best_coverage + x.best_degree + x.best_n_cycles
            extra = done[f"{br}_qpu_access_time_us_total"].reindex(x.index).fillna(0)
            x["t_run_s"] = (x.qpu_access_time_us + extra) / 1e6
            res[br] = {"success": float(x.groupby("instance").success.mean().mean()),
                       **{k: float(x[f"best_{k}"].mean()) for k, *_ in VIOL_STYLE},
                       "total": float(x.total.mean()), "runs": x}
            n_add = int(ok.sum())
            checks.append((f"Annealing {enc} {br}: zusaetzlich geloeste Runs bei 400 µs = cycle_runs "
                           f"({n_add})", int(x.success.sum()) == int(r4.success.sum()) + n_add, ""))
        # TTS99 pro Run (mit CEGAR): t_run = QPU-Zeit aller Aufrufe eines Runs
        def run_tts(x):
            g = x.groupby("instance")
            tm, sm = g.t_run_s.mean(), g.success.mean()
            return {i: tts99(tm[i], sm[i]) for i in g.groups}
        base_run = {}
        for t in TIMES:
            x = r[r.annealing_time_us == t].copy()
            x["t_run_s"] = x.qpu_access_time_us / 1e6
            base_run[t] = run_tts(x)
        cegar_run = {br: run_tts(res[br]["runs"]) for br in branches}
        allc = [base_run[t] for t in TIMES] + list(cegar_run.values())
        common_run = [i for i in emb if all(np.isfinite(m[i]) for m in allc)]
        for t in TIMES:
            res["base"][t]["tts_run"] = _gm([base_run[t][i] for i in common_run])
        for br in branches:
            res[br]["tts_run"] = _gm([cegar_run[br][i] for i in common_run])
        # Plots
        for variant in ("ohne_cegar", "mit_cegar") if branches else ("ohne_cegar",):
            dd = d / enc / variant
            dd.mkdir(parents=True, exist_ok=True)
            mit = variant == "mit_cegar"
            col = ENC_STYLE[enc][0]
            def finish(ax, path, title, ylab, logy=False):
                ax.set_xscale("log")
                ax.set_xticks(TIMES)
                ax.set_xticklabels([str(t) for t in TIMES])
                ax.minorticks_off()
                ys = [y for ln in ax.get_lines() for y in ln.get_ydata() if np.isfinite(y)]
                if logy:
                    _log_axis(ax, ys)               # volle Zehnerpotenzen
                elif ys:
                    ax.set_ylim(0, max(ys) * 1.15)  # ab 0: keine optische Uebertreibung
                ax.set_xlim(16, 520)
                ax.set_xlabel("Annealing-Zeit [µs]")
                ax.set_ylabel(ylab)
                ax.set_title(title, fontsize=10)
                ax.grid(alpha=0.3)
                ax.legend(loc="best", frameon=True, framealpha=0.9, fontsize=8)
                ax.figure.tight_layout()
                ax.figure.savefig(path, dpi=150)
                plt.close(ax.figure)
            head = f"QA {enc}{', mit CEGAR bei 400 µs' if mit else ', ohne CEGAR'}"
            fig, ax = plt.subplots(figsize=(6.4, 6.4))
            ax.plot(TIMES, [res["base"][t]["success"] for t in TIMES], "-o", color=col, lw=1.8,
                    label="ohne CEGAR (Iteration 1)")
            if mit:
                ax.plot([X_C], [res["cegar"]["success"]], "*", color="black", ms=13, label="nach CEGAR (400 µs)")
                ax.plot([X_K], [res["control"]["success"]], "P", color="grey", ms=10,
                        label="Kontrolle, gleich viele Iterationen (400 µs)")
            finish(ax, dd / "1_erfolgsrate_vs_annealing_zeit.png",
                   f"{head}: mittlere Erfolgsrate\n{len(emb)} einbettbare Instanzen, je 10 Runs",
                   "mittlere Erfolgsrate (gelöste Runs / Runs)")
            fig, ax = plt.subplots(figsize=(6.4, 6.4))
            key, n_c, lab = (("tts_run", len(common_run), "TTS99 pro Run, QPU [s]") if mit
                             else ("tts_read", len(common), "TTS99 QPU [s] (pro Read, vorab festgelegt)"))
            ax.plot(TIMES, [res["base"][t][key] for t in TIMES], "-o", color=col, lw=1.8,
                    label="ohne CEGAR (Iteration 1)")
            if mit and res["cegar"]["tts_run"]:
                ax.plot([X_C], [res["cegar"]["tts_run"]], "*", color="black", ms=13, label="nach CEGAR (400 µs)")
                ax.plot([X_K], [res["control"]["tts_run"]], "P", color="grey", ms=10,
                        label="Kontrolle (400 µs)")
            finish(ax, dd / "2_tts99_vs_annealing_zeit.png",
                   f"{head}: TTS99, geometrisches Mittel\nüber {n_c} Instanzen, die überall gelöst werden",
                   lab, logy=True)
            fig, ax = plt.subplots(figsize=(6.4, 6.4))
            ax.plot(TIMES, [res["base"][t]["total"] for t in TIMES], "-o", color=col, lw=1.8,
                    label="ohne CEGAR (Iteration 1)")
            if mit:
                ax.plot([X_C], [res["cegar"]["total"]], "*", color="black", ms=13, label="nach CEGAR (400 µs)")
                ax.plot([X_K], [res["control"]["total"]], "P", color="grey", ms=10, label="Kontrolle (400 µs)")
            finish(ax, dd / "3_verletzungen_gesamt_vs_annealing_zeit.png",
                   f"{head}: mittlere Verletzungen pro Run (gesamt)\nbester Read: Coverage + Grad + echte Zyklen",
                   "mittlere Verletzungen im besten Read pro Run")
            fig, ax = plt.subplots(figsize=(6.4, 6.4))
            for k, lab_k, ck, mk in VIOL_STYLE:
                ax.plot(TIMES, [res["base"][t][k] for t in TIMES], "-" + mk, color=ck, lw=1.8, label=lab_k)
                if mit:
                    ax.plot([X_C], [res["cegar"][k]], "*", color=ck, ms=13, mec="black")
                    ax.plot([X_K], [res["control"][k]], "P", color=ck, ms=10, mec="black")
            if mit:
                ax.plot([], [], "*", color="white", mec="black", ms=11, label="nach CEGAR (400 µs)")
                ax.plot([], [], "P", color="white", mec="black", ms=9, label="Kontrolle (400 µs)")
            finish(ax, dd / "4_verletzungen_getrennt_vs_annealing_zeit.png",
                   f"{head}: mittlere Verletzungen pro Run, getrennt\nbester Read jedes Runs",
                   "mittlere Verletzungen im besten Read pro Run")
        res["common"], res["common_run"], res["emb"] = len(common), len(common_run), len(emb)
        for br in branches:
            res[br].pop("runs")
        md = [f"# Annealing-Zeit, QA {enc} ({len(emb)} einbettbare Instanzen)", "",
              "| Zeit [µs] | Erfolgsrate | TTS99 pro Read (n = %d) [s] | TTS99 pro Run (n = %d) [s] | "
              "Coverage | Grad | echte Zyklen | gesamt |" % (len(common), len(common_run)),
              "|---|---|---|---|---|---|---|---|"]
        for t in TIMES:
            b = res["base"][t]
            md.append(f"| {t} | {b['success']:.3f} | {fnum(b['tts_read'])} | {fnum(b['tts_run'])} | "
                      f"{b['coverage']:.2f} | {b['degree']:.2f} | {b['n_cycles']:.2f} | {b['total']:.2f} |")
        for br, lab_b in (("cegar", "400, nach CEGAR"), ("control", "400, Kontrolle")):
            if br not in branches:
                continue
            b = res[br]
            md.append(f"| {lab_b} | {b['success']:.3f} | – | {fnum(b['tts_run'])} | {b['coverage']:.2f} | "
                      f"{b['degree']:.2f} | {b['n_cycles']:.2f} | {b['total']:.2f} |")
        md += ["", "Erfolgsrate und Verletzungen: Mittel über die einbettbaren Instanzen bzw. Runs; "
               "Verletzungen im besten Read jedes Runs (neue Definition). TTS99 pro Read: vorab festgelegte "
               "Definition (t_read = QPU-Zeit/1000), geometrisches Mittel über die bei allen 5 Zeiten "
               "gelösten Instanzen. TTS99 pro Run: QPU-Zeit aller Aufrufe eines Runs (mit CEGAR inkl. "
               "Zusatziterationen), Erfolg = gelöste Runs, geometrisches Mittel über die überall gelösten "
               "Instanzen."
               + (" CEGAR und Kontrolle nur bei 400 µs (cycle_static_local)." if branches else
                  " Ohne CEGAR-Zeilen: der Datensatz enthaelt keine QA-Zyklus-Laeufe.")]
        (d / "tabellen").mkdir(parents=True, exist_ok=True)
        (d / "tabellen" / f"annealing_{enc}.md").write_text("\n".join(md) + "\n", encoding="utf-8")
        summary[enc] = {"common": len(common),
                        "tts_read": {t: res["base"][t]["tts_read"] for t in TIMES},
                        "success_all": {t: float(a[a.annealing_time_us == t].success_rate.mean())
                                        for t in TIMES}}
    return checks, summary


# ------------------------------------------------------------ Preprocessing

def preprocessing(T, insts, ids, out):
    d = out / "preprocessing"
    ia = T["instance_arm"]
    a = ia[ia.arm.isin(["sa_cell", "sa_edge"])]
    curves, rows = [], []
    for enc in ("cell", "edge"):
        x = a[a.encoding == enc].set_index("instance").loc[ids]
        for k, lab in (("variables", "QUBO-Variablen"), ("logical", "logische Variablen"),
                       ("aux", "Hilfsvariablen"), ("quadratic_terms", "quadratische Terme")):
            b, f = x[f"qubo_before_{k}"].astype(float), x[f"qubo_after_{k}"].astype(float)
            w = wilcoxon(list(f), list(b))
            rows.append(row(f"{enc}: {lab}", float(b.mean()), float(f.mean()), w["p"], None, False, nd=1))
        rows.append(row(f"{enc}: Variablen-Reduktion [%]", None, float(x.qubo_variable_reduction_pct.mean()),
                        None, None, False, "–", nd=1))
        curves += [(list(x.qubo_before_variables), ENC_STYLE[enc][0], "x", f"{enc} ohne Preprocessing"),
                   (list(x.qubo_after_variables), ENC_STYLE[enc][0], ENC_STYLE[enc][1],
                    f"{enc} mit Preprocessing")]
    inst = T["instances"].set_index("instance").loc[ids]
    for k, lab in (("pairs_full", "(Zelle, Farbe)-Paare vorher"), ("pairs_after_endpoint", "nach Endpunkt-Filter"),
                   ("pairs_after_manhattan", "nach Manhattan-Filter"), ("pairs_after_degree", "nach Grad-Filter")):
        rows.append(row(lab, None, float(inst[f"preprocessing_{k}"].mean()), None, None, False, "–", nd=1))
    write_table(d / "tabellen" / "preprocessing", f"Effekt des Preprocessings auf die QUBO-Größe, {len(ids)} Instanzen",
                "ohne", "mit", rows,
                "Mittelwerte über alle Instanzen; Wilcoxon gepaart ohne gegen mit. Nur der Effekt auf die "
                "Größe ist messbar: alle Runs liefen mit Preprocessing, der Effekt auf Erfolg und TTS "
                "lässt sich mit diesen Daten nicht zeigen.")
    cactus(d / "qubo_variablen.png", "QUBO-Variablen ohne und mit Preprocessing",
           f"{len(ids)} Instanzen; Kreuze = ohne, Linien mit Punkten = mit Preprocessing",
           "QUBO-Variablen", curves, log=True)

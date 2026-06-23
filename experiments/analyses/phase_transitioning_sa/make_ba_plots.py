"""BA-Plots + Preprocessing-Tabelle fuer Color Density Scaling (phase_transitioning_sa).

Zwei quadratische Plots (minimale englische Achsenbeschriftung, kein Titel),
jeweils mit/ohne Preprocessing ueberlagert -> zeigen Farben-Trend UND
Preprocessing-Effekt:
  1 cds_tts_vs_colors.png      - TTS_99 (wall, log) vs number of colors
  2 cds_success_vs_colors.png  - success rate vs number of colors

Speichert direkt nach bachelor_thesis/.../pictures/. Druckt zusaetzlich die
LaTeX-Vergleichstabelle (mit vs ohne Preprocessing) ins Terminal.
"""
import json
import statistics
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parent.parent.parent.parent
PICTURES = (ROOT.parent / "bachelor_thesis" / "mdsg_latex_10062012" /
            "text" / "pictures")
RUN_FILTER = "2026-06-23_18-36-43"     # mit Preprocessing
RUN_NOFILTER = "2026-06-23_18-49-27"   # ohne Preprocessing
C_F, C_N = "#4c72b0", "#dd8452"        # blau = mit, orange = ohne
FIG, DPI = (5.0, 5.0), 160


def load(ts):
    d = json.loads((ROOT / "results" / "phase_transitioning_sa" / ts /
                    "comparison.json").read_text(encoding="utf-8"))
    cur = d["per_encoding"]["edge"]["6x6"]["curve_by_color"]
    rows = []
    for c in cur:
        raw = c["raw"]
        tts = [r["tts_99_wall"] for r in raw if r["tts_99_wall"] is not None]
        vars_ = [r.get("vars_after_fixing") for r in raw
                 if r.get("vars_after_fixing") is not None]
        pgs = [r["p_gs_read"] for r in raw if r.get("p_gs_read") is not None]
        rows.append({
            "colors": c["num_colors"], "n_solved": c["n_solved"],
            "n": c["n_instances"],
            "success": statistics.mean(r["success_rate"] for r in raw),
            "tts": statistics.mean(tts) if tts else None,
            "vars": statistics.mean(vars_) if vars_ else None,
            "pgs": statistics.mean(pgs) if pgs else None,
        })
    return rows


def plot_tts(f, n, out):
    fig, ax = plt.subplots(figsize=FIG)
    for rows, c, lab in ((f, C_F, "with preprocessing"),
                         (n, C_N, "without preprocessing")):
        pts = [(r["colors"], r["tts"]) for r in rows if r["tts"]]
        ax.plot([p[0] for p in pts], [p[1] for p in pts], "-o", color=c,
                ms=6, mec="black", mew=0.5, lw=2, label=lab)
    ax.set_yscale("log")
    ax.set_xlabel("number of colors (terminal pairs)")
    ax.set_ylabel(r"TTS$_{99}$ (wall-clock) [s]")
    ax.set_xticks([r["colors"] for r in f])
    ax.legend(loc="upper right", frameon=True, fontsize=9)
    ax.grid(True, which="both", alpha=0.3)
    fig.tight_layout()
    fig.savefig(out, dpi=DPI)
    plt.close(fig)


def plot_success(f, n, out):
    fig, ax = plt.subplots(figsize=FIG)
    for rows, c, lab in ((f, C_F, "with preprocessing"),
                         (n, C_N, "without preprocessing")):
        ax.plot([r["colors"] for r in rows], [r["success"] for r in rows],
                "-o", color=c, ms=6, mec="black", mew=0.5, lw=2, label=lab)
    ax.set_ylim(-0.05, 1.05)
    ax.set_xlabel("number of colors (terminal pairs)")
    ax.set_ylabel("success rate")
    ax.set_xticks([r["colors"] for r in f])
    ax.legend(loc="lower right", frameon=True, fontsize=9)
    ax.grid(True, alpha=0.3)
    fig.tight_layout()
    fig.savefig(out, dpi=DPI)
    plt.close(fig)


def plot_var_reduction(f, n, out):
    """Variablen-Reduktion durch Preprocessing [%] vs Farbzahl (rauschfrei,
    der robuste Befund: Nutzen waechst mit der Farbzahl)."""
    fmap = {r["colors"]: r for r in f}
    nmap = {r["colors"]: r for r in n}
    cols = sorted(c for c in fmap if fmap[c]["vars"] and nmap[c]["vars"])
    red = [100 * (nmap[c]["vars"] - fmap[c]["vars"]) / nmap[c]["vars"]
           for c in cols]
    fig, ax = plt.subplots(figsize=FIG)
    ax.plot(cols, red, "-o", color=C_F, ms=6, mec="black", mew=0.5, lw=2)
    ax.set_xlabel("number of colors (terminal pairs)")
    ax.set_ylabel("variable reduction by preprocessing [%]")
    ax.set_xticks(cols)
    ax.set_ylim(bottom=0)
    ax.grid(True, alpha=0.3)
    fig.tight_layout()
    fig.savefig(out, dpi=DPI)
    plt.close(fig)


def plot_pgs(f, n, out):
    """read-level Grundzustands-Wahrscheinlichkeit p_gs vs Farbzahl
    (CPU-unabhaengig, monoton), mit/ohne Preprocessing."""
    fig, ax = plt.subplots(figsize=FIG)
    for rows, c, lab in ((f, C_F, "with preprocessing"),
                         (n, C_N, "without preprocessing")):
        pts = [(r["colors"], r["pgs"]) for r in rows if r["pgs"] is not None]
        ax.plot([p[0] for p in pts], [p[1] for p in pts], "-o", color=c,
                ms=6, mec="black", mew=0.5, lw=2, label=lab)
    ax.set_ylim(-0.05, 1.05)
    ax.set_xlabel("number of colors (terminal pairs)")
    ax.set_ylabel(r"ground-state probability $p_\mathrm{gs}$ (read-level)")
    ax.set_xticks([r["colors"] for r in f])
    ax.legend(loc="upper left", frameon=True, fontsize=9)
    ax.grid(True, alpha=0.3)
    fig.tight_layout()
    fig.savefig(out, dpi=DPI)
    plt.close(fig)


def latex_table(f, n):
    fmap = {r["colors"]: r for r in f}
    nmap = {r["colors"]: r for r in n}
    L = [
        r"% Preprocessing effect on Color Density Scaling (6x6, edge, SA).",
        r"% Preamble: \usepackage{booktabs}",
        r"\begin{table}[t]\centering",
        r"\begin{tabular}{r rrr rr}",
        r"\toprule",
        r" & \multicolumn{3}{c}{variables} "
        r"& \multicolumn{2}{c}{$p_\mathrm{gs}$ (read-level)} \\",
        r"\cmidrule(lr){2-4}\cmidrule(lr){5-6}",
        r"colors & with & without & reduction & with & without \\",
        r"\midrule",
    ]

    def cell(v, fmt):
        return "--" if v is None else fmt % v
    for col in sorted(fmap):
        a, b = fmap[col], nmap[col]
        red = ("--" if not (a["vars"] and b["vars"])
               else f"{100*(b['vars']-a['vars'])/b['vars']:.0f}\\%")
        L.append(
            f"  {col} & {cell(a['vars'],'%.0f')} & {cell(b['vars'],'%.0f')} & "
            f"{red} & {cell(a['pgs'],'%.2f')} & {cell(b['pgs'],'%.2f')} \\\\")
    L += [
        r"\bottomrule",
        r"\end{tabular}",
        r"\caption{Effect of preprocessing on the $6\times6$ Color Density "
        r"Scaling experiment (edge encoding, SA). For each number of colors the "
        r"table reports the number of logical variables after endpoint fixing "
        r"(with and without the preprocessing filter, and the resulting "
        r"reduction) and the read-level ground-state probability "
        r"$p_\mathrm{gs}$. Both the variable reduction and $p_\mathrm{gs}$ grow "
        r"with the number of colors.}",
        r"\label{tab:color_density_preprocessing}",
        r"\end{table}",
    ]
    return "\n".join(L)


def main():
    f, n = load(RUN_FILTER), load(RUN_NOFILTER)
    plot_var_reduction(f, n, PICTURES / "cds_varreduction_vs_colors.png")
    plot_pgs(f, n, PICTURES / "cds_pgs_vs_colors.png")
    print(f"2 Plots -> {PICTURES}")
    print("  cds_varreduction_vs_colors.png, cds_pgs_vs_colors.png\n")
    print(latex_table(f, n))


if __name__ == "__main__":
    main()

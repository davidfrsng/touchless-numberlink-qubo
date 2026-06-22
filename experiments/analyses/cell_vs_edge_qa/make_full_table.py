"""make_full_table - VOLLSTAENDIGE LaTeX-Tabelle cell vs edge, ALLE Metriken.

Pro Instanz zwei Zeilen (cell, edge), Encoding links. Alle Aggregat- + Embedding-
Metriken als Spalten. longtable (landscape, \\tiny). Schreibt .tex + druckt stdout.

Aufruf: python make_full_table.py [results/cell_vs_edge_qa/merged_54plus12]
"""
import sys
import glob
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent.parent
TEXT_DIR = ROOT.parent / "bachelor_thesis" / "mdsg_latex_10062012" / "text"


def disp(n, per):
    if "x" in n.split("_")[0]:
        return n
    i = per.get("instance", {})
    w, h = i.get("grid_width"), i.get("grid_height")
    return f"{w}x{h}_{n}" if w and h else n


def g(b, *p):
    c = b
    for k in p:
        if not isinstance(c, dict):
            return None
        c = c.get(k)
    return c


def num(v, fmt, scale=1.0):
    if v is None:
        return "--"
    return fmt % (v * scale)


# (Header, getter, Formatter) - "ALLE" per-Instanz-Metriken
COLS = [
    ("SR[\\%]", lambda b: g(b, "aggregate", "success_rate"), lambda v: num(v, "%.0f", 100)),
    ("$E_\\text{best}$", lambda b: g(b, "aggregate", "best_energy"), lambda v: num(v, "%.0f")),
    ("$E_\\text{mean}$", lambda b: g(b, "aggregate", "mean_energy"), lambda v: num(v, "%.1f")),
    ("$E_\\text{min}$", lambda b: g(b, "aggregate", "theoretical_min_energy"), lambda v: num(v, "%.0f")),
    ("gap", lambda b: g(b, "aggregate", "energy_gap_to_min"), lambda v: num(v, "%.0f")),
    ("approx", lambda b: g(b, "aggregate", "approximation_ratio_best"), lambda v: num(v, "%.3f")),
    ("$p_\\text{gs}^\\text{run}$", lambda b: g(b, "aggregate", "ground_state_probability_run_level"), lambda v: num(v, "%.2f")),
    ("$p_\\text{gs}^\\text{read}$", lambda b: g(b, "aggregate", "ground_state_probability_read_level"), lambda v: num(v, "%.3f")),
    ("resid", lambda b: g(b, "aggregate", "residual_energy_normalized"), lambda v: num(v, "%.3f")),
    ("TTS$_w$[s]", lambda b: g(b, "aggregate", "tts_99_to_solution_wall_seconds"), lambda v: num(v, "%.2g")),
    ("TTS$_q$[s]", lambda b: g(b, "aggregate", "tts_99_to_solution_qpu_seconds"), lambda v: num(v, "%.2g")),
    ("QPU[ms]", lambda b: g(b, "aggregate", "mean_qpu_seconds"), lambda v: num(v, "%.0f", 1000)),
    ("wall[s]", lambda b: g(b, "aggregate", "mean_wall_seconds"), lambda v: num(v, "%.2f")),
    ("cbf[\\%]", lambda b: g(b, "aggregate", "mean_chain_break_fraction_max"), lambda v: num(v, "%.2f", 100)),
    ("mc", lambda b: g(b, "embedding", "max_chain_length"), lambda v: num(v, "%d")),
    ("$\\bar{c}$", lambda b: g(b, "embedding", "mean_chain_length"), lambda v: num(v, "%.2f")),
    ("Q", lambda b: g(b, "embedding", "physical_qubits"), lambda v: num(v, "%d")),
    ("vars", lambda b: g(b, "qubo", "num_variables_after_fixing"), lambda v: num(v, "%d")),
    ("quad", lambda b: g(b, "qubo", "num_quadratic_after_fixing"), lambda v: num(v, "%d")),
]


def main():
    run = (Path(sys.argv[1]) if len(sys.argv) > 1
           else Path(sorted(glob.glob(str(ROOT / "results" / "cell_vs_edge_qa"
                                          / "*")))[-1]))
    d = json.loads((run / "summary.json").read_text(encoding="utf-8"))
    res = d["results"]
    encs = d.get("metadata", {}).get("encodings", ["cell", "edge"])

    rows = []
    for n, per in res.items():
        name = disp(n, per).replace("_", r"\_")
        mc = (g(per.get("cell", {}), "embedding", "max_chain_length") or 0)
        rows.append((mc, name, per))
    rows.sort(key=lambda t: (t[0], t[1]))

    ncol = 2 + len(COLS)
    colspec = "ll" + "r" * len(COLS)
    head = "Instance & Enc & " + " & ".join(c[0] for c in COLS) + r" \\"
    L = [
        r"% VOLLSTAENDIGE cell-vs-edge-Tabelle (alle Metriken).",
        r"% Praeambel: \usepackage{longtable,booktabs,pdflscape}",
        r"\begin{landscape}\tiny",
        rf"\begin{{longtable}}{{{colspec}}}",
        r"\caption{}\label{tab:cell_vs_edge_allmetrics}\\",
        r"\toprule", head, r"\midrule", r"\endfirsthead",
        r"\toprule", head, r"\midrule", r"\endhead",
        rf"\midrule \multicolumn{{{ncol}}}{{r}}{{\footnotesize Fortsetzung folgt}}\\",
        r"\endfoot", r"\bottomrule", r"\endlastfoot",
    ]
    for _mc, name, per in rows:
        for j, e in enumerate(encs):
            b = per.get(e, {})
            cells = " & ".join(f(get(b)) for _h, get, f in COLS)
            label = name if j == 0 else ""
            L.append(f"{label} & {e} & {cells} " + r"\\")
        L.append(r"\addlinespace[1pt]")
    L.append(r"\end{longtable}\end{landscape}")
    tex = "\n".join(L)

    # bewusst KEIN File-Write (Nutzerwunsch: nur Terminal-Ausgabe).
    print(tex)
    print(f"\n% -> {len(rows)} Instanzen x {len(encs)} Encodings, "
          f"{len(COLS)} Metriken (nur stdout, keine Datei)", file=sys.stderr)


if __name__ == "__main__":
    main()

"""make_results_table - vollstaendige LaTeX-Ergebnistabelle (cell vs edge, alle Instanzen).

Liest results/cell_vs_edge_qa/<lauf>/summary.json und schreibt eine longtable
(booktabs) mit je 4 Metriken pro Encoding: success rate, TTS_99(QPU), max_chain,
phys. Qubits. Sortiert nach Haerte (mittlere max_chain). Schreibt .tex in den
Thesis-text-Ordner UND gibt den Code auf stdout aus.

Aufruf: python make_results_table.py [results/cell_vs_edge_qa/merged_54plus12]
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


def g(blk, *p):
    c = blk
    for k in p:
        if not isinstance(c, dict):
            return None
        c = c.get(k)
    return c


def fmt_tts(t):
    if t is None:
        return "--"
    if t >= 100:
        return f"{t:.0f}"
    return f"{t:.2g}"


def fmt_sr(s):
    return f"{s * 100:.0f}" if s is not None else "--"


def main():
    run = (Path(sys.argv[1]) if len(sys.argv) > 1
           else Path(sorted(glob.glob(str(ROOT / "results" / "cell_vs_edge_qa"
                                          / "*")))[-1]))
    d = json.loads((run / "summary.json").read_text(encoding="utf-8"))
    res = d["results"]

    rows = []
    for n, per in res.items():
        i = per["instance"]
        r = {"name": disp(n, per).replace("_", r"\_"),
             "size": f"{i['grid_width']}x{i['grid_height']}",
             "k": i["num_colors"]}
        for e in ("cell", "edge"):
            b = per.get(e, {})
            r[e] = {"sr": g(b, "aggregate", "success_rate"),
                    "tts": g(b, "aggregate", "tts_99_to_solution_qpu_seconds"),
                    "mc": g(b, "embedding", "max_chain_length"),
                    "q": g(b, "embedding", "physical_qubits")}
        mcs = [r["cell"]["mc"] or 0, r["edge"]["mc"] or 0]
        r["_sort"] = sum(mcs) / 2
        rows.append(r)
    rows.sort(key=lambda r: (r["_sort"], r["name"]))

    hdr = (r"Instance & Size & $k$ & SR[\%] & TTS[s] & mc & Q & "
           r"SR[\%] & TTS[s] & mc & Q \\")
    grp = (r" & & & \multicolumn{4}{c}{cell} & \multicolumn{4}{c}{edge} \\"
           "\n" r"\cmidrule(lr){4-7}\cmidrule(lr){8-11}")
    L = [
        r"% Auto-generiert aus cell_vs_edge_qa (66 Instanzen).",
        r"% Praeambel: \usepackage{longtable,booktabs}",
        r"\begin{longtable}{llc rrrr rrrr}",
        r"\caption{}\label{tab:cell_vs_edge_full}\\",
        r"\toprule", grp, hdr, r"\midrule", r"\endfirsthead",
        r"\toprule", grp, hdr, r"\midrule", r"\endhead",
        r"\midrule \multicolumn{11}{r}{\footnotesize Fortsetzung folgt}\\",
        r"\endfoot",
        r"\bottomrule", r"\endlastfoot",
    ]
    for r in rows:
        c, e = r["cell"], r["edge"]
        L.append(
            f"{r['name']} & {r['size']} & {r['k']} & "
            f"{fmt_sr(c['sr'])} & {fmt_tts(c['tts'])} & {c['mc']} & {c['q']} & "
            f"{fmt_sr(e['sr'])} & {fmt_tts(e['tts'])} & {e['mc']} & {e['q']} \\\\")
    L.append(r"\end{longtable}")
    tex = "\n".join(L)

    out = TEXT_DIR / "results_cell_vs_edge_full.tex"
    out.write_text(tex, encoding="utf-8")
    print(tex)
    print(f"\n% -> geschrieben: {out}  ({len(rows)} Instanzen)", file=sys.stderr)


if __name__ == "__main__":
    main()

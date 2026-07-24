"""make_nocegar_table - LaTeX-Tabellen zur Wirkung des CEGAR-Zyklus-Handlings.

Erzeugt aus DEMSELBEN Lauf wie make_summary_table.py zwei Tabellen:

  (1) tab:cell_vs_edge_nocegar  - cell vs edge, ausgewertet NUR auf der ersten
      CEGAR-Iteration. Diese Iteration sampelt das Basis-QUBO, bevor ein einziger
      No-Good-Term hinzugefuegt wurde, und ist damit identisch zu einem Lauf ohne
      Zyklus-Handling (gleiche Instanzen, Embeddings und Seeds). Ein Run zaehlt
      hier nur dann als geloest, wenn bereits sein erstes Sample vom Verifier
      akzeptiert wird (valid UND cycle_iterations == 1).

  (2) tab:cegar_per_sample      - Anteil der Anneal-Calls, die eine gueltige
      Loesung liefern, mit und ohne Zyklus-Handling. Die Einheit ist bewusst der
      einzelne QPU-Call, nicht der Run, weil ein Run unter CEGAR bis zu
      cycle_max_iter Samples verbraucht und ein Run ohne CEGAR genau eines.

Beides ist rein klassisch aus summary.json rekonstruiert (0 QPU).

Aufruf: python make_nocegar_table.py [results/cell_vs_edge_qa/merged_54plus12]
(nur stdout, keine Datei)
"""
import sys
import glob
import json
import math
import statistics as st
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent

TTS_CONFIDENCE = 0.99


def g(b, *p):
    c = b
    for k in p:
        if not isinstance(c, dict):
            return None
        c = c.get(k)
    return c


def first_iter_success(block):
    """Erfolgsrate OHNE Zyklus-Handling: Anteil der Runs, deren ERSTES Sample
    schon gueltig war. cycle_iterations == 1 heisst, dass die CEGAR-Schleife nach
    dem ersten Sample abgebrochen hat, also nie ein No-Good gesetzt wurde."""
    runs = block.get("per_run") or []
    if not runs:
        return None
    return sum(1 for r in runs
               if r.get("valid") and r.get("cycle_iterations") == 1) / len(runs)


def qpu_per_call(block):
    """Mittlere QPU-Zeit eines einzelnen Anneal-Calls [s]. qpu_access_us eines
    Runs summiert ueber alle seine CEGAR-Iterationen, deshalb wird durch die
    Gesamtzahl der Iterationen geteilt und nicht durch die Zahl der Runs."""
    runs = block.get("per_run") or []
    calls = sum(r.get("cycle_iterations") or 1 for r in runs)
    if not calls:
        return None
    return sum(r.get("qpu_access_us") or 0 for r in runs) / calls / 1e6


def tts99(t_run, p_succ):
    """TTS_99 wie eq:tts. Bei p = 1 faellt die Formel auf einen Run zusammen,
    bei p = 0 ist sie undefiniert."""
    if not t_run or p_succ is None or p_succ <= 0:
        return None
    if p_succ >= 0.999:
        return t_run
    return t_run * math.log(1 - TTS_CONFIDENCE) / math.log(1 - p_succ)


def main():
    run = (Path(sys.argv[1]) if len(sys.argv) > 1
           else Path(sorted(glob.glob(str(ROOT / "results" / "cell_vs_edge_qa"
                                          / "*")))[-1]))
    d = json.loads((run / "summary.json").read_text(encoding="utf-8"))
    res = d["results"]
    encs = d.get("metadata", {}).get("encodings", ["cell", "edge"])

    from scipy.stats import wilcoxon, binomtest

    # Pro Instanz und Encoding die drei Groessen, die die Tabelle braucht.
    per_inst = {}
    for name, per in res.items():
        if any(not per.get(e) or per[e].get("embedding_failed") for e in encs):
            continue
        per_inst[name] = {
            e: {
                "success": first_iter_success(per[e]),
                "t_call": qpu_per_call(per[e]),
                "resid": g(per[e], "aggregate", "residual_energy_normalized"),
            }
            for e in encs
        }
        for e in encs:
            v = per_inst[name][e]
            v["tts"] = tts99(v["t_call"], v["success"])

    n = len(per_inst)

    def col(e, key):
        return [v[e][key] for v in per_inst.values() if v[e][key] is not None]

    def paired(key, both_solved=False):
        a, b = [], []
        for v in per_inst.values():
            if both_solved and not (v["cell"]["success"] and v["edge"]["success"]):
                continue
            if v["cell"][key] is None or v["edge"][key] is None:
                continue
            a.append(v["cell"][key])
            b.append(v["edge"][key])
        if not a or all(x == y for x, y in zip(a, b)):
            return None, len(a)
        try:
            return float(wilcoxon(a, b, alternative="two-sided")[1]), len(a)
        except Exception:
            return None, len(a)

    def mcnemar(thr):
        b = c = 0  # b: nur cell geloest, c: nur edge geloest
        for v in per_inst.values():
            sc = (v["cell"]["success"] or 0) >= thr
            se = (v["edge"]["success"] or 0) >= thr
            b += sc and not se
            c += se and not sc
        if b + c == 0:
            return 1.0
        return float(binomtest(b, b + c, 0.5, alternative="two-sided").pvalue)

    def stars(p):
        if p is None:
            return "--"
        s = ("$<$0.001" if p < 1e-3 else f"{p:.3f}")
        mark = ("\\textsuperscript{***}" if p < 1e-3 else
                "\\textsuperscript{**}" if p < 1e-2 else
                "\\textsuperscript{*}" if p < 5e-2 else "\\,n.s.")
        return s + mark

    def solved_count(e, thr):
        return sum(1 for v in per_inst.values()
                   if (v[e]["success"] or 0) >= thr)

    # ---------------- Tabelle 1: cell vs edge ohne CEGAR ----------------
    n_both = sum(1 for v in per_inst.values()
                 if v["cell"]["success"] and v["edge"]["success"])
    p_tts, _ = paired("tts", both_solved=True)

    ROWS = [
        ("mean QPU time per anneal call [s]",
         lambda e: st.mean(col(e, "t_call")), "%.3f",
         paired("t_call")[0], None),
        ("\\# instances solved ($>$0\\%)",
         lambda e: solved_count(e, 1e-9), "%d", mcnemar(1e-9), "high"),
        ("\\# instances solved ($\\geq$50\\%)",
         lambda e: solved_count(e, 0.5), "%d", mcnemar(0.5), "high"),
        ("\\# instances solved (100\\%)",
         lambda e: solved_count(e, 0.999), "%d", mcnemar(0.999), "high"),
        (f"mean success rate [\\%] (all {n})",
         lambda e: 100 * st.mean(col(e, "success")), "%.1f",
         paired("success")[0], "high"),
        (f"median TTS$_{{99}}$ qpu (solved by both, $n{{=}}{n_both}$) [s]",
         lambda e: st.median([v[e]["tts"] for v in per_inst.values()
                              if v["cell"]["tts"] and v["edge"]["tts"]]),
         "%.3f", p_tts, "low"),
        ("mean residual energy",
         lambda e: st.mean(col(e, "resid")), "%.3f",
         paired("resid")[0], "low"),
    ]

    def winner(cv, ev, direction):
        if direction is None or cv is None or ev is None or cv == ev:
            return None
        if direction == "high":
            return "cell" if cv > ev else "edge"
        return "cell" if cv < ev else "edge"

    L = [
        r"% cell vs edge, ausgewertet nur auf der ersten CEGAR-Iteration",
        r"% (Basis-QUBO ohne No-Good-Term = Lauf ohne Zyklus-Handling).",
        r"% p: gepaarter Wilcoxon signed-rank, Zaehlzeilen exakter McNemar.",
        r"% Praeambel: \usepackage{booktabs}",
        r"\begin{table}[t]\centering",
        rf"% N = {n} Instanzen",
        r"\begin{tabular}{l rr r}",
        r"\toprule",
        r"Metric & cell & edge & $p$ \\",
        r"\midrule",
    ]
    for lab, getter, f, pval, direction in ROWS:
        cv, ev = getter("cell"), getter("edge")
        cs_, es_ = f % cv, f % ev
        w = winner(cv, ev, direction) if (pval is not None and pval < 0.05) else None
        if w == "cell":
            cs_ = r"\textbf{" + cs_ + "}"
        elif w == "edge":
            es_ = r"\textbf{" + es_ + "}"
        L.append(f"{lab} & {cs_} & {es_} & {stars(pval)} " + r"\\")
    L += [
        r"\bottomrule", r"\end{tabular}",
        rf"\caption{{Cell vs.\ edge over all $N{{=}}{n}$ instances, restricted to "
        r"the first CEGAR iteration, evaluated on the base QUBO without adding "
        r"the CEGAR constraint.}",
        r"\label{tab:cell_vs_edge_nocegar}", r"\end{table}",
    ]

    # ------------- Tabelle 2: gueltige Loesungen je Anneal-Call -------------
    L += ["", r"% Anteil der Anneal-Calls mit gueltiger Loesung, mit/ohne CEGAR.",
          r"\begin{table}[htbp]\centering",
          r"\begin{tabular}{l rr}",
          r"\toprule",
          r"Encoding & with CEGAR & without CEGAR \\",
          r"\midrule"]
    stats = {}
    for e in encs:
        runs = [r for name in per_inst
                for r in (res[name][e].get("per_run") or [])]
        calls = sum(r.get("cycle_iterations") or 1 for r in runs)
        valid = sum(1 for r in runs if r.get("valid"))
        valid1 = sum(1 for r in runs
                     if r.get("valid") and r.get("cycle_iterations") == 1)
        stats[e] = (valid, calls, valid1, len(runs))
        L.append(f"{e} & ${valid}/{calls} = {100 * valid / calls:.1f}\\%$ "
                 f"& ${valid1}/{len(runs)} = {100 * valid1 / len(runs):.1f}\\%$ "
                 + r"\\")
    L += [r"\bottomrule", r"\end{tabular}",
          r"\caption{Fraction of anneal calls that return a valid solution, with "
          r"and without cycle handling.}",
          r"\label{tab:cegar_per_sample}", r"\end{table}"]
    print("\n".join(L))

    # Kennzahlen, die im Fliesstext stehen, aber in keiner Tabelle auftauchen.
    print("\n% --- Werte fuer den Fliesstext ---")
    for e in encs:
        runs = [r for name in per_inst
                for r in (res[name][e].get("per_run") or [])]
        it = st.mean(r.get("cycle_iterations") or 1 for r in runs)
        print(f"% {e}: {it:.2f} Samples pro Run unter CEGAR")


if __name__ == "__main__":
    main()

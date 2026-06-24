"""Kompakte SA-vs-QA-Zusammenfassungstabelle (LaTeX) aus einer sa_vs_qa-summary.

Gepaarte Tests ueber die Instanzen:
  - "solved"-Zaehlzeilen (binaer)   -> McNemar (exakt, binomtest)
  - kontinuierliche Metriken        -> Wilcoxon signed-rank (zweiseitig)
Fett = signifikant besser (p<0.05). Nur auf BEIDSEITIG sinnvollen Metriken
(QA-only-Deskriptoren wie max_chain/Qubits/Aux gehoeren NICHT in den Solver-
Vergleich - SA hat sie nicht). TTS ueber WALL (QPU-Zeit ist QA-exklusiv).

Aufruf:  python make_summary_table.py [results/sa_vs_qa/<ts>]
"""
import sys
import json
import glob
from pathlib import Path
from statistics import mean, median
from scipy.stats import wilcoxon, binomtest

ROOT = Path(__file__).resolve().parent.parent.parent.parent


def latest_run():
    cands = sorted(glob.glob(str(ROOT / "results" / "sa_vs_qa" / "*" / "summary.json")))
    cands = [c for c in cands if "2026-06-13" not in c]  # alten Lauf ignorieren
    return Path(cands[-1]).parent


def mean_violation(block, key=None):
    """Mittel ueber Runs: n_violations (key=None) oder Kategorie (coverage/...)."""
    pr = block["per_run"]
    if key is None:
        return mean(r["n_violations"] for r in pr)
    return mean(r["violation_categories"].get(key, 0) for r in pr)


def arpd_paper(block):
    """ARPD exakt nach Mei et al. (arXiv:2206.11040):
       ARPD = (100/r) * sum_i (E_best,i - E_min) / |E_min|,
    Mittel UEBER DIE RUNS, E_best,i = beste Energie in Run i. (NICHT der eine
    Gesamt-Best wie das fruehere arpd_best_percent.) Aus per_run + theo_min,
    0 QPU -> reproduzierbar aus jeder vorhandenen summary.json."""
    theo = block["aggregate"].get("theoretical_min_energy")
    if theo in (None, 0):
        return None
    return mean(100.0 * (r["energy"] - theo) / abs(theo)
                for r in block["per_run"] if r.get("energy") is not None)


def main():
    run_dir = Path(sys.argv[1]) if len(sys.argv) > 1 else latest_run()
    d = json.loads((run_dir / "summary.json").read_text(encoding="utf-8"))
    res = d["results"]
    names = list(res.keys())
    N = len(names)

    sa = {nm: res[nm]["sa"] for nm in names}
    qa = {nm: res[nm]["qa"] for nm in names}

    def AGG(key):
        return lambda b: b["aggregate"][key]
    SR = AGG("success_rate")

    def col(blocks, getter):
        """Werte ueber alle Instanzen (None ausgelassen)."""
        out = []
        for nm in names:
            v = getter(blocks[nm])
            if v is not None:
                out.append(v)
        return out

    def paired(getter, solved_both=False):
        """Gepaarte Differenzen (SA-QA) + Wilcoxon-p. solved_both: nur Instanzen,
        die BEIDE Solver loesen (fuer TTS)."""
        a, b = [], []
        for nm in names:
            if solved_both and not (SR(sa[nm]) > 0 and SR(qa[nm]) > 0):
                continue
            va, vb = getter(sa[nm]), getter(qa[nm])
            if va is None or vb is None:
                continue
            a.append(va)
            b.append(vb)
        diffs = [x - y for x, y in zip(a, b)]
        nz = [x for x in diffs if x != 0]
        if not nz:
            return None
        return float(wilcoxon(diffs, alternative="two-sided")[1])

    def mcnemar(thr):
        """McNemar (exakt) auf 'geloest >= thr' je Instanz (SA vs QA)."""
        b = c = 0  # b: SA geloest & QA nicht; c: QA geloest & SA nicht
        for nm in names:
            s = SR(sa[nm]) >= thr if thr > 0 else SR(sa[nm]) > 0
            q = SR(qa[nm]) >= thr if thr > 0 else SR(qa[nm]) > 0
            if s and not q:
                b += 1
            elif q and not s:
                c += 1
        if b + c == 0:
            return 1.0
        return float(binomtest(b, b + c, 0.5, alternative="two-sided").pvalue)

    W = lambda getter, sb=False: (lambda: paired(getter, sb))
    M = lambda thr: (lambda: mcnemar(thr))

    # (Label, agg-Wert je Solver, Formatter, p-func, Richtung high|low)
    ROWS = [
        ("\\# instances solved ($>$0\\%)",
         lambda B: sum(1 for nm in names if SR(B[nm]) > 0), "%d", M(0.0), "high"),
        ("\\# instances solved ($\\geq$50\\%)",
         lambda B: sum(1 for nm in names if SR(B[nm]) >= 0.5), "%d", M(0.5), "high"),
        ("\\# instances solved (100\\%)",
         lambda B: sum(1 for nm in names if SR(B[nm]) >= 0.999), "%d", M(0.999), "high"),
        (f"mean success rate [\\%] (all {N})",
         lambda B: 100 * mean(col(B, SR)), "%.1f", W(SR), "high"),
        ("median TTS$_{99}$ wall (solved both) [s]",
         lambda B: median([AGG("tts_99_to_solution_wall_seconds")(B[nm])
                           for nm in names if SR(sa[nm]) > 0 and SR(qa[nm]) > 0]),
         "%.2f", W(AGG("tts_99_to_solution_wall_seconds"), True), "low"),
        ("mean $p_\\text{gs}$ (read)",
         lambda B: mean(col(B, AGG("ground_state_probability_read_level"))),
         "%.3f", W(AGG("ground_state_probability_read_level")), "high"),
        ("mean approx. ratio",
         lambda B: mean(col(B, AGG("approximation_ratio_best"))), "%.3f",
         W(AGG("approximation_ratio_best")), "high"),
        ("mean residual energy",
         lambda B: mean(col(B, AGG("residual_energy_normalized"))), "%.3f",
         W(AGG("residual_energy_normalized")), "low"),
        ("mean ARPD [\\%]",
         lambda B: mean(col(B, arpd_paper)), "%.1f",
         W(arpd_paper), "low"),
        ("mean total violations",
         lambda B: mean(mean_violation(B[nm]) for nm in names), "%.2f",
         W(lambda b: mean_violation(b)), "low"),
        ("mean coverage violations",
         lambda B: mean(mean_violation(B[nm], "coverage") for nm in names), "%.2f",
         W(lambda b: mean_violation(b, "coverage")), "low"),
        ("mean degree violations",
         lambda B: mean(mean_violation(B[nm], "degree") for nm in names), "%.2f",
         W(lambda b: mean_violation(b, "degree")), "low"),
        ("mean cycle violations",
         lambda B: mean(mean_violation(B[nm], "cycle") for nm in names), "%.2f",
         W(lambda b: mean_violation(b, "cycle")), "low"),
        ("mean energy gap to min",
         lambda B: mean(col(B, AGG("energy_gap_to_min"))), "%.1f",
         W(AGG("energy_gap_to_min")), "low"),
    ]

    def stars(p):
        if p is None:
            return "--"
        s = ("$<$0.001\\textsuperscript{***}" if p < 1e-3 else
             f"{p:.3f}\\textsuperscript{{**}}" if p < 1e-2 else
             f"{p:.3f}\\textsuperscript{{*}}" if p < 5e-2 else
             f"{p:.3f}\\,n.s.")
        return s

    def winner(sv, qv, direction, p):
        if p is None or p >= 0.05 or sv == qv:
            return None
        if direction == "high":
            return "sa" if sv > qv else "qa"
        return "sa" if sv < qv else "qa"

    L = [
        r"% Paired tests: solved-rows = McNemar (binary), continuous = Wilcoxon signed-rank.",
        r"% *** p<0.001, ** p<0.01, * p<0.05, n.s.; bold = significantly better (p<0.05).",
        r"% TTS over WALL (QPU time is QA-only). Preamble: \usepackage{booktabs}",
        r"\begin{table}[t]\centering",
        r"\begin{tabular}{l rr r}",
        r"\toprule",
        r"Metric & SA & QA & $p$ \\",
        r"\midrule",
    ]
    for label, fn, fmt, pf, direction in ROWS:
        sv, qv = fn(sa), fn(qa)
        p = pf()
        w = winner(sv, qv, direction, p)
        ss = fmt % sv
        qs = fmt % qv
        if w == "sa":
            ss = f"\\textbf{{{ss}}}"
        elif w == "qa":
            qs = f"\\textbf{{{qs}}}"
        L.append(f"  {label} & {ss} & {qs} & {stars(p)} \\\\")
    L += [
        r"\bottomrule",
        r"\end{tabular}",
        rf"\caption{{SA vs.\ QA over all $N{{=}}{N}$ instances (edge encoding). "
        r"Every row is a paired test across both solvers: McNemar (solved-rows, "
        r"binary) or Wilcoxon signed-rank (continuous), SA vs.\ QA. TTS is over "
        r"the instances solved by both. Bold marks a significantly better value "
        r"($p<0.05$). \textsuperscript{*}$p<0.05$, \textsuperscript{**}$p<0.01$, "
        r"\textsuperscript{***}$p<0.001$, n.s.\ = not significant.}",
        r"\label{tab:sa_vs_qa_summary}",
        r"\end{table}",
    ]
    print("\n".join(L))
    print(f"\n% source: {run_dir}")


if __name__ == "__main__":
    main()

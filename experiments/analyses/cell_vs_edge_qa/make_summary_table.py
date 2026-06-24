"""make_summary_table - KOMPAKTE LaTeX-Tabelle: cell vs edge, alle Metriken
ueber ALLE Instanzen aggregiert (Metriken als Zeilen, cell/edge als 2 Spalten).

Aufruf: python make_summary_table.py [results/cell_vs_edge_qa/merged_54plus12]
(nur stdout, keine Datei)
"""
import sys
import glob
import json
import statistics as st
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent.parent


def g(b, *p):
    c = b
    for k in p:
        if not isinstance(c, dict):
            return None
        c = c.get(k)
    return c


def main():
    run = (Path(sys.argv[1]) if len(sys.argv) > 1
           else Path(sorted(glob.glob(str(ROOT / "results" / "cell_vs_edge_qa"
                                          / "*")))[-1]))
    d = json.loads((run / "summary.json").read_text(encoding="utf-8"))
    res = d["results"]
    encs = d.get("metadata", {}).get("encodings", ["cell", "edge"])

    # je Encoding alle Instanz-Bloecke sammeln
    blocks = {e: [per[e] for per in res.values()
                  if per.get(e) and not per[e].get("embedding_failed")]
              for e in encs}

    def col(e, getter):
        return [getter(b) for b in blocks[e] if getter(b) is not None]

    # (Label, getter, Aggregat-Funktion, Formatter)
    def mean(xs):
        return st.mean(xs) if xs else None
    def median(xs):
        return st.median(xs) if xs else None

    # gepaarter Test je Metrik (per-Instanz, edge vs cell) -> p + Sterne.
    # kontinuierlich -> Wilcoxon signed-rank; binaer (solved ja/nein) -> McNemar.
    from scipy.stats import wilcoxon, binomtest

    def mcnemar(thr):
        """McNemar (exakt) auf 'geloest >= thr' je Instanz (edge vs cell)."""
        b = c = 0  # b: cell solved & edge nicht, c: edge solved & cell nicht
        for per in res.values():
            bc, be = per.get("cell"), per.get("edge")
            if not bc or not be:
                continue
            sc = g(bc, "aggregate", "success_rate") >= thr
            se = g(be, "aggregate", "success_rate") >= thr
            b += sc and not se
            c += se and not sc
        if b + c == 0:
            return 1.0
        return float(binomtest(b, b + c, 0.5, alternative="two-sided").pvalue)

    def paired(getter, both_solved=False):
        diffs = []
        for per in res.values():
            bc, be = per.get("cell"), per.get("edge")
            if not bc or not be or bc.get("embedding_failed") or be.get("embedding_failed"):
                continue
            if both_solved and (g(bc, "aggregate", "success_rate") == 0
                                or g(be, "aggregate", "success_rate") == 0):
                continue
            c, e = getter(bc), getter(be)
            if c is None or e is None:
                continue
            diffs.append(e - c)
        if not diffs or all(x == 0 for x in diffs):
            return None
        try:
            return float(wilcoxon(diffs, alternative="two-sided")[1])
        except Exception:
            return None

    def stars(p):
        if p is None:
            return "--"
        s = ("$<$0.001" if p < 1e-3 else f"{p:.3f}")
        mark = ("\\textsuperscript{***}" if p < 1e-3 else
                "\\textsuperscript{**}" if p < 1e-2 else
                "\\textsuperscript{*}" if p < 5e-2 else "\\,n.s.")
        return s + mark

    SR = lambda b: g(b, "aggregate", "success_rate")
    n = len(res)
    AGG = lambda key: (lambda b: g(b, "aggregate", key))
    EMB = lambda key: (lambda b: g(b, "embedding", key))
    QB = lambda key: (lambda b: g(b, "qubo", key))
    W = lambda getter, bs=False: (lambda: paired(getter, bs))  # Wilcoxon
    M = lambda thr: (lambda: mcnemar(thr))                     # McNemar

    def arpd_paper(b):
        """ARPD exakt nach Mei et al. (arXiv:2206.11040):
           ARPD = (100/r) * sum_i (E_best,i - E_min)/|E_min|,
        Mittel UEBER DIE RUNS (E_best,i = beste Energie in Run i), NICHT der
        eine Gesamt-Best. Aus per_run + theo_min -> 0 QPU, reproduzierbar."""
        theo = g(b, "aggregate", "theoretical_min_energy")
        if theo in (None, 0):
            return None
        vals = [100.0 * (r["energy"] - theo) / abs(theo)
                for r in (b.get("per_run") or []) if r.get("energy") is not None]
        return st.mean(vals) if vals else None
    # (Label, getter, Formatter, pfunc|None -> p, besser="high"|"low"|None)
    # Nur Zeilen, die ein gueltiger gepaarter Test ueber BEIDE Encodings sind
    # (gleiche Instanzbasis). N + reine Zaehl-/Teilmengen-Zeilen gehoeren ins Caption.
    ROWS = [
        ("solved ($>$0\\%)", lambda e: sum(1 for b in blocks[e] if SR(b) > 0), "%d", M(1e-9), "high"),
        ("solved ($\\geq$50\\%)", lambda e: sum(1 for b in blocks[e] if SR(b) >= 0.5), "%d", M(0.5), "high"),
        ("solved (100\\%)", lambda e: sum(1 for b in blocks[e] if SR(b) >= 0.999), "%d", M(0.999), "high"),
        ("mean success rate [\\%]", lambda e: 100 * mean(col(e, SR)), "%.1f", W(SR), "high"),
        ("median TTS$_{99}$ qpu (solved) [s]", lambda e: median(col(e, AGG("tts_99_to_solution_qpu_seconds"))), "%.2f", W(AGG("tts_99_to_solution_qpu_seconds"), True), "low"),
        ("mean $p_\\text{gs}$ (read)", lambda e: mean(col(e, AGG("ground_state_probability_read_level"))), "%.3f", W(AGG("ground_state_probability_read_level")), "high"),
        ("mean approx. ratio", lambda e: mean(col(e, AGG("approximation_ratio_best"))), "%.3f", W(AGG("approximation_ratio_best")), "high"),
        ("mean residual energy", lambda e: mean(col(e, AGG("residual_energy_normalized"))), "%.3f", W(AGG("residual_energy_normalized")), "low"),
        ("mean ARPD [\\%]", lambda e: mean(col(e, arpd_paper)), "%.1f", W(arpd_paper), "low"),
        ("mean chain-break [\\%]", lambda e: 100 * mean(col(e, AGG("mean_chain_break_fraction_max"))), "%.2f", W(AGG("mean_chain_break_fraction_max")), "low"),
        ("mean max chain length", lambda e: mean(col(e, EMB("max_chain_length"))), "%.2f", W(EMB("max_chain_length")), "low"),
        ("mean chain length", lambda e: mean(col(e, EMB("mean_chain_length"))), "%.2f", W(EMB("mean_chain_length")), "low"),
        ("mean phys. qubits", lambda e: mean(col(e, EMB("physical_qubits"))), "%.0f", W(EMB("physical_qubits")), "low"),
        ("mean variables", lambda e: mean(col(e, QB("num_variables_after_fixing"))), "%.0f", W(QB("num_variables_after_fixing")), "low"),
        ("mean quadratic terms", lambda e: mean(col(e, QB("num_quadratic_after_fixing"))), "%.0f", W(QB("num_quadratic_after_fixing")), "low"),
    ]

    def fmt(v, f):
        return "--" if v is None else f % v

    def winner(cv, ev, direction):
        """Gibt 'cell'|'edge'|None - wer ist nach 'direction' besser."""
        if direction is None or cv is None or ev is None or cv == ev:
            return None
        if direction == "high":
            return "cell" if cv > ev else "edge"
        return "cell" if cv < ev else "edge"  # low = besser

    L = [
        r"% Kompakte cell-vs-edge-Zusammenfassung (alle Metriken, ueber alle Instanzen).",
        r"% p: gepaarter Wilcoxon signed-rank (edge vs cell, per Instanz).",
        r"% *** p<0.001, ** p<0.01, * p<0.05, n.s. = nicht signifikant.",
        r"% Praeambel: \usepackage{booktabs}",
        rf"\begin{{table}}[t]\centering",
        rf"% N = {n} Instanzen",
        r"\begin{tabular}{l rr r}",
        r"\toprule",
        r"Metric & cell & edge & $p$ \\",
        r"\midrule",
    ]
    for lab, getter, f, pfunc, direction in ROWS:
        cv, ev = getter("cell"), getter("edge")
        cs_, es_ = fmt(cv, f), fmt(ev, f)
        pval = pfunc() if pfunc is not None else None
        # Fett NUR, wenn signifikant (p<0.05) UND es einen Gewinner gibt.
        w = winner(cv, ev, direction) if (pval is not None and pval < 0.05) else None
        if w == "cell":
            cs_ = r"\textbf{" + cs_ + "}"
        elif w == "edge":
            es_ = r"\textbf{" + es_ + "}"
        L.append(f"{lab} & {cs_} & {es_} & {stars(pval)} " + r"\\")
    L += [r"\bottomrule", r"\end{tabular}",
          r"\caption{}\label{tab:cell_vs_edge_summary}", r"\end{table}"]
    print("\n".join(L))


if __name__ == "__main__":
    main()

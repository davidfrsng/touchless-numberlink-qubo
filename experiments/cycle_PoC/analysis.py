"""Auswertung des Zyklus-PoC (6x5/v1) nach results/final_dataset_analysis/cycle_6x5_PoC/.

Aufruf (Repo-Root): python experiments/cycle_PoC/analysis.py
Liest die endgueltigen Laeufe (Slurm-Job 224699, 2026-10-21):
  control.py  Basis-QUBO gegen QUBO mit Zyklus-Term (SA 10000, QA 50000 Reads je QUBO)
  run.py      CEGAR gegen gepaarte Kontrolle, 100 Runs je Arm
Schreibt:
  beweis/                 gueltige Loesung und Zyklus (und bei edge ein relaxierter
                          Zustand), alle mit E = E_min, Energie neu berechnet
  <SA|QA>/<cell|edge>/    1_emin_reads_nach_klasse.png  gestapelte Balken
                          2_zyklus_anteil_je_batch.png   Boxplot ueber die Batches
                          3_cegar_vs_kontrolle.png       Runs (run.py)
                          tabellen/ (md, csv, tex), daten/ (CSV je Batch und Run, summary.json)
  uebersicht.md           alle vier Arme auf einen Blick
Tests: exakter Fisher-Test, einseitig wie im README festgelegt (Reads unabhaengig;
bei QA stammen Reads eines Aufrufs aus derselben Programmierung, daher nur
naeherungsweise unabhaengig); Runs: exakter McNemar-Test aus run.py.
"""
import csv
import json
import shutil
import sys
from pathlib import Path

import numpy as np
from scipy.stats import fisher_exact, hypergeom

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
import final_experiment  # noqa: E402,F401
import matplotlib  # noqa: E402
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import theme  # noqa: E402
from final_experiment import config as C  # noqa: E402
from final_experiment.model import Model, load_instance, preprocess, restrict  # noqa: E402
from ground_states import enumerate_ground_states  # noqa: E402
from qubo import reconstruct  # noqa: E402
from qubo.qubo_edge import active_edges_for_plot  # noqa: E402
from visualize import _draw_on_ax  # noqa: E402

theme.apply()
SRC = ROOT / "results" / "cycle_PoC" / "6x5" / "v1"
OUT = ROOT / "results" / "final_dataset_analysis" / "cycle_6x5_PoC"
INSTANCE = "data/6x5/normal/v1.py"
RUNS = {("sa", "cell"): ("cell_sa/2026-10-21_21-36-53", "control_cell_sa/2026-10-21_21-36-53"),
        ("sa", "edge"): ("edge_sa/2026-10-21_21-36-53", "control_edge_sa/2026-10-21_21-36-53"),
        ("qa", "cell"): ("cell_qa/2026-10-21_21-40-42", "control_cell_qa/2026-10-21_21-36-53"),
        ("qa", "edge"): ("edge_qa/2026-10-21_21-48-42", "control_edge_qa/2026-10-21_21-44-42")}
OHNE, MIT = "#ff7f0e", "#1f77b4"
CLS = [("reads_at_E_min_valid", "gültige Lösung", "#2ca02c"),
       ("reads_at_E_min_cyclic", "Zyklus", "#d62728"),
       ("reads_at_E_min_relaxed", "relaxiert (Selbstberührung)", "#9467bd")]


def fp(p):
    if p is None or np.isnan(p):
        return "–"
    return "< 1e-300" if p == 0 else (f"{p:.1e}" if p < 1e-3 else f"{p:.3f}")


def fisher(a_yes, a_n, b_yes, b_n):
    """Einseitig: Anteil in a groesser als in b."""
    if a_n == 0 or b_n == 0:
        return float("nan")
    return float(fisher_exact([[a_yes, a_n - a_yes], [b_yes, b_n - b_yes]], alternative="greater").pvalue)


def proof_figure():
    """Gueltige Loesung, Zyklus (und relaxiert) der SAT-Aufzaehlung, Energie nachgerechnet."""
    inst = load_instance(INSTANCE)
    allowed = preprocess(inst)[0]
    d = OUT / "beweis"
    d.mkdir(parents=True, exist_ok=True)
    lines = ["# Beweis: minimale QUBO-Energie, aber keine gültige Lösung", "",
             "Alle Zustände mit E = E_min aus der vollständigen SAT-Aufzählung (mit Preprocessing); "
             "Energie jedes gezeigten Zustands auf dem Basis-QUBO neu berechnet.", ""]
    for enc in ("cell", "edge"):
        model = Model(inst, enc, allowed)
        census = enumerate_ground_states(inst, enc, allowed, cap=C.CENSUS_CAP)
        e_min = json.loads((SRC / RUNS[("sa", enc)][1] / "summary.json").read_text(encoding="utf-8"))["E_min"]
        picks = []
        for cls in ("valid", "cyclic", "relaxed"):
            st = next((s for s in census["states"] if s["class"] == cls), None)
            if st is not None:
                picks.append((cls, st))
        fig, axes = plt.subplots(1, len(picks), figsize=(4.6 * len(picks), 4.6))
        axes = np.atleast_1d(axes)
        energies = []
        for ax, (cls, st) in zip(axes, picks):
            if enc == "cell":
                sample = model.board_sample(st["board"])
                board, edges = st["board"], None
            else:
                sample = dict(st["sample"])
                board = reconstruct(inst, sample, encoding="edge", allowed=allowed)
                edges = active_edges_for_plot(inst, sample, allowed)
            e = model.bqm.energy(restrict(sample, model.bqm))
            energies.append(e)
            lab = {"valid": "gültige Lösung", "cyclic": "Zyklus (ungültig)",
                   "relaxed": "Selbstberührung (ungültig)"}[cls]
            _draw_on_ax(ax, inst, board, f"{lab}\nE = {e:g}", edges=edges)
        assert all(abs(e - e_min) < 1e-9 for e in energies), f"{enc}: Energien {energies} != E_min {e_min}"
        counts = {k: sum(s["class"] == k for s in census["states"]) for k in ("valid", "cyclic", "relaxed")}
        fig.suptitle(f"6x5_v1, {enc}-Encoding: alle gezeigten Zustände haben E = E_min = {energies[0]:g}",
                     fontsize=12, y=0.99)
        fig.tight_layout(rect=(0, 0, 1, 0.9))
        fig.savefig(d / f"grundzustaende_{enc}.png", dpi=150)
        plt.close(fig)
        lines.append(f"- **{enc}:** {counts['valid']} gültige, {counts['cyclic']} zyklische und "
                     f"{counts['relaxed']} relaxierte Zustände bei E_min = {energies[0]:g} "
                     f"(`grundzustaende_{enc}.png`).")
    (d / "README.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def wilson(k, n, z=1.959964):
    k, n = np.asarray(k, float), np.asarray(n, float)
    with np.errstate(invalid="ignore", divide="ignore"):
        ph = k / n
        den = 1 + z * z / n
        c = (ph + z * z / (2 * n)) / den
        h = z * np.sqrt(ph * (1 - ph) / n + z * z / (4 * n * n)) / den
    return c - h, c + h


def neg_log10_fisher(a_yes, a_n, b_yes, b_n):
    """-log10 des einseitigen Fisher-p (a-Anteil > b-Anteil), ueber die
    hypergeometrische Verteilung, damit auch p < 1e-300 endlich bleibt."""
    M, n, N = a_n + b_n, a_yes + b_yes, a_n
    if a_n == 0 or b_n == 0 or n == 0:
        return np.nan
    return float(-hypergeom.logsf(a_yes - 1, M, n, N) / np.log(10))


def convergence(d, head, ctl, solver):
    """4_konvergenz.png: Zyklus-Anteil mit 95-%-Wilson-Band und -log10(Fisher-p)
    gegen die kumulierte Zahl der Reads (Batches in der gemessenen Reihenfolge).
    SA: Anteil Zyklen unter den Reads bei E_min; QA erreicht E_min nie, daher
    dort der Anteil der Reads mit dem verbotenen Zyklus (M0, beliebige Energie)."""
    B, Tm = ctl["batches"]["base"], ctl["batches"]["term"]
    emin = sum(b["n_reads_at_E_min"] for b in B) > 0
    if emin:
        yes = lambda bs: np.cumsum([b["reads_at_E_min"]["cyclic"] for b in bs])  # noqa: E731
        tot = lambda bs: np.cumsum([b["n_reads_at_E_min"] for b in bs])  # noqa: E731
        ylab, what = "Anteil Zyklen unter den Reads bei E_min", "Reads bei E_min, die ein Zyklus sind"
    else:
        yes = lambda bs: np.cumsum([b["reads_with_forbidden_cycle"] for b in bs])  # noqa: E731
        tot = lambda bs: np.cumsum([b["num_reads"] for b in bs])  # noqa: E731
        ylab, what = ("Anteil Reads mit dem verbotenen Zyklus (M0)",
                      "kein Read erreicht E_min, daher M0 (verbotener Zyklus, jede Energie)")
    reads = np.cumsum([b["num_reads"] for b in B])
    fig, (a1, a2) = plt.subplots(2, 1, figsize=(6.4, 6.4), sharex=True, gridspec_kw={"height_ratios": [3, 2]})
    for bs, col, name in ((B, OHNE, "ohne Zyklus-Term"), (Tm, MIT, "mit Zyklus-Term")):
        k, n = yes(bs), tot(bs)
        with np.errstate(invalid="ignore", divide="ignore"):
            share = np.where(n > 0, k / np.maximum(n, 1), np.nan)
        lo, hi = wilson(k, n)
        a1.fill_between(reads, lo, hi, color=col, alpha=0.2, lw=0)
        a1.plot(reads, share, "-", color=col, lw=2, label=f"{name}: am Ende {int(k[-1])} / {int(n[-1])}")
    a1.set_ylabel(ylab)
    a1.set_ylim(bottom=0)
    a1.grid(alpha=0.3)
    a1.legend(loc="upper right", frameon=True, framealpha=0.9, fontsize=8)
    kb, nb, kt, nt = yes(B), tot(B), yes(Tm), tot(Tm)
    lp = np.array([neg_log10_fisher(int(kb[i]), int(nb[i]), int(kt[i]), int(nt[i])) for i in range(len(B))])
    a2.plot(reads, lp, "-", color="black", lw=2)
    a2.axhline(-np.log10(0.05), color="grey", ls="--", lw=1)
    a2.text(reads[-1], -np.log10(0.05), "p = 0.05", ha="right", va="bottom", fontsize=8, color="grey")
    fin = lp[np.isfinite(lp)]
    a2.set_ylabel("−log₁₀ p (Fisher, einseitig)")
    a2.set_xlabel(f"Reads pro QUBO (kumuliert über {len(B)} Batches)")
    a2.grid(alpha=0.3)
    a2.set_ylim(bottom=0, top=max(fin.max() * 1.1 if fin.size else 2, 2))
    end = (rf"am Ende p = $10^{{-{fin[-1]:.0f}}}$" if fin.size and fin[-1] > 3 else
           f"am Ende p = {10 ** -fin[-1]:.3f}" if fin.size else "kein Test möglich")
    fig.suptitle(f"{head}: Konvergenz mit der Zahl der Reads\n{what}\n{end}", fontsize=10)
    fig.tight_layout()
    fig.savefig(d / "4_konvergenz.png", dpi=150)
    plt.close(fig)


def write_csv(path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    keys = list(rows[0]) if rows else []
    with open(path, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, keys, delimiter=";")
        w.writeheader()
        w.writerows(rows)


def arm(solver, enc, overview):
    rdir, cdir = (SRC / x for x in RUNS[(solver, enc)])
    run = json.loads((rdir / "summary.json").read_text(encoding="utf-8"))
    ctl = json.loads((cdir / "summary.json").read_text(encoding="utf-8"))
    d = OUT / solver.upper() / enc
    for sub in ("tabellen", "daten"):
        (d / sub).mkdir(parents=True, exist_ok=True)
    shutil.copy2(rdir / "summary.json", d / "daten" / "run_summary.json")
    shutil.copy2(cdir / "summary.json", d / "daten" / "control_summary.json")
    tb, tt = ctl["totals"]["base"], ctl["totals"]["term"]
    head = f"6x5_v1, {solver.upper()}{' (400 µs)' if solver == 'qa' else ''}, {enc}"
    # Tests (einseitig, wie im README festgelegt)
    p_m0 = fisher(tb["reads_with_forbidden_cycle"], tb["num_reads"], tt["reads_with_forbidden_cycle"], tt["num_reads"])
    p_cyc = fisher(tb["reads_at_E_min_cyclic"], tb["n_reads_at_E_min"], tt["reads_at_E_min_cyclic"], tt["n_reads_at_E_min"])
    p_m1 = fisher(tt["reads_valid"], tt["num_reads"], tb["reads_valid"], tb["num_reads"])
    p_m2 = fisher(tt["reads_at_E_min_valid"], tt["n_reads_at_E_min"], tb["reads_at_E_min_valid"], tb["n_reads_at_E_min"])
    # 1 gestapelte Balken der E_min-Reads
    fig, ax = plt.subplots(figsize=(6.4, 6.4))
    xs = [0, 1]
    bottom = np.zeros(2)
    for key, lab, col in CLS:
        v = np.array([tb[key], tt[key]], float)
        ax.bar(xs, v, bottom=bottom, color=col, width=0.55, label=lab)
        for x, b0, h in zip(xs, bottom, v):
            if h > 0:
                ax.text(x, b0 + h / 2, f"{int(h)}", ha="center", va="center", color="white", fontsize=10)
        bottom += v
    for x, n, tot in zip(xs, bottom, (tb["num_reads"], tt["num_reads"])):
        ax.text(x, n, f"{int(n)} von {tot} Reads bei E_min", ha="center", va="bottom", fontsize=9)
    if bottom.sum() == 0:
        ax.text(0.5, 0.5, "kein einziger Read erreicht E_min", ha="center", va="center",
                transform=ax.transAxes, fontsize=12, color="grey")
        ax.set_ylim(0, 1)
    else:
        ax.set_ylim(0, bottom.max() * 1.15)
    ax.set_xticks(xs)
    ax.set_xticklabels(["ohne Zyklus-Term\n(Basis-QUBO)", "mit Zyklus-Term"])
    ax.set_ylabel("Reads bei minimaler Energie E_min")
    ax.set_title(f"{head}: Reads bei E_min nach Klasse\nZyklus-Anteil ohne > mit Term: Fisher p = {fp(p_cyc)}",
                 fontsize=10)
    ax.legend(loc="upper right", frameon=True, framealpha=0.9, fontsize=9)
    ax.grid(alpha=0.3, axis="y")
    fig.tight_layout()
    fig.savefig(d / "1_emin_reads_nach_klasse.png", dpi=150)
    plt.close(fig)
    # 2 Boxplot ueber die Batches: Anteil Reads mit verbotenem Zyklus
    share = {k: [b["reads_with_forbidden_cycle"] / b["num_reads"] for b in ctl["batches"][k]]
             for k in ("base", "term")}
    fig, ax = plt.subplots(figsize=(6.4, 6.4))
    bp = ax.boxplot([share["base"], share["term"]], positions=xs, widths=0.5, patch_artist=True,
                    showfliers=False)
    for patch, col in zip(bp["boxes"], (OHNE, MIT)):
        patch.set_facecolor(col)
        patch.set_alpha(0.35)
    rng = np.random.default_rng(1)
    for x, k, col in ((0, "base", OHNE), (1, "term", MIT)):
        ax.plot(x + rng.uniform(-0.13, 0.13, len(share[k])), share[k], "o", color=col, ms=3, alpha=0.6)
    ax.set_xticks(xs)
    ax.set_xticklabels([f"ohne Zyklus-Term\n{len(share['base'])} Batches",
                        f"mit Zyklus-Term\n{len(share['term'])} Batches"])
    ax.set_ylabel(f"Anteil Reads mit dem verbotenen Zyklus je Batch ({ctl['batches']['base'][0]['num_reads']} Reads)")
    ax.set_title(f"{head}: Zyklus-Anteil je Batch (M0, beliebige Energie)\n"
                 f"gesamt {tb['reads_with_forbidden_cycle']} / {tb['num_reads']} gegen "
                 f"{tt['reads_with_forbidden_cycle']} / {tt['num_reads']}, Fisher p = {fp(p_m0)}", fontsize=10)
    ax.set_ylim(bottom=0)
    ax.grid(alpha=0.3, axis="y")
    fig.tight_layout()
    fig.savefig(d / "2_zyklus_anteil_je_batch.png", dpi=150)
    plt.close(fig)
    # 3 CEGAR gegen Kontrolle (run.py)
    ag = run["aggregate"]
    av, vf = ag["answer_valid_cegar_vs_control"], ag["valid_read_found_cegar_vs_control"]
    fig, ax = plt.subplots(figsize=(6.4, 6.4))
    groups = [("Antwort gültig\n(Read mit niedrigster Energie)", av), ("gültiger Read gefunden\n(mit Verifizieren)", vf)]
    for j, (lab, m) in enumerate(groups):
        for k, (key, col, name) in enumerate((("cegar", MIT, "CEGAR"), ("control", OHNE, "Kontrolle"))):
            x = j + (k - 0.5) * 0.36
            ax.bar(x, m[key], width=0.34, color=col, label=name if j == 0 else None)
            ax.text(x, m[key], str(m[key]), ha="center", va="bottom", fontsize=10)
        ax.text(j, max(av["cegar"], av["control"], vf["cegar"], vf["control"], 1) * 1.16,
                f"McNemar p = {fp(m['mcnemar_exact_p'])}", ha="center", fontsize=9)
    ax.set_xticks([0, 1])
    ax.set_xticklabels([g[0] for g in groups])
    ax.set_ylim(0, max(ag["total_runs"], 1) * 1.3)
    ax.set_ylabel(f"Runs (von {ag['total_runs']})")
    ax.set_title(f"{head}: CEGAR gegen Kontrolle (gleich viele Iterationen)\n"
                 f"CEGAR ausgelöst in {ag['cegar_triggered']} Runs, gelöst ohne CEGAR (Iteration 1): "
                 f"{ag['solved_without_cegar']}", fontsize=10)
    ax.legend(loc="upper center", ncol=2, frameon=True, framealpha=0.9, fontsize=9)
    ax.grid(alpha=0.3, axis="y")
    fig.tight_layout()
    fig.savefig(d / "3_cegar_vs_kontrolle.png", dpi=150)
    plt.close(fig)
    convergence(d, head, ctl, solver)
    # Tabellen
    pct = lambda a, n: f"{a} / {n} ({100 * a / n:.1f} %)" if n else f"{a} / 0"  # noqa: E731
    rows = [("M0: Reads mit dem verbotenen Zyklus (beliebige Energie)",
             pct(tb["reads_with_forbidden_cycle"], tb["num_reads"]),
             pct(tt["reads_with_forbidden_cycle"], tt["num_reads"]), "Fisher, ohne > mit", p_m0),
            ("Reads bei E_min, die ein Zyklus sind", pct(tb["reads_at_E_min_cyclic"], tb["n_reads_at_E_min"]),
             pct(tt["reads_at_E_min_cyclic"], tt["n_reads_at_E_min"]), "Fisher, ohne > mit", p_cyc),
            ("M1: Reads mit gültiger Lösung", pct(tb["reads_valid"], tb["num_reads"]),
             pct(tt["reads_valid"], tt["num_reads"]), "Fisher, mit > ohne", p_m1),
            ("M2: gültig unter den Reads bei E_min", pct(tb["reads_at_E_min_valid"], tb["n_reads_at_E_min"]),
             pct(tt["reads_at_E_min_valid"], tt["n_reads_at_E_min"]), "Fisher, mit > ohne", p_m2),
            ("Reads bei E_min, relaxiert (Selbstberührung)", pct(tb["reads_at_E_min_relaxed"], tb["n_reads_at_E_min"]),
             pct(tt["reads_at_E_min_relaxed"], tt["n_reads_at_E_min"]), "–", None)]
    runs_rows = [("Runs: Antwort gültig (Read mit niedrigster Energie)", str(av["cegar"]), str(av["control"]),
                  "McNemar", av["mcnemar_exact_p"]),
                 ("Runs: gültiger Read gefunden", str(vf["cegar"]), str(vf["control"]), "McNemar",
                  vf["mcnemar_exact_p"])]
    md = [f"# Zyklus-PoC {head}", "", "## Kontrollmessung: Basis-QUBO gegen QUBO mit Zyklus-Term", "",
          "| Metrik | ohne Term | mit Term | Test | p |", "|---|---|---|---|---|"]
    md += [f"| {r[0]} | {r[1]} | {r[2]} | {r[3]} | {fp(r[4]) if r[4] is not None else '–'} |" for r in rows]
    md += ["", f"## CEGAR gegen Kontrolle ({ag['total_runs']} Runs)", "", "| Metrik | CEGAR | Kontrolle | Test | p |",
           "|---|---|---|---|---|"]
    md += [f"| {r[0]} | {r[1]} | {r[2]} | {r[3]} | {fp(r[4])} |" for r in runs_rows]
    md += ["", f"Status der CEGAR-Runs: {ag['status_counts']}; CEGAR ausgelöst in {ag['cegar_triggered']} Runs; "
           f"in Iteration 1 gelöst: {ag['solved_without_cegar']}.", "",
           "Fisher einseitig auf Read-Ebene (bei QA sind Reads eines Aufrufs nur näherungsweise unabhängig); "
           "McNemar exakt auf Run-Ebene."]
    (d / "tabellen" / "ergebnisse.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    write_csv(d / "tabellen" / "ergebnisse.csv",
              [{"metrik": r[0], "ohne_oder_cegar": r[1], "mit_oder_kontrolle": r[2], "test": r[3],
                "p": "" if r[4] is None else r[4]} for r in rows + runs_rows])
    tex = [r"\begin{table}[t]\centering", r"\begin{tabular}{l rr r}", r"\toprule",
           r"Metric & without term & with term & $p$ \\", r"\midrule"]
    for r in rows:
        if r[4] is not None:
            tex.append(f"{r[0]} & {r[1]} & {r[2]} & {fp(r[4])} \\\\".replace("%", r"\%").replace("E_min", r"$E_{\min}$")
                       .replace("< 1e-300", r"$<10^{-300}$"))
    tex += [r"\midrule", r"Runs & CEGAR & control & \\"]
    tex += [f"{r[0].replace('Runs: ', '')} & {r[1]} & {r[2]} & {fp(r[4])} \\\\" for r in runs_rows]
    tex += [r"\bottomrule", r"\end{tabular}", rf"\caption{{Cycle PoC on 6x5\_v1, {solver.upper()}, {enc} encoding.}}",
            rf"\label{{tab:cycle_poc_{solver}_{enc}}}", r"\end{table}"]
    (d / "tabellen" / "ergebnisse.tex").write_text("\n".join(tex) + "\n", encoding="utf-8")
    # Daten
    batch_rows = []
    for k, name in (("base", "ohne_term"), ("term", "mit_term")):
        for b in ctl["batches"][k]:
            batch_rows.append({"qubo": name, **{x: b[x] for x in b if not isinstance(b[x], (dict, list))},
                               **{f"reads_at_E_min_{c}": b["reads_at_E_min"][c] for c in ("valid", "cyclic", "relaxed")}})
    write_csv(d / "daten" / "control_batches.csv", batch_rows)
    run_rows = []
    for r in run["per_run"]:
        row = {x: r[x] for x in r if not isinstance(r[x], (dict, list))}
        row.update({f"control_{x}": v for x, v in (r.get("control") or {}).items() if not isinstance(v, (dict, list))})
        run_rows.append(row)
    write_csv(d / "daten" / "runs.csv", run_rows)
    overview.append((solver.upper(), enc, tb, tt, p_cyc, p_m0, av, vf))


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    proof_figure()
    ov = []
    for solver in ("sa", "qa"):
        for enc in ("cell", "edge"):
            arm(solver, enc, ov)
    md = ["# Zyklus-PoC 6x5_v1: Übersicht", "",
          "Frage: Gibt es eine Instanz, bei der Reads die minimale QUBO-Energie erreichen, aber wegen eines "
          "Zyklus keine gültige Lösung sind? Und beseitigt der Zyklus-Term das?", "",
          "| Solver | Encoding | Reads bei E_min, davon Zyklus: ohne Term | mit Term | Fisher p | "
          "Reads mit verbotenem Zyklus: ohne | mit | Fisher p | Runs Antwort gültig CEGAR / Kontrolle | p |",
          "|---|---|---|---|---|---|---|---|---|---|"]
    for s, e, tb, tt, pc, pm, av, vf in ov:
        md.append(f"| {s} | {e} | {tb['reads_at_E_min_cyclic']} von {tb['n_reads_at_E_min']} | "
                  f"{tt['reads_at_E_min_cyclic']} von {tt['n_reads_at_E_min']} | {fp(pc)} | "
                  f"{tb['reads_with_forbidden_cycle']} / {tb['num_reads']} | {tt['reads_with_forbidden_cycle']} / "
                  f"{tt['num_reads']} | {fp(pm)} | {av['cegar']} / {av['control']} | {fp(av['mcnemar_exact_p'])} |")
    md += ["", "Beweisbild: `beweis/`; Plots, Tabellen und Daten je Solver und Encoding in `SA/` und `QA/`."]
    (OUT / "uebersicht.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print("\n".join(md))


if __name__ == "__main__":
    main()

"""Best-Practice-Visualisierung fuer cell_vs_edge_qa.

Liest die summary.json eines Laufs und zeichnet die Encodings (cell vs edge)
als gruppierte Balken ueber die nach Haerte sortierten Instanzen - ein
Multi-Panel-Ueberblick der wichtigsten Benchmark-Metriken. Speichert
cell_vs_edge_overview.png in den Lauf-Ordner.

Aufruf:
  python visualize.py [run_dir]    # ohne Argument: neuester Lauf unter
                                    # results/cell_vs_edge_qa/
"""
import sys
import json
import math
from pathlib import Path

import numpy as np
import matplotlib
matplotlib.use("Agg")  # non-interaktiv, nur Datei-Export
import matplotlib.pyplot as plt


def _logy_regression(ax, xs, ys, color):
    """Lineare Regression in (x, log10(y)) - auf log-y eine Gerade = exponentielles
    Wachstum TTS ~ 10^(a*x). Zeichnet die Fit-Linie und gibt (slope, r2) zurueck
    oder (None, None) bei zu wenig/entarteten Punkten."""
    if len(xs) < 2 or len(set(xs)) < 2:
        return None, None
    lx = np.asarray(xs, float)
    ly = np.log10(np.asarray(ys, float))
    slope, intercept = np.polyfit(lx, ly, 1)
    pred = slope * lx + intercept
    ss_res = float(np.sum((ly - pred) ** 2))
    ss_tot = float(np.sum((ly - ly.mean()) ** 2))
    r2 = 1.0 - ss_res / ss_tot if ss_tot > 0 else float("nan")
    xline = np.linspace(lx.min(), lx.max(), 100)
    ax.plot(xline, 10 ** (slope * xline + intercept), "--", color=color,
            linewidth=1.6, alpha=0.9)
    return slope, r2

ROOT = Path(__file__).resolve().parent.parent.parent
RESULTS = ROOT / "results" / "cell_vs_edge_qa"

# Feste, gut unterscheidbare Encoding-Farben (colorblind-tauglich).
ENC_COLOR = {"cell": "#0072B2", "edge": "#D55E00"}

# (titel, pfad, log-y?). Ein Panel pro Eintrag.
PANELS = [
    ("Erfolgsrate", ("aggregate", "success_rate"), False),
    ("Approximation-Ratio (best)", ("aggregate", "approximation_ratio_best"), False),
    ("p_gs (read-level)", ("aggregate", "ground_state_probability_read_level"), False),
    ("max Kettenlaenge", ("embedding", "max_chain_length"), False),
    ("Chain-Break (max, mittel)", ("aggregate", "mean_chain_break_fraction_max"), False),
    ("phys. Qubits", ("embedding", "physical_qubits"), False),
    ("TTS_99 QPU [s]", ("aggregate", "tts_99_to_solution_qpu_seconds"), True),
    ("Variablen (nach Fixing)", ("qubo", "num_variables_after_fixing"), False),
]


def _dig(block, path):
    cur = block
    for k in path:
        if not isinstance(cur, dict):
            return None
        cur = cur.get(k)
    return cur


def latest_run_dir():
    cands = [p for p in RESULTS.glob("*") if (p / "summary.json").exists()]
    if not cands:
        return None
    return sorted(cands, key=lambda p: p.name)[-1]


def visualize(run_dir):
    summary = json.loads((run_dir / "summary.json").read_text(encoding="utf-8"))
    encodings = summary["metadata"]["encodings"]
    results = summary["results"]
    order = summary["instances_sorted_by_hardness"]
    n = len(order)
    x = list(range(n))
    width = 0.8 / max(1, len(encodings))

    n_panels = len(PANELS)
    ncols = 2
    nrows = (n_panels + ncols - 1) // ncols
    fig, axes = plt.subplots(nrows, ncols, figsize=(7 * ncols, 3.2 * nrows))
    axes = axes.flatten()

    for ax, (title, path, logy) in zip(axes, PANELS):
        for j, enc in enumerate(encodings):
            vals, missing = [], []
            for name in order:
                v = _dig(results.get(name, {}).get(enc, {}), path)
                vals.append(0.0 if v is None else float(v))
                missing.append(v is None)
            offs = [xi + (j - (len(encodings) - 1) / 2) * width for xi in x]
            bars = ax.bar(offs, vals, width, label=enc,
                          color=ENC_COLOR.get(enc), edgecolor="black",
                          linewidth=0.4)
            # n/a-Balken markieren (kein Wert / nicht loesbar bzw. kein theo_min)
            for b, miss in zip(bars, missing):
                if miss:
                    b.set_hatch("//")
                    b.set_alpha(0.35)
        ax.set_title(title, fontsize=11)
        ax.set_xticks(x)
        ax.set_xticklabels(order, rotation=45, ha="right", fontsize=8)
        ax.grid(axis="y", alpha=0.3)
        if logy:
            ax.set_yscale("log")
        ax.legend(fontsize=8)

    for ax in axes[n_panels:]:
        ax.axis("off")

    fig.suptitle(
        "cell vs edge (QA) - Instanzen nach Haerte aufsteigend  "
        f"[{run_dir.name}]", fontsize=13)
    fig.tight_layout(rect=[0, 0, 1, 0.97])
    out = run_dir / "cell_vs_edge_overview.png"
    fig.savefig(out, dpi=140)
    plt.close(fig)
    print(f"Plot: {out}")
    return out


def _sat_effort_by_name():
    """SAT-Haerte (Glucose3) je Instanz aus instance_hardness.json: bevorzugt
    deterministische Propagations (sat_effort), sonst Laufzeit-Median."""
    hpath = RESULTS / "instance_hardness.json"
    sat = {}
    if not hpath.exists():
        return sat, None
    hd = json.loads(hpath.read_text(encoding="utf-8"))
    label = "SAT-Effort Glucose3 (Propagations)"
    for e in hd.get("instances", []):
        eff = e.get("sat_effort")
        if isinstance(eff, dict) and eff.get("propagations") is not None:
            sat[e["name"]] = eff["propagations"]
        else:
            rt = e.get("sat_runtime_seconds")
            v = rt.get("median") if isinstance(rt, dict) else rt
            if v is not None:
                sat[e["name"]] = v
                label = "SAT-Laufzeit Glucose3 [s] (Median)"
    return sat, label


def plot_tts_vs_sat(run_dir):
    """Scatter TTS_99(QPU) ueber der encoding-UNABHAENGIGEN SAT-Haerte; cell und
    edge als zwei farbige Serien im selben Plot. Instanzen ohne loesbaren TTS
    (Erfolg 0 -> TTS=inf) werden ausgelassen."""
    summary = json.loads((run_dir / "summary.json").read_text(encoding="utf-8"))
    encodings = summary["metadata"]["encodings"]
    results = summary["results"]
    order = summary["instances_sorted_by_hardness"]
    sat, xlabel = _sat_effort_by_name()
    if not sat:
        print("[!] instance_hardness.json fehlt -> TTS-vs-SAT-Plot uebersprungen")
        return None

    fig, ax = plt.subplots(figsize=(8.5, 5.5))
    omitted = 0
    for enc in encodings:
        xs, ys = [], []
        for name in order:
            x = sat.get(name)
            y = _dig(results.get(name, {}).get(enc, {}),
                     ("aggregate", "tts_99_to_solution_qpu_seconds"))
            if x is None or y is None or not math.isfinite(y) or y <= 0:
                omitted += (y is not None)
                continue
            xs.append(x)
            ys.append(y)
        color = ENC_COLOR.get(enc)
        slope, r2 = _logy_regression(ax, xs, ys, color)
        lbl = enc if slope is None else f"{enc} (Fit R²={r2:.2f})"
        ax.scatter(xs, ys, label=lbl, color=color,
                   edgecolor="black", linewidth=0.5, s=55, alpha=0.85)
    ax.set_xlabel(xlabel)
    ax.set_ylabel("TTS_99 zur Loesung, QPU [s]")
    ax.set_yscale("log")
    ax.grid(True, which="both", alpha=0.3)
    ax.legend(title="Encoding")
    ax.set_title(f"TTS_99 (QPU) vs SAT-Haerte - cell vs edge  [{run_dir.name}]"
                 + (f"\n({omitted} Punkte mit Erfolg=0/TTS=inf ausgelassen)"
                    if omitted else ""))
    out = run_dir / "cell_vs_edge_tts_vs_sat.png"
    fig.tight_layout()
    fig.savefig(out, dpi=140)
    plt.close(fig)
    print(f"Plot: {out}")
    return out


# --- TTS-Korrelations-Panel (gemeinsame Mechanik fuer alle vier Achsen) -------

def _pearson_logy(xs, ys):
    """Pearson-Korrelation + lineare Regression in (x, log10 y). log-y, weil TTS
    exponentiell mit der Haerte waechst -> eine Gerade dort = exp. Wachstum.
    Gibt (slope, intercept, r, r2) oder (None, None, None, None), wenn x keine
    Streuung hat (Korrelation/Regression dann undefiniert)."""
    if len(xs) < 3 or len(set(xs)) < 2:
        return None, None, None, None
    lx = np.asarray(xs, float)
    ly = np.log10(np.asarray(ys, float))
    if lx.std() == 0:
        return None, None, None, None
    slope, intercept = np.polyfit(lx, ly, 1)
    r = float(np.corrcoef(lx, ly)[0, 1])
    return float(slope), float(intercept), r, r * r


def _jitter(xs, enc_idx, n_enc, span):
    """Deterministischer kleiner Versatz NUR fuer die Darstellung (Regression/
    Korrelation laufen auf den echten x): konstanter Encoding-Offset trennt die
    Serien, etwas Rauschen entzerrt uebereinanderliegende Punkte (z.B. gleiche
    ganzzahlige max_chain)."""
    if not xs or span <= 0:
        return np.asarray(xs, float)
    off = (enc_idx - (n_enc - 1) / 2.0) * span * 0.018
    rng = np.random.default_rng(20260612 + enc_idx)
    noise = (rng.random(len(xs)) - 0.5) * span * 0.02
    return np.asarray(xs, float) + off + noise


def _corr_panel(ax, series, xlabel):
    """Ein Korrelations-Panel: TTS_99(QPU, log) ueber xlabel, je Encoding eine
    Serie mit Streupunkten + Regressionsgerade + r/R² in der Legende.
    series = [(enc, color, xs, ys)] mit echten (ungejitterten) Werten."""
    allx = [x for _, _, xs, _ in series for x in xs]
    span = (max(allx) - min(allx)) if len(set(allx)) > 1 else 0.0
    degenerate = True
    for i, (enc, color, xs, ys) in enumerate(series):
        if not xs:
            continue
        slope, inter, r, r2 = _pearson_logy(xs, ys)
        if slope is not None:
            degenerate = False
            xline = np.linspace(min(xs), max(xs), 100)
            ax.plot(xline, 10 ** (slope * xline + inter), "--", color=color,
                    linewidth=1.7, alpha=0.9, zorder=2)
            lbl = f"{enc}  (r={r:+.2f}, R²={r2:.2f}, n={len(xs)})"
        else:
            lbl = f"{enc}  (n={len(xs)}, x ohne Streuung)"
        ax.scatter(_jitter(xs, i, len(series), span), ys, label=lbl, color=color,
                   edgecolor="black", linewidth=0.5, s=58, alpha=0.8, zorder=3)
    ax.set_xlabel(xlabel)
    ax.set_ylabel("TTS_99 zur Loesung, QPU [s]")
    ax.set_yscale("log")
    ax.grid(True, which="both", alpha=0.3)
    ax.legend(fontsize=8, framealpha=0.9)
    if degenerate:
        ax.text(0.5, 0.95, "keine x-Streuung -> keine sinnvolle Regression",
                transform=ax.transAxes, ha="center", va="top", fontsize=8,
                color="#888", style="italic")


# (Panel-Titel, x-Wert-Quelle). "sat" = aus instance_hardness.json, sonst Pfad
# in den per-(Instanz,Encoding)-Ergebnissen. y ist immer TTS_99(QPU).
CORR_PANELS = [
    ("TTS vs SAT-Haerte", "sat", None),
    ("TTS vs max Kettenlaenge", ("embedding", "max_chain_length"), None),
    ("TTS vs phys. Qubits (eingebettet)", ("embedding", "physical_qubits"), None),
    ("TTS vs Chain-Break-Fraction", ("aggregate", "mean_chain_break_fraction_max"),
     100.0),  # Bruch -> Prozent
]
_TTS = ("aggregate", "tts_99_to_solution_qpu_seconds")


def plot_tts_correlations(run_dir):
    """2x2-Figur: TTS_99(QPU) gegen vier Haerte-/Embedding-Achsen (SAT-Effort,
    max_chain, phys. Qubits, Chain-Break-Fraction), je Encoding mit Pearson-r und
    log-linearer Regression. Punkte ohne loesbares TTS (Erfolg 0 -> inf) raus."""
    summary = json.loads((run_dir / "summary.json").read_text(encoding="utf-8"))
    encodings = summary["metadata"]["encodings"]
    results = summary["results"]
    order = summary["instances_sorted_by_hardness"]
    sat, sat_label = _sat_effort_by_name()

    fig, axes = plt.subplots(2, 2, figsize=(14, 9.5))
    axes = axes.flatten()
    for ax, (title, xkey, xscale) in zip(axes, CORR_PANELS):
        if xkey == "sat" and not sat:
            ax.text(0.5, 0.5, "instance_hardness.json fehlt",
                    transform=ax.transAxes, ha="center", va="center")
            ax.set_title(title, fontsize=12)
            continue
        xlabel = sat_label if xkey == "sat" else title.split(" vs ")[-1]
        if xkey == ("aggregate", "mean_chain_break_fraction_max"):
            xlabel += " (mean max) [%]"
        series = []
        for enc in encodings:
            xs, ys = [], []
            for name in order:
                blk = results.get(name, {}).get(enc, {})
                y = _dig(blk, _TTS)
                if y is None or not math.isfinite(y) or y <= 0:
                    continue
                x = sat.get(name) if xkey == "sat" else _dig(blk, xkey)
                if x is None:
                    continue
                xs.append(float(x) * (xscale or 1.0))
                ys.append(float(y))
            series.append((enc, ENC_COLOR.get(enc), xs, ys))
        _corr_panel(ax, series, xlabel)
        ax.set_title(title, fontsize=12)

    fig.suptitle(f"TTS_99 (QPU) vs Haerte-/Embedding-Metriken - cell vs edge  "
                 f"[{run_dir.name}]", fontsize=14)
    fig.tight_layout(rect=[0, 0, 1, 0.97])
    out = run_dir / "cell_vs_edge_tts_correlations.png"
    fig.savefig(out, dpi=140)
    plt.close(fig)
    print(f"Plot: {out}")
    return out


def main():
    run_dir = Path(sys.argv[1]) if len(sys.argv) > 1 else latest_run_dir()
    if run_dir is None or not (run_dir / "summary.json").exists():
        print("[X] keine summary.json gefunden. Aufruf: python visualize.py [run_dir]")
        sys.exit(1)
    visualize(run_dir)
    plot_tts_vs_sat(run_dir)
    plot_tts_correlations(run_dir)


if __name__ == "__main__":
    main()

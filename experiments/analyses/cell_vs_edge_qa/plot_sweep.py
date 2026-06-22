"""plot_sweep - Metrik vs Annealing-Zeit aus einem anneal_time_sweep-Lauf (0 QPU).

Liest results/anneal_time_sweep/<lauf>/summary.json und zeichnet pro Metrik einen
Plot OHNE Titel (Beschriftung kommt in LaTeX), beide Encodings als Serien.
Speichert in den Lauf-Ordner UND in den Thesis-pictures-Ordner.

Erzeugt:
  anneal_success_<name>.png      Erfolgsrate vs Anneal-Zeit (+ Wilson-95%-CI)
  anneal_violations_<name>.png   mittlere Verstoesse/Run vs Anneal-Zeit
  anneal_tts_<name>.png          TTS_99(QPU) vs Anneal-Zeit (wie im Hauptlauf)

Aufruf:
  python plot_sweep.py results/anneal_time_sweep/<lauf>
  python plot_sweep.py            # nimmt den neuesten Lauf
"""
import sys
import glob
import json
import statistics
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent.parent
SRC = ROOT / "src"
PICTURES_DIR = (ROOT.parent / "bachelor_thesis" / "mdsg_latex_10062012" /
                "text" / "pictures")

COLORS = {"cell": "#d62728", "edge": "#1f77b4"}
MARKERS = {"cell": "o", "edge": "s"}


def _latest_run():
    runs = sorted(glob.glob(str(ROOT / "results" / "anneal_time_sweep" / "*")))
    return Path(runs[-1]) if runs else None


def _mean_violations(point):
    return statistics.mean(r["n_violations"] for r in point["per_run"])


# Verstoss-Kategorien (other = immer 0 im Pool -> weggelassen) + feste Farben.
VIOL_CATS = ["coverage", "endpoint", "degree", "cycle"]
CAT_COLORS = {"coverage": "#2ca02c", "endpoint": "#ff7f0e",
              "degree": "#9467bd", "cycle": "#8c564b"}
# Encoding-Stil: cell durchgezogen/gefuellt, edge gestrichelt/offen.
ENC_STYLE = {"cell": dict(linestyle="-", marker="o", fillstyle="full"),
             "edge": dict(linestyle="--", marker="s", fillstyle="none")}


def _mean_cat(point, cat):
    return statistics.mean(r["violation_categories"].get(cat, 0)
                           for r in point["per_run"])


def _save(fig, run_dir, fname):
    out = run_dir / fname
    fig.savefig(out, dpi=160, facecolor="white")
    print(f"Plot: {out}")
    try:
        PICTURES_DIR.mkdir(parents=True, exist_ok=True)
        fig.savefig(PICTURES_DIR / fname, dpi=160, facecolor="white")
        print(f"Plot: {PICTURES_DIR / fname}")
    except Exception as e:
        print(f"  [!] Kopie in pictures/ fehlgeschlagen: {e}")


def main():
    run_dir = Path(sys.argv[1]) if len(sys.argv) > 1 else _latest_run()
    if run_dir is None or not (run_dir / "summary.json").exists():
        print("[X] kein summary.json gefunden.")
        sys.exit(1)
    d = json.loads((run_dir / "summary.json").read_text(encoding="utf-8"))
    name = d["metadata"]["instance"]
    encodings = d["metadata"]["encodings"]
    res = d["results"]

    sys.path.insert(0, str(SRC))
    try:
        import theme
        theme.apply()
    except Exception:
        pass
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    # --- 1. Erfolgsrate vs Anneal-Zeit (mit Wilson-CI) ---
    fig, ax = plt.subplots(figsize=(7, 4.5))
    for enc in encodings:
        sweep = res.get(enc, {}).get("sweep", [])
        if not sweep:
            continue
        xs = [p["annealing_time_us"] for p in sweep]
        ys = [p["success_rate"] for p in sweep]
        ax.plot(xs, ys, marker=MARKERS[enc], color=COLORS[enc], label=enc,
                linewidth=1.8, markersize=6, markeredgecolor="black",
                markeredgewidth=0.5)
    ax.set_xscale("log")
    ax.set_xlabel("annealing time [us]")
    ax.set_ylabel("success rate")
    ax.set_ylim(-0.05, 1.05)
    ax.grid(True, which="both", linestyle=":", linewidth=0.6, alpha=0.6)
    ax.legend(frameon=True)
    fig.tight_layout()
    _save(fig, run_dir, f"anneal_success_{name}.png")
    plt.close(fig)

    # --- 2. mittlere Verstoesse/Run vs Anneal-Zeit ---
    fig, ax = plt.subplots(figsize=(7, 4.5))
    for enc in encodings:
        sweep = res.get(enc, {}).get("sweep", [])
        if not sweep:
            continue
        xs = [p["annealing_time_us"] for p in sweep]
        ys = [_mean_violations(p) for p in sweep]
        ax.plot(xs, ys, marker=MARKERS[enc], color=COLORS[enc], label=enc,
                linewidth=1.8, markersize=6, markeredgecolor="black",
                markeredgewidth=0.5)
    ax.set_xscale("log")
    ax.set_xlabel("annealing time [us]")
    ax.set_ylabel("mean violations per run")
    ax.set_ylim(bottom=0)
    ax.grid(True, which="both", linestyle=":", linewidth=0.6, alpha=0.6)
    ax.legend(frameon=True)
    fig.tight_layout()
    _save(fig, run_dir, f"anneal_violations_{name}.png")
    plt.close(fig)

    # --- 2b. Verstoesse PRO KATEGORIE vs Anneal-Zeit (cell + edge in EINEM Plot) ---
    # endpoint + degree zusammengefasst (= Grad-/Nachbarschafts-Constraint,
    # H_deg fuer d=1 an Terminals UND d=2 innen); cycle weggelassen (CEGAR/post-hoc).
    from matplotlib.lines import Line2D
    GROUPS = {
        "coverage": (["coverage"], "#2ca02c"),
        "degree": (["endpoint", "degree"], "#9467bd"),
    }
    fig, ax = plt.subplots(figsize=(8, 5))
    for enc in encodings:
        sweep = res.get(enc, {}).get("sweep", [])
        if not sweep:
            continue
        xs = [p["annealing_time_us"] for p in sweep]
        for label, (cats, color) in GROUPS.items():
            ys = [sum(_mean_cat(p, c) for c in cats) for p in sweep]
            ax.plot(xs, ys, color=color, linewidth=1.7, markersize=5,
                    markeredgecolor=color, markeredgewidth=1.0, **ENC_STYLE[enc])
    ax.set_xscale("log")
    ax.set_xlabel("annealing time [us]")
    ax.set_ylabel("mean violations per run")
    ax.set_ylim(bottom=0)
    ax.grid(True, which="both", linestyle=":", linewidth=0.6, alpha=0.6)
    # Zwei Legenden: Kategorie (Farbe) + Encoding (Linienstil).
    cat_handles = [Line2D([0], [0], color=clr, linewidth=2, label=lab)
                   for lab, (_c, clr) in GROUPS.items()]
    enc_handles = [Line2D([0], [0], color="black", label=e, **ENC_STYLE[e])
                   for e in encodings]
    leg1 = ax.legend(handles=cat_handles, title="violation", loc="upper right",
                     frameon=True)
    ax.add_artist(leg1)
    ax.legend(handles=enc_handles, title="encoding", loc="center right",
              frameon=True)
    fig.tight_layout()
    _save(fig, run_dir, f"anneal_violations_by_cat_{name}.png")
    plt.close(fig)

    # --- 2c. GESAMT + coverage + degree vs Anneal-Zeit (cell + edge, EIN Plot) ---
    from matplotlib.lines import Line2D as _L2D
    SERIES = {  # label -> (cat-Liste oder None=gesamt, Farbe)
        "total": (None, "#333333"),
        "coverage": (["coverage"], "#2ca02c"),
        "degree": (["endpoint", "degree"], "#9467bd"),
    }
    fig, ax = plt.subplots(figsize=(8, 5))
    for enc in encodings:
        sweep = res.get(enc, {}).get("sweep", [])
        if not sweep:
            continue
        xs = [p["annealing_time_us"] for p in sweep]
        for label, (cats, color) in SERIES.items():
            if cats is None:
                ys = [_mean_violations(p) for p in sweep]
            else:
                ys = [sum(_mean_cat(p, c) for c in cats) for p in sweep]
            ax.plot(xs, ys, color=color, linewidth=1.7, markersize=5,
                    markeredgecolor=color, markeredgewidth=1.0, **ENC_STYLE[enc])
    ax.set_xscale("log")
    ax.set_xlabel("annealing time [us]")
    ax.set_ylabel("mean violations per run")
    ax.set_ylim(bottom=0)
    ax.grid(True, which="both", linestyle=":", linewidth=0.6, alpha=0.6)
    cat_handles = [_L2D([0], [0], color=clr, linewidth=2, label=lab)
                   for lab, (_c, clr) in SERIES.items()]
    enc_handles = [_L2D([0], [0], color="black", label=e, **ENC_STYLE[e])
                   for e in encodings]
    leg1 = ax.legend(handles=cat_handles, title="violation", loc="upper right",
                     frameon=True)
    ax.add_artist(leg1)
    ax.legend(handles=enc_handles, title="encoding", loc="center right",
              frameon=True)
    fig.tight_layout()
    _save(fig, run_dir, f"anneal_violations_combined_{name}.png")
    plt.close(fig)

    # --- 3. TTS_99(QPU) vs Anneal-Zeit (log-log) ---
    fig, ax = plt.subplots(figsize=(7, 4.5))
    for enc in encodings:
        sweep = res.get(enc, {}).get("sweep", [])
        pts = [(p["annealing_time_us"], p["tts_99_qpu_seconds"]) for p in sweep
               if p["tts_99_qpu_seconds"] is not None]
        if pts:
            xs, ys = zip(*pts)
            ax.plot(xs, ys, marker=MARKERS[enc], color=COLORS[enc], label=enc,
                    linewidth=1.8, markersize=6, markeredgecolor="black",
                    markeredgewidth=0.5)
    ax.set_xscale("log")
    ax.set_yscale("log")
    ax.set_xlabel("annealing time [us]")
    ax.set_ylabel("TTS$_{99}$ (QPU) [s]")
    ax.grid(True, which="both", linestyle=":", linewidth=0.6, alpha=0.6)
    ax.legend(frameon=True)
    fig.tight_layout()
    _save(fig, run_dir, f"anneal_tts_{name}.png")
    plt.close(fig)


if __name__ == "__main__":
    main()

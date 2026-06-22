"""make_square_grid - quadratische Varianten der Sweep-/Merged-Plots fuer 2x2-Raster.

Erzeugt je 5.5x5.5 (quadratisch, OHNE Titel) die Plots, die in Overleaf zu zwei
2x2-Figuren zusammengesetzt werden. Suffix '_sq', damit die breiten Original-Plots
erhalten bleiben. Speichert in den jeweiligen Lauf-Ordner UND Thesis-pictures.

  Anneal-Sweep (Instanz v19):  anneal_success_v19_sq, anneal_tts_v19_sq,
                               anneal_violations_combined_v19_sq, anneal_aux_breaks_v19_sq
  Merged (66 Instanzen):       success_rate_vs_instance_sq, tts_vs_instance_sq,
                               max_chain_vs_instance_sq, qubits_vs_instance_sq
  (Merged quadratisch: ohne Einzel-Instanz-Labels -> nur sortierte Kurve + Achsentext.)

Aufruf: python make_square_grid.py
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
FS = (5.5, 5.5)
ENC_COLORS = {"cell": "#d62728", "edge": "#1f77b4"}
ENC_MARKERS = {"cell": "o", "edge": "s"}
ENC_STYLE = {"cell": dict(linestyle="-", marker="o", fillstyle="full"),
             "edge": dict(linestyle="--", marker="s", fillstyle="none")}


def _save(fig, run_dir, fname):
    fig.savefig(run_dir / fname, dpi=160, facecolor="white")
    print(f"Plot: {run_dir / fname}")
    try:
        PICTURES_DIR.mkdir(parents=True, exist_ok=True)
        fig.savefig(PICTURES_DIR / fname, dpi=160, facecolor="white")
        print(f"Plot: {PICTURES_DIR / fname}")
    except Exception as e:
        print(f"  [!] pictures/ fehlgeschlagen: {e}")


def _latest(pattern):
    hits = sorted(glob.glob(str(ROOT / "results" / pattern)))
    return Path(hits[-1]) if hits else None


def _mean_cat(p, cat):
    return statistics.mean(r["violation_categories"].get(cat, 0)
                           for r in p["per_run"])


def _mean_viol(p):
    return statistics.mean(r["n_violations"] for r in p["per_run"])


def _disp(n, per):
    if "x" in n.split("_")[0]:
        return n
    i = per.get("instance", {})
    w, h = i.get("grid_width"), i.get("grid_height")
    return f"{w}x{h}_{n}" if w and h else n


def anneal_plots(plt, run_dir, name, res, encs):
    # success
    fig, ax = plt.subplots(figsize=FS)
    for e in encs:
        sw = res.get(e, {}).get("sweep", [])
        if not sw:
            continue
        xs = [p["annealing_time_us"] for p in sw]
        ys = [p["success_rate"] for p in sw]
        ax.plot(xs, ys, marker=ENC_MARKERS[e], color=ENC_COLORS[e], label=e,
                linewidth=1.6, markersize=5, markeredgecolor="black",
                markeredgewidth=0.4)
    ax.set_xscale("log")
    ax.set_xlabel("annealing time [us]")
    ax.set_ylabel("success rate")
    ax.set_ylim(-0.05, 1.05)
    ax.grid(True, which="both", linestyle=":", linewidth=0.6, alpha=0.6)
    ax.legend(frameon=True)
    fig.tight_layout()
    _save(fig, run_dir, f"anneal_success_{name}_sq.png")
    plt.close(fig)

    # tts
    fig, ax = plt.subplots(figsize=FS)
    for e in encs:
        sw = res.get(e, {}).get("sweep", [])
        pts = [(p["annealing_time_us"], p["tts_99_qpu_seconds"]) for p in sw
               if p.get("tts_99_qpu_seconds") is not None]
        if pts:
            xs, ys = zip(*pts)
            ax.plot(xs, ys, marker=ENC_MARKERS[e], color=ENC_COLORS[e], label=e,
                    linewidth=1.6, markersize=5, markeredgecolor="black",
                    markeredgewidth=0.4)
    ax.set_xscale("log")
    ax.set_yscale("log")
    ax.set_xlabel("annealing time [us]")
    ax.set_ylabel("TTS$_{99}$ (QPU) [s]")
    ax.grid(True, which="both", linestyle=":", linewidth=0.6, alpha=0.6)
    ax.legend(frameon=True)
    fig.tight_layout()
    _save(fig, run_dir, f"anneal_tts_{name}_sq.png")
    plt.close(fig)

    # violations total + coverage + degree
    from matplotlib.lines import Line2D
    SERIES = {"total": (None, "#333333"),
              "coverage": (["coverage"], "#2ca02c"),
              "degree": (["endpoint", "degree"], "#9467bd")}
    fig, ax = plt.subplots(figsize=FS)
    for e in encs:
        sw = res.get(e, {}).get("sweep", [])
        if not sw:
            continue
        xs = [p["annealing_time_us"] for p in sw]
        for lab, (cats, clr) in SERIES.items():
            ys = ([_mean_viol(p) for p in sw] if cats is None
                  else [sum(_mean_cat(p, c) for c in cats) for p in sw])
            ax.plot(xs, ys, color=clr, linewidth=1.6, markersize=4,
                    markeredgecolor=clr, markeredgewidth=0.8, **ENC_STYLE[e])
    ax.set_xscale("log")
    ax.set_xlabel("annealing time [us]")
    ax.set_ylabel("mean violations per run")
    ax.set_ylim(bottom=0)
    ax.grid(True, which="both", linestyle=":", linewidth=0.6, alpha=0.6)
    ch = [Line2D([0], [0], color=c, linewidth=2, label=l)
          for l, (_x, c) in SERIES.items()]
    eh = [Line2D([0], [0], color="black", label=e, **ENC_STYLE[e]) for e in encs]
    leg = ax.legend(handles=ch, title="violation", loc="upper left", frameon=True,
                    fontsize=8)
    ax.add_artist(leg)
    ax.legend(handles=eh, title="encoding", loc="lower left", frameon=True,
              fontsize=8)
    fig.tight_layout()
    _save(fig, run_dir, f"anneal_violations_combined_{name}_sq.png")
    plt.close(fig)

    # (A) NUR total violations, cell + edge
    fig, ax = plt.subplots(figsize=FS)
    for e in encs:
        sw = res.get(e, {}).get("sweep", [])
        if not sw:
            continue
        xs = [p["annealing_time_us"] for p in sw]
        ax.plot(xs, [_mean_viol(p) for p in sw], marker=ENC_MARKERS[e],
                color=ENC_COLORS[e], linewidth=1.7, markersize=5,
                markeredgecolor="black", markeredgewidth=0.4, label=e)
    ax.set_xscale("log")
    ax.set_xlabel("annealing time [us]")
    ax.set_ylabel("mean total violations per run")
    ax.set_ylim(bottom=0)
    ax.grid(True, which="both", linestyle=":", linewidth=0.6, alpha=0.6)
    ax.legend(title="encoding", frameon=True)
    fig.tight_layout()
    _save(fig, run_dir, f"anneal_violations_total_{name}_sq.png")
    plt.close(fig)

    # (B) aufgeteilt: coverage + degree + cycle, cell + edge
    CATS = {"coverage": (["coverage"], "#2ca02c"),
            "degree": (["endpoint", "degree"], "#9467bd"),
            "cycle": (["cycle"], "#8c564b")}
    fig, ax = plt.subplots(figsize=FS)
    for e in encs:
        sw = res.get(e, {}).get("sweep", [])
        if not sw:
            continue
        xs = [p["annealing_time_us"] for p in sw]
        for lab, (cats, clr) in CATS.items():
            ys = [sum(_mean_cat(p, c) for c in cats) for p in sw]
            ax.plot(xs, ys, color=clr, linewidth=1.6, markersize=4,
                    markeredgecolor=clr, markeredgewidth=0.8, **ENC_STYLE[e])
    ax.set_xscale("log")
    ax.set_xlabel("annealing time [us]")
    ax.set_ylabel("mean violations per run")
    ax.set_ylim(bottom=0)
    ax.grid(True, which="both", linestyle=":", linewidth=0.6, alpha=0.6)
    ch = [Line2D([0], [0], color=c, linewidth=2, label=l)
          for l, (_x, c) in CATS.items()]
    eh = [Line2D([0], [0], color="black", label=e, **ENC_STYLE[e]) for e in encs]
    leg = ax.legend(handles=ch, title="violation", loc="upper right",
                    frameon=True, fontsize=8)
    ax.add_artist(leg)
    ax.legend(handles=eh, title="encoding", loc="center right", frameon=True,
              fontsize=8)
    fig.tight_layout()
    _save(fig, run_dir, f"anneal_violations_split_{name}_sq.png")
    plt.close(fig)


def aux_plot(plt, run_dir, name, res):
    fig, ax = plt.subplots(figsize=FS)
    if "cell" in res and res["cell"].get("sweep"):
        sw = res["cell"]["sweep"]
        xs = [p["annealing_time_us"] for p in sw]
        ys = [p["mean_aux_breaks"] for p in sw]
        ax.plot(xs, ys, marker="o", color="#d62728", linewidth=1.8, markersize=5,
                markeredgecolor="black", markeredgewidth=0.4,
                label=f"cell (#aux={res['cell'].get('num_aux')})")
    if "edge" in res and res["edge"].get("sweep"):
        xs = [p["annealing_time_us"] for p in res["edge"]["sweep"]]
        ax.plot(xs, [0] * len(xs), linestyle="--", color="#1f77b4", marker="s",
                markersize=4, markerfacecolor="none", markeredgecolor="#1f77b4",
                linewidth=1.5, label="edge (no aux)")
    ax.set_xscale("log")
    ax.set_xlabel("annealing time [us]")
    ax.set_ylabel("mean aux-breaks per run")
    ax.set_ylim(bottom=0)
    ax.grid(True, which="both", linestyle=":", linewidth=0.6, alpha=0.6)
    ax.legend(frameon=True)
    fig.tight_layout()
    _save(fig, run_dir, f"anneal_aux_breaks_{name}_sq.png")
    plt.close(fig)


def merged_plots(plt, run_dir, res, encs):
    def metric(blk, key):
        if not blk or blk.get("embedding_failed"):
            return None
        if key == "success_rate":
            return blk["aggregate"]["success_rate"]
        if key == "tts":
            return blk["aggregate"]["tts_99_to_solution_qpu_seconds"]
        if key == "max_chain":
            return blk["embedding"]["max_chain_length"]
        if key == "qubits":
            return blk["embedding"]["physical_qubits"]

    def make(key, ylabel, fname, ascending, logy=False):
        rows = []
        for n, per in res.items():
            vals = {e: metric(per.get(e), key) for e in encs}
            present = [v for v in vals.values() if v is not None]
            if not present:
                continue
            sk = (sum((v if v is not None else float("inf"))
                      for v in vals.values()) / len(vals) if key == "tts"
                  else sum(present) / len(present))
            rows.append((vals, sk))
        rows.sort(key=lambda t: t[1], reverse=not ascending)
        xs = range(len(rows))
        fig, ax = plt.subplots(figsize=FS)
        for e in encs:
            ys = [v[e] if v[e] is not None else float("nan") for v, _ in rows]
            ax.plot(xs, ys, marker=ENC_MARKERS[e], color=ENC_COLORS[e], label=e,
                    linewidth=1.4, markersize=3.5, markeredgecolor="black",
                    markeredgewidth=0.25)
        ax.set_xticks([])  # 66 Instanzen -> keine Einzel-Labels im Quadrat
        sortword = {"success_rate": "success rate", "tts": "TTS",
                    "max_chain": "max chain length",
                    "qubits": "physical qubits"}[key]
        ax.set_xlabel(f"instances (sorted by {sortword})")
        ax.set_ylabel(ylabel)
        ax.set_xlim(-0.6, len(rows) - 0.4)
        if logy:
            ax.set_yscale("log")
        else:
            ax.set_ylim(bottom=0)
        ax.grid(True, axis="y", which="both", linestyle=":", linewidth=0.6,
                alpha=0.6)
        ax.legend(title="encoding", frameon=True)
        fig.tight_layout()
        _save(fig, run_dir, fname)
        plt.close(fig)

    # success_rate + tts werden NICHT hier erzeugt -> plot_success_profile.py
    # macht die schoeneren, per-Encoding monoton sortierten Profile (sonst
    # ueberschreibt dieser Lauf die Profile mit der gemeinsamen Zickzack-Sortierung).
    make("max_chain", "max chain length", "max_chain_vs_instance_sq.png",
         ascending=True)
    make("qubits", "physical qubits", "qubits_vs_instance_sq.png",
         ascending=True)


def main():
    sys.path.insert(0, str(SRC))
    try:
        import theme
        theme.apply()
    except Exception:
        pass
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    # Anneal-Sweep (success/tts/violations)
    sweep_dir = None
    for h in sorted(glob.glob(str(ROOT / "results" / "anneal_time_sweep" / "v19_*")),
                    reverse=True):
        sweep_dir = Path(h)
        break
    if sweep_dir:
        d = json.loads((sweep_dir / "summary.json").read_text(encoding="utf-8"))
        anneal_plots(plt, sweep_dir, d["metadata"]["instance"], d["results"],
                     d["metadata"]["encodings"])
    else:
        print("[!] kein anneal_time_sweep/v19_*-Lauf gefunden.")

    # Aux-Sweep (falls schon fertig)
    aux_dir = _latest("anneal_time_sweep/aux_*")
    if aux_dir and (aux_dir / "summary.json").exists():
        d = json.loads((aux_dir / "summary.json").read_text(encoding="utf-8"))
        aux_plot(plt, aux_dir, d["metadata"]["instance"], d["results"])
    else:
        print("[i] aux-Sweep noch nicht da -> anneal_aux_breaks_*_sq spaeter "
              "erneut laufen lassen.")

    # Merged cell vs edge
    merged = ROOT / "results" / "cell_vs_edge_qa" / "merged_54plus12"
    if (merged / "summary.json").exists():
        d = json.loads((merged / "summary.json").read_text(encoding="utf-8"))
        merged_plots(plt, merged, d["results"],
                     d.get("metadata", {}).get("encodings", ["cell", "edge"]))
    else:
        print("[!] merged_54plus12 nicht gefunden.")


if __name__ == "__main__":
    main()

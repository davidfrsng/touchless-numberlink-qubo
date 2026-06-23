"""Limitations-Plot: projizierter QA-Erfolg vs Host-Konnektivitaet, SA als
konnektivitaets-unabhaengige Referenz.

Datenlage: das multitopo-Teil von limitations_edge hat OFFLINE pro Host-Graph
(Chimera/Pegasus/Zephyr/FullyConnected) nur die max_chain je Instanz - KEINEN
gemessenen QA-Erfolg (real lief QA nur auf Zephyr/Advantage2). Der QA-Erfolg pro
Topologie wird daher PROJIZIERT: jede per-Host-max_chain wird durch die in
sa_vs_qa GEMESSENE Beziehung success(max_chain) abgebildet und ueber die
Instanzen gemittelt. SA hat kein Embedding -> Erfolg konnektivitaets-unabhaengig
(flache Linie, gemessener SA-Mittelwert aus sa_vs_qa).

Output: results/limitations_edge/<latest>/connectivity_success.png (quadratisch,
beschriftete Achsen, kein Titel).
"""
import glob
import json
import statistics
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parent.parent.parent.parent
SA_C, QA_C = "#4c72b0", "#dd8452"


def empirical_success_curve():
    """success(max_chain) + SA-Mittelwert aus dem neuesten sa_vs_qa-Lauf."""
    sp = sorted(glob.glob(str(ROOT / "results" / "sa_vs_qa" / "*" / "summary.json")))
    sp = [s for s in sp if "2026-06-13" not in s]
    res = json.loads(Path(sp[-1]).read_text(encoding="utf-8"))["results"]
    by_mc, sa_succ = {}, []
    for r in res.values():
        mc = r["qa"]["embedding"]["max_chain_length"]
        by_mc.setdefault(mc, []).append(r["qa"]["aggregate"]["success_rate"])
        sa_succ.append(r["sa"]["aggregate"]["success_rate"])
    curve = {mc: statistics.mean(v) for mc, v in by_mc.items()}
    return curve, statistics.mean(sa_succ)


def project(mc, curve):
    if mc is None:        # nicht embeddbar -> QA kann nicht laufen
        return 0.0
    if mc <= 2:
        return 1.0
    return curve.get(mc, 0.0)   # mc>=4 (und nicht gemessene) -> 0


def main():
    curve, sa_mean = empirical_success_curve()
    run = sorted(glob.glob(str(ROOT / "results" / "limitations_edge" / "*" /
                           "summary.json")))[-1]
    run_dir = Path(run).parent
    mt = json.loads(Path(run).read_text(encoding="utf-8"))["multitopo"]
    inst, hosts = mt["instances"], mt["hosts"]

    real = [h for h in hosts if h["name"] != "FullyConnected"]
    degs, qa_proj = [], []
    for h in real:
        vals = []
        for r in inst:
            v = r["per_host"].get(h["name"], {})
            mc = v.get("max_chain") if v.get("embeddable") else None
            vals.append(project(mc, curve))
        degs.append(h["degree"])
        qa_proj.append(statistics.mean(vals))

    fig, ax = plt.subplots(figsize=(5.0, 5.0))
    ax.plot(degs, qa_proj, "-o", color=QA_C, ms=7, mec="black", mew=0.5, lw=2,
            label="QA (projected)", zorder=3)
    ax.axhline(sa_mean, color=SA_C, ls="--", lw=2,
               label="SA (connectivity-independent)")
    ax.axhline(1.0, color="grey", ls=":", lw=1.2)
    ax.annotate("fully-connected limit\n(chain length 1)", xy=(degs[-1], 1.0),
                xytext=(degs[0] + 1, 0.86), fontsize=8, color="grey")
    for name, x, y in zip([h["name"] for h in real], degs, qa_proj):
        ax.annotate(name, (x, y), textcoords="offset points", xytext=(0, 8),
                    ha="center", fontsize=8)
    ax.set_xlabel("host connectivity (qubit degree)")
    ax.set_ylabel("success rate")
    ax.set_ylim(-0.05, 1.08)
    ax.set_xlim(degs[0] - 1.5, degs[-1] + 2.5)
    ax.set_xticks(degs)
    ax.legend(loc="center right", frameon=True)
    ax.grid(True, alpha=0.3)
    fig.tight_layout()
    out = run_dir / "connectivity_success.png"
    fig.savefig(out, dpi=160)
    plt.close(fig)
    print(f"gespeichert: {out}")
    print(f"  QA projected: {dict(zip([h['name'] for h in real], [round(v,3) for v in qa_proj]))}")
    print(f"  SA reference (flat): {sa_mean:.3f}")


if __name__ == "__main__":
    main()

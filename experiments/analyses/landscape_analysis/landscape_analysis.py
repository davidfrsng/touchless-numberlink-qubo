"""Energielandschafts-Analyse: schmale-hohe vs breite Barrieren.

Heuristik:
  - QA-Tunneling-Vorteil bei kleinem d (Hamming-Distanz zwischen Minima)
    UND großem h (Barrierenhöhe), weil Tunnelrate ~ exp(-d·√h).
  - SA-thermisch bei großem d (egal wie hoch h, viele Bit-Flips brauchen
    sequenzielle Akzeptanzen) — Rate ~ exp(-h/T) pro Schritt, aber
    insgesamt aufwendiger bei breiten Mulden mit niedrigen Barrieren.

Schritte:
  1. SA-Population sammeln → niederenergetische Konfigurationen.
  2. Pro Paar (s1, s2): Pfad-Barriere h via N zufällig geordneter
     Bit-Flip-Pfade, Distanz d = Hamming(s1, s2).
  3. Scatter d vs h; Heuristik-Vergleich ⟨h⟩ (SA-Cost) vs ⟨d·√h⟩
     (QA-Cost).

CAVEAT: Pfad-Sampling liefert OBERE Schranke der min-Barriere; echte
min-Barriere wäre Dijkstra über den Hamming-Graphen (exponentiell).
Tunneling-Indikator d·√h ist phänomenologisch — exakte QA-Scaling
benötigt instantanes Spektralgap.

Aufruf:
  python landscape_analysis.py [instance_path] [num_minima] [num_orderings]
"""
import sys
import json
import random
from datetime import datetime
from pathlib import Path
from itertools import combinations
import importlib.util

import numpy as np
import dimod
import matplotlib.pyplot as plt
from dwave.samplers import SimulatedAnnealingSampler

ROOT = Path(__file__).resolve().parent.parent.parent.parent
SRC = ROOT / "src"
sys.path.insert(0, str(SRC / "sa"))
sys.path.insert(0, str(SRC))
from qubo import build_bqm_fixed, DEFAULT_ENCODING, ENCODINGS  # noqa: E402


RESULTS_DIR = ROOT / "results" / "landscape_analysis"
RUN_DIR = RESULTS_DIR / datetime.now().strftime("%Y-%m-%d_%H-%M-%S")

# --qubo=cell|edge aus argv ziehen, Rest positional
ENCODING = next((a.split("=", 1)[1] for a in sys.argv[1:]
                 if a.startswith("--qubo=")), DEFAULT_ENCODING)
if ENCODING not in ENCODINGS:
    print(f"[X] Unbekanntes --qubo={ENCODING} (erlaubt: {ENCODINGS})")
    sys.exit(1)
_ARGS = [a for a in sys.argv[1:] if not a.startswith("--qubo=")]

INSTANCE = _ARGS[0] if len(_ARGS) > 0 else str(ROOT / "data" / "4x4" / "normal" / "v1")
NUM_MINIMA = int(_ARGS[1]) if len(_ARGS) > 1 else 25
NUM_ORDERINGS = int(_ARGS[2]) if len(_ARGS) > 2 else 15


def load_instance(arg):
    path = arg if arg.endswith(".py") else arg + ".py"
    spec = importlib.util.spec_from_file_location("inst", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def fix_endpoints(bqm, inst):
    for c, pts in inst.ENDPOINTS.items():
        for (x, y) in pts:
            v = inst.variable_index(x, y, c)
            if v in bqm.variables:
                bqm.fix_variable(v, 1)
            for c2 in range(inst.NUM_COLORS):
                if c2 != c:
                    v2 = inst.variable_index(x, y, c2)
                    if v2 in bqm.variables:
                        bqm.fix_variable(v2, 0)


def collect_minima(bqm, num_reads, sweeps=2000, seed=42):
    sset = SimulatedAnnealingSampler().sample(
        bqm, num_reads=num_reads, num_sweeps=sweeps, seed=seed)
    seen = {}
    for s, e in sset.data(['sample', 'energy']):
        key = tuple(sorted(s.items()))
        if key not in seen:
            seen[key] = (dict(s), float(e))
    return sorted(seen.values(), key=lambda x: x[1])


def path_barrier(bqm, s1, s2, num_orderings, rng):
    diff = [v for v in s1 if s1[v] != s2[v]]
    if not diff:
        return 0.0, 0
    e1, e2 = bqm.energy(s1), bqm.energy(s2)
    best_max = float('inf')
    for _ in range(num_orderings):
        order = list(diff)
        rng.shuffle(order)
        cur = dict(s1)
        max_e = max(e1, e2)
        for v in order:
            cur[v] = s2[v]
            e = bqm.energy(cur)
            if e > max_e:
                max_e = e
        if max_e < best_max:
            best_max = max_e
    return best_max, len(diff)


def main():
    print(f"Instanz: {INSTANCE}  (NUM_MINIMA={NUM_MINIMA}, "
          f"NUM_ORDERINGS={NUM_ORDERINGS})")
    inst = load_instance(INSTANCE)

    bqm = build_bqm_fixed(inst, encoding=ENCODING, A=50.0, B=20.0, M=300.0)
    print(f"Encoding: {ENCODING}")
    print(f"BQM: {len(bqm.variables)} Variablen, "
          f"{len(bqm.quadratic)} Terme\n")

    print("Sammle SA-Minima...")
    pop = collect_minima(bqm, num_reads=NUM_MINIMA * 2)
    minima = pop[:NUM_MINIMA]
    print(f"  {len(pop)} unique Konfigurationen, top {len(minima)} verwendet")
    print(f"  E-Range: [{minima[0][1]:.1f}, {minima[-1][1]:.1f}]\n")

    print("Berechne paarweise Barrieren...")
    rng = random.Random(0)
    distances, barriers, delta_es = [], [], []
    pairs = list(combinations(range(len(minima)), 2))
    for k, (i, j) in enumerate(pairs):
        (s1, e1), (s2, e2) = minima[i], minima[j]
        bmax, d = path_barrier(bqm, s1, s2, NUM_ORDERINGS, rng)
        if d == 0:
            continue
        h = bmax - min(e1, e2)
        distances.append(d)
        barriers.append(h)
        delta_es.append(abs(e1 - e2))
        if (k + 1) % max(1, len(pairs) // 10) == 0:
            print(f"  {k + 1}/{len(pairs)}")

    d_arr = np.array(distances, dtype=float)
    h_arr = np.array(barriers, dtype=float)
    de_arr = np.array(delta_es)

    # === Plot ===
    fig, ax = plt.subplots(1, 2, figsize=(12, 4.5))
    sc = ax[0].scatter(d_arr, h_arr, c=de_arr, cmap='viridis',
                       alpha=0.7, s=35)
    ax[0].set_xlabel("Hamming-Distanz d (Pfad-Breite)")
    ax[0].set_ylabel("Barrierenhöhe h")
    ax[0].set_title("Barrieren zwischen Minima-Paaren")
    plt.colorbar(sc, ax=ax[0], label="|ΔE| Endpunkte")

    sa_cost = h_arr
    qa_cost = d_arr * np.sqrt(np.maximum(h_arr, 0))
    ax[1].scatter(sa_cost, qa_cost, alpha=0.6, s=35)
    mx = max(sa_cost.max(), qa_cost.max())
    ax[1].plot([0, mx], [0, mx], 'r--', alpha=0.5,
               label="d·√h = h (Gleichstand)")
    ax[1].set_xlabel("SA-Cost ~ h")
    ax[1].set_ylabel("QA-Cost ~ d·√h")
    ax[1].set_title("Heuristik: QA vs SA pro Barriere")
    ax[1].legend()

    plt.tight_layout()
    RUN_DIR.mkdir(parents=True, exist_ok=True)
    out = RUN_DIR / f"landscape_{Path(INSTANCE).stem}.png"
    plt.savefig(out, dpi=120, bbox_inches='tight')
    plt.show()

    # === Zusammenfassung ===
    print("\n=== Zusammenfassung ===")
    print(f"Paare ausgewertet:        {len(d_arr)}")
    print(f"Median d (Pfadbreite):    {np.median(d_arr):.1f}")
    print(f"Median h (Barriere):      {np.median(h_arr):.1f}")
    print(f"⟨h⟩ (SA-Hürde):           {h_arr.mean():.2f}")
    print(f"⟨d·√h⟩ (QA-Tunnel-Hürde): {qa_cost.mean():.2f}")

    md, mh = np.median(d_arr), np.median(h_arr)
    nt = int(np.sum((d_arr <= md) & (h_arr >= mh)))
    ws = int(np.sum((d_arr > md) & (h_arr < mh)))
    print(f"\nBarrieren-Quadranten (Median-Split):")
    print(f"  schmal & hoch (QA-Vorteil): {nt} "
          f"({100 * nt / len(d_arr):.0f}%)")
    print(f"  breit  & flach (SA-OK):      {ws} "
          f"({100 * ws / len(d_arr):.0f}%)")

    if qa_cost.mean() < h_arr.mean():
        print("\n→ Tendenz: schmale-hohe Barrieren — QA-Tunneling potenziell "
              "im Vorteil.")
        tendency = "narrow_tall_qa_favored"
    else:
        print("\n→ Tendenz: breite Barrieren — SA-thermisch tendenziell "
              "ausreichend.")
        tendency = "wide_flat_sa_sufficient"

    summary = {
        "instance": INSTANCE,
        "encoding": ENCODING,
        "num_minima": NUM_MINIMA,
        "num_orderings": NUM_ORDERINGS,
        "n_pairs": int(len(d_arr)),
        "median_distance": float(np.median(d_arr)),
        "median_barrier": float(np.median(h_arr)),
        "mean_h_sa_cost": float(h_arr.mean()),
        "mean_dsqrth_qa_cost": float(qa_cost.mean()),
        "narrow_tall_count": nt,
        "wide_flat_count": ws,
        "tendency": tendency,
    }
    (RUN_DIR / "summary.json").write_text(
        json.dumps(summary, indent=2), encoding="utf-8")

    print(f"\nGespeichert: {out}")


if __name__ == "__main__":
    main()

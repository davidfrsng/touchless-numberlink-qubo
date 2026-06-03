"""QUBO-Builder mit Visualisierung.

Baut die QUBO für eine Instanz und visualisiert sie auf zwei Ebenen:

  1. **Q-Matrix-Heatmap** — zeigt Sparsity, Block-Struktur (Cell-Color
     vs. Aux-Variablen) und Magnitude der Penalty-Terme.
  2. **Coupling-Graph** — Knoten = Variablen, Kanten = quadratische
     Kopplungen (Farbe ~ |Q_ij|). Macht die topologische Struktur
     sichtbar, die der Sampler durchforscht.

Aufruf:
  python qubo_builder.py <instance_path> [A B M]

  Default: A=50, B=20, M=300 (wie sa_solver).
"""
import sys
import json
import importlib.util
from datetime import datetime
from pathlib import Path

import numpy as np
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parent.parent.parent.parent
SRC = ROOT / "src"
sys.path.insert(0, str(SRC / "sa"))
sys.path.insert(0, str(SRC))
from qubo import (  # noqa: E402
    build_qubo, qubo_stats, DEFAULT_ENCODING, ENCODINGS)

RESULTS_DIR = ROOT / "results" / "qubo_builder"
RUN_DIR = RESULTS_DIR / datetime.now().strftime("%Y-%m-%d_%H-%M-%S")


def load_instance(arg):
    path = arg if str(arg).endswith(".py") else str(arg) + ".py"
    spec = importlib.util.spec_from_file_location("inst", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def q_to_matrix(Q, n_vars):
    M = np.zeros((n_vars, n_vars))
    for (i, j), v in Q.items():
        M[i, j] = v
        if i != j:
            M[j, i] = v
    return M


def main():
    encoding = next((a.split("=", 1)[1] for a in sys.argv[1:]
                     if a.startswith("--qubo=")), DEFAULT_ENCODING)
    if encoding not in ENCODINGS:
        print(f"[X] Unbekanntes --qubo={encoding} (erlaubt: {ENCODINGS})")
        sys.exit(1)
    args = [a for a in sys.argv[1:] if not a.startswith("--qubo=")]

    if not args:
        print("Aufruf: python qubo_builder.py <instance_path> "
              "[A B M] [--qubo=cell|edge]")
        sys.exit(1)

    inst_arg = args[0]
    A = float(args[1]) if len(args) > 1 else 50.0
    B = float(args[2]) if len(args) > 2 else 20.0
    Mp = float(args[3]) if len(args) > 3 else 300.0

    inst = load_instance(inst_arg)
    print(f"Instanz: {inst_arg} "
          f"({inst.WIDTH}x{inst.HEIGHT}, {inst.NUM_COLORS} Farben) "
          f"[encoding={encoding}]")

    Q, next_aux = build_qubo(inst, encoding=encoding, A=A, B=B, M=Mp)
    stats = qubo_stats(inst, encoding=encoding, A=A, B=B, M=Mp)
    n_total = next_aux[0]
    n_aux = stats["num_aux_variables"]
    n_cell = n_total - n_aux  # logische Variablen (Cell- bzw. Edge-Vars)

    print(f"  Logische Variablen:    {n_cell}")
    print(f"  Aux-Variablen:         {n_aux}")
    print(f"  Variablen gesamt:      {n_total}")
    print(f"  QUBO-Terme:            {len(Q)}  "
          f"({100*len(Q)/(n_total*(n_total+1)/2):.1f}% Dichte)")

    Mmat = q_to_matrix(Q, n_total)
    print(f"  |Q_ij| Range:          [{np.abs(Mmat[Mmat!=0]).min():.1f}, "
          f"{np.abs(Mmat).max():.1f}]")

    fig, axes = plt.subplots(1, 2, figsize=(14, 6))

    # === (1) Heatmap der Q-Matrix ===
    vmax = np.abs(Mmat).max()
    im = axes[0].imshow(Mmat, cmap='RdBu_r', vmin=-vmax, vmax=vmax,
                        interpolation='nearest', aspect='equal')
    axes[0].axhline(n_cell - 0.5, color='black', lw=0.8, ls='--', alpha=0.5)
    axes[0].axvline(n_cell - 0.5, color='black', lw=0.8, ls='--', alpha=0.5)
    axes[0].set_title(f"Q-Matrix ({n_total}×{n_total})\n"
                      f"oben/links: Cell-Color | unten/rechts: Aux")
    axes[0].set_xlabel("Variable j")
    axes[0].set_ylabel("Variable i")
    plt.colorbar(im, ax=axes[0], fraction=0.046, label="$Q_{ij}$")

    # === (2) Coupling-Graph (nur off-diagonal) ===
    coords = []
    if encoding == "cell":
        for v_idx in range(n_total):
            if v_idx < n_cell:
                cell = v_idx // inst.NUM_COLORS
                c = v_idx % inst.NUM_COLORS
                x = cell % inst.WIDTH
                y = cell // inst.WIDTH
                angle = 2 * np.pi * c / inst.NUM_COLORS
                r = 0.25
                cx = x + 0.5 + r * np.cos(angle)
                cy = (inst.HEIGHT - 1 - y) + 0.5 + r * np.sin(angle)
            else:
                aux_i = v_idx - n_cell
                ang = 2 * np.pi * aux_i / max(1, n_aux)
                cx = inst.WIDTH + 1.5 + 1.2 * np.cos(ang)
                cy = inst.HEIGHT / 2 + 1.2 * np.sin(ang)
            coords.append((cx, cy))
    else:
        # Edge-Encoding: generisches Kreis-Layout (keine Zell-Semantik
        # pro Variable verfuegbar).
        R = max(inst.WIDTH, inst.HEIGHT) / 2 + 1.0
        for v_idx in range(n_total):
            ang = 2 * np.pi * v_idx / max(1, n_total)
            cx = inst.WIDTH / 2 + R * np.cos(ang)
            cy = inst.HEIGHT / 2 + R * np.sin(ang)
            coords.append((cx, cy))

    abs_max = max((abs(v) for (i, j), v in Q.items() if i != j), default=1.0)
    for (i, j), v in Q.items():
        if i == j or v == 0:
            continue
        x1, y1 = coords[i]
        x2, y2 = coords[j]
        a = min(0.6, abs(v) / abs_max)
        color = '#d63031' if v > 0 else '#0984e3'
        axes[1].plot([x1, x2], [y1, y2], color=color, alpha=a,
                     lw=0.5 + 1.5 * a, zorder=1)

    for v_idx, (cx, cy) in enumerate(coords):
        if v_idx < n_cell:
            c = v_idx % inst.NUM_COLORS
            col = inst.COLOR_HEX[c]
            axes[1].scatter(cx, cy, s=22, c=col, edgecolors='black',
                            linewidths=0.4, zorder=3)
        else:
            axes[1].scatter(cx, cy, s=14, c='#888888', marker='s',
                            edgecolors='black', linewidths=0.3, zorder=3)

    for y in range(inst.HEIGHT):
        for x in range(inst.WIDTH):
            axes[1].add_patch(plt.Rectangle(
                (x, inst.HEIGHT - 1 - y), 1, 1,
                fill=False, edgecolor='#cccccc', lw=0.5, zorder=0))

    axes[1].set_xlim(-0.5, inst.WIDTH + 3.5)
    axes[1].set_ylim(-0.5, max(inst.HEIGHT, 4) + 0.5)
    axes[1].set_aspect('equal')
    axes[1].axis('off')
    axes[1].set_title("Coupling-Graph\n(blau: $Q_{ij}<0$, "
                      "rot: $Q_{ij}>0$ | rechts: Aux)")

    plt.tight_layout()
    RUN_DIR.mkdir(parents=True, exist_ok=True)
    safe = Path(inst_arg).stem
    out = RUN_DIR / f"qubo_{safe}.png"
    plt.savefig(out, dpi=120, bbox_inches='tight')
    plt.show()
    plt.close(fig)

    nonzero = Mmat[Mmat != 0]
    summary = {
        "instance": inst_arg,
        "encoding": encoding,
        "weights": {"A": A, "B": B, "M": Mp},
        "n_cell_vars": int(n_cell),
        "n_aux_vars": int(n_aux),
        "n_total_vars": int(n_total),
        "n_qubo_terms": int(len(Q)),
        "density": len(Q) / (n_total * (n_total + 1) / 2),
        "abs_q_min": float(np.abs(nonzero).min()) if nonzero.size else 0.0,
        "abs_q_max": float(np.abs(Mmat).max()),
    }
    (RUN_DIR / "summary.json").write_text(
        json.dumps(summary, indent=2), encoding="utf-8")

    print(f"\nGespeichert: {out}")


if __name__ == "__main__":
    main()

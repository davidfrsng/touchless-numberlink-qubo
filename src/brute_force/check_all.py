"""All-in-One: Generieren + Brute-Force-Lösen + Klassifizieren + Visualisieren.

Aufruf: python check_all.py W H NUM_COLORS NUM_MULTI_VIS

NUM_MULTI_VIS: Anzahl Mehrfach-Lösungs-Instanzen, die am Ende geplottet
werden (0 = nichts anzeigen, max 30).

Speichert wie gewohnt nach
  alle_instanzen/{W}x{H}_{C}colors/{instances,solutions,classification}.json
und (falls NUM_MULTI_VIS > 0) nach
  images/multi_{config}.png
"""
import sys
import json
import time
import random
from collections import Counter
from pathlib import Path

# experiments/ in sys.path, damit visualize_multi importierbar ist
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from generate_instances import generate_all
from bruteforce_solve import solve_one
from visualize_multi import draw_grid
import matplotlib.pyplot as plt

MAX_VIS = 30


def main():
    if len(sys.argv) != 5:
        print("Aufruf: python check_all.py W H NUM_COLORS NUM_MULTI_VIS")
        sys.exit(1)
    W = int(sys.argv[1])
    H = int(sys.argv[2])
    C = int(sys.argv[3])
    num_vis = int(sys.argv[4])

    if 2 * C > W * H:
        print(f"Fehler: 2·{C} = {2 * C} Endpunkte passen nicht in "
              f"{W}x{H} = {W * H} Zellen.")
        sys.exit(1)
    if not 0 <= num_vis <= MAX_VIS:
        print(f"Fehler: NUM_MULTI_VIS muss zwischen 0 und {MAX_VIS} liegen.")
        sys.exit(1)

    config = f"{W}x{H}_{C}colors"
    out_dir = (Path(__file__).resolve().parent.parent.parent
               / "data" / "alle_instanzen" / config)
    out_dir.mkdir(parents=True, exist_ok=True)

    inst_path = out_dir / "instances.json"
    sol_path = out_dir / "solutions.json"
    cls_path = out_dir / "classification.json"

    # 1) Generieren — überspringen, wenn instances.json existiert
    if inst_path.exists():
        print(f"[1/3] instances.json existiert — wird geladen.")
        with open(inst_path) as f:
            inst_payload = json.load(f)
        t_gen = 0.0
        print(f"      {inst_payload['count']} Instanzen geladen.")
    else:
        print(f"[1/3] Generiere Instanzen für {W}x{H}, {C} Farben...")
        t0 = time.time()
        instances = generate_all(W, H, C)
        t_gen = time.time() - t0
        print(f"      {len(instances)} Instanzen in {t_gen:.2f}s")

        inst_payload = {
            "width": W, "height": H, "num_colors": C,
            "count": len(instances),
            "instances": [
                {"id": i, "endpoints": [[list(p) for p in pair] for pair in inst]}
                for i, inst in enumerate(instances)
            ],
        }
        with open(inst_path, "w") as f:
            json.dump(inst_payload, f, separators=(",", ":"))

    # 2) Brute-Force — überspringen, wenn solutions.json existiert
    if sol_path.exists():
        print(f"[2/3] solutions.json existiert — wird geladen.")
        with open(sol_path) as f:
            sol_payload = json.load(f)
        results = sol_payload["solutions"]
        t_solve = sol_payload.get("elapsed_seconds", 0.0)
    else:
        print(f"[2/3] Brute-Force-Lösen...")
        t0 = time.time()
        results = []
        all_inst = inst_payload["instances"]
        progress_every = max(1, len(all_inst) // 20)
        for i, inst in enumerate(all_inst):
            sols = solve_one(W, H, C, inst["endpoints"])
            results.append({"id": inst["id"], "count": len(sols),
                            "solutions": sols})
            if (i + 1) % progress_every == 0:
                elapsed = time.time() - t0
                rate = (i + 1) / elapsed
                eta = (len(all_inst) - i - 1) / rate
                print(f"      {i + 1}/{len(all_inst)} "
                      f"({rate:.0f}/s, ETA {eta:.0f}s)")
        t_solve = time.time() - t0

        sol_payload = {
            "width": W, "height": H, "num_colors": C,
            "elapsed_seconds": t_solve,
            "solutions": results,
        }
        with open(sol_path, "w") as f:
            json.dump(sol_payload, f, separators=(",", ":"))
        print(f"      Fertig in {t_solve:.1f}s")

    # 3) Klassifikation
    no_sol = [r["id"] for r in results if r["count"] == 0]
    unique = [r["id"] for r in results if r["count"] == 1]
    multiple = [{"id": r["id"], "count": r["count"]}
                for r in results if r["count"] > 1]

    cls_payload = {
        "config": config, "width": W, "height": H, "num_colors": C,
        "total": len(results),
        "no_solution_ids": no_sol,
        "unique_ids": unique,
        "multiple_ids": multiple,
    }
    with open(cls_path, "w") as f:
        json.dump(cls_payload, f, indent=2)

    total = len(results)
    print(f"\n[3/3] Klassifikation für {config} ({total} Instanzen):")
    print(f"      Keine Lösung:     {len(no_sol):>7}  "
          f"({100 * len(no_sol) / total:.1f}%)")
    print(f"      Eindeutig:        {len(unique):>7}  "
          f"({100 * len(unique) / total:.1f}%)")
    print(f"      Mehrere Lösungen: {len(multiple):>7}  "
          f"({100 * len(multiple) / total:.1f}%)")

    if multiple:
        dist = Counter(m["count"] for m in multiple)
        print("\n      Verteilung Anzahl Lösungen (>1):")
        for k in sorted(dist):
            print(f"        {k:>3} Lösungen: {dist[k]} Instanzen")

    print(f"\nAlle Dateien in: {out_dir}")
    print(f"Gesamtlaufzeit: {t_gen + t_solve:.1f}s")

    # 4) Optional: Mehrfach-Lösungs-Instanzen visualisieren
    if num_vis > 0 and multiple:
        n = min(num_vis, len(multiple))
        sample = random.sample(multiple, n)
        sample.sort(key=lambda m: m["id"])

        instances_by_id = {ins["id"]: ins for ins in inst_payload["instances"]}
        sols_by_id = {r["id"]: r for r in results}

        max_sols = max(m["count"] for m in sample)
        n_cols = max_sols + 1
        fig, axes = plt.subplots(
            n, n_cols,
            figsize=(2.4 * n_cols, 2.4 * n),
            squeeze=False)
        fig.patch.set_facecolor('#111111')

        for row, m in enumerate(sample):
            iid = m["id"]
            endpoints = instances_by_id[iid]["endpoints"]
            sols = sols_by_id[iid]["solutions"]
            draw_grid(axes[row][0], W, H, endpoints, None,
                      f"#{iid} (Aufgabe)")
            for col in range(1, n_cols):
                ax = axes[row][col]
                if col - 1 < len(sols):
                    draw_grid(ax, W, H, endpoints, sols[col - 1],
                              f"Lösung {col}")
                else:
                    ax.axis('off')
                    ax.set_facecolor('#111111')

        plt.tight_layout()
        images_dir = Path(__file__).resolve().parent.parent.parent / "results"
        images_dir.mkdir(exist_ok=True)
        out_png = images_dir / f"multi_{config}.png"
        plt.savefig(out_png, dpi=150, bbox_inches='tight',
                    facecolor=fig.get_facecolor())
        print(f"\nVisualisierung ({n} Instanzen): {out_png}")
        plt.show()
    elif num_vis > 0:
        print("\nKeine Mehrfach-Lösungs-Instanzen — nichts zu visualisieren.")


if __name__ == "__main__":
    main()

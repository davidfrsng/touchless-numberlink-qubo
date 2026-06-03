"""Erzeugt alle Flow-Free-Instanzen für gegebene W, H, NUM_COLORS.

Aufruf: python generate_instances.py W H NUM_COLORS

Eine Instanz = eine Auswahl von 2*C Zellen, partitioniert in C Endpunkt-Paare
(je ein Paar pro Farbe). Die Anzahl wächst sehr schnell:
  N(W,H,C) = (WH)! / ((WH-2C)! · 2^C)

Beispiele:
  3x3, 2 Farben → 756
  3x3, 3 Farben → 7560
  4x4, 2 Farben → 10920
  4x4, 3 Farben → 720720

Speichert nach alle_instanzen/{W}x{H}_{C}colors/instances.json.
"""
import sys
import json
import time
from pathlib import Path


def generate_all(W, H, C):
    """Iterative Rekursion über alle Endpunkt-Tupel. Liefert Liste von
    Instanzen, jede als Liste mit C Paaren (a, b)."""
    cells = [(x, y) for y in range(H) for x in range(W)]
    instances = []
    current = []

    def recurse(remaining):
        if len(current) == C:
            instances.append(list(current))
            return
        n = len(remaining)
        for i in range(n - 1):
            for j in range(i + 1, n):
                pair = (remaining[i], remaining[j])
                new_rem = remaining[:i] + remaining[i + 1:j] + remaining[j + 1:]
                current.append(pair)
                recurse(new_rem)
                current.pop()

    recurse(cells)
    return instances


def main():
    if len(sys.argv) != 4:
        print("Aufruf: python generate_instances.py W H NUM_COLORS")
        sys.exit(1)
    W = int(sys.argv[1])
    H = int(sys.argv[2])
    C = int(sys.argv[3])

    if 2 * C > W * H:
        print(f"Fehler: 2·{C} = {2 * C} Endpunkte passen nicht in "
              f"{W}x{H} = {W * H} Zellen.")
        sys.exit(1)

    print(f"Generiere alle Instanzen für {W}x{H} mit {C} Farben...")
    start = time.time()
    instances = generate_all(W, H, C)
    elapsed = time.time() - start
    print(f"  {len(instances)} Instanzen in {elapsed:.2f}s.")

    out_dir = (Path(__file__).resolve().parent.parent.parent
               / "data" / "alle_instanzen" / f"{W}x{H}_{C}colors")
    out_dir.mkdir(parents=True, exist_ok=True)

    payload = {
        "width": W,
        "height": H,
        "num_colors": C,
        "count": len(instances),
        "instances": [
            {
                "id": i,
                "endpoints": [[list(p) for p in pair] for pair in inst],
            }
            for i, inst in enumerate(instances)
        ],
    }

    out_path = out_dir / "instances.json"
    with open(out_path, "w") as f:
        json.dump(payload, f, separators=(",", ":"))

    size_kb = out_path.stat().st_size / 1024
    print(f"Gespeichert: {out_path} ({size_kb:.1f} KB)")


if __name__ == "__main__":
    main()

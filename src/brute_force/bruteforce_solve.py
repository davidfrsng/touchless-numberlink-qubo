"""Brute-Force-Solver: löst alle Instanzen in einem Ordner und findet
ALLE gültigen Lösungen pro Instanz.

Aufruf: python bruteforce_solve.py {W}x{H}_{C}colors

Ansatz: Backtracking pro Zelle in Row-Major-Reihenfolge mit Grad-Pruning
und Cell-Completion-Pruning. Endgültige Verifikation prüft Konnektivität
(verbietet Zyklen/Disconnects).

Liest  alle_instanzen/{config}/instances.json
Schreibt alle_instanzen/{config}/solutions.json
"""
import sys
import json
import time
from pathlib import Path


def neighbors_of(x, y, W, H):
    out = []
    if x > 0:     out.append((x - 1, y))
    if x < W - 1: out.append((x + 1, y))
    if y > 0:     out.append((x, y - 1))
    if y < H - 1: out.append((x, y + 1))
    return out


def check_cell_complete(cx, cy, W, H, endpoint_pts, grid):
    c = grid[(cx, cy)]
    same = sum(1 for n in neighbors_of(cx, cy, W, H) if grid.get(n) == c)
    limit = 1 if (cx, cy) in endpoint_pts[c] else 2
    return same == limit


def verify_full(W, H, endpoint_pts, grid):
    if len(grid) != W * H:
        return False
    for c, pts in endpoint_pts.items():
        for p in pts:
            if grid.get(p) != c:
                return False
    for (x, y), c in grid.items():
        same = sum(1 for n in neighbors_of(x, y, W, H) if grid.get(n) == c)
        is_ep = (x, y) in endpoint_pts[c]
        expected = 1 if is_ep else 2
        if same != expected:
            return False
    for c, pts in endpoint_pts.items():
        start = pts[0]
        reach = {start}
        stack = [start]
        while stack:
            cx, cy = stack.pop()
            for n in neighbors_of(cx, cy, W, H):
                if n not in reach and grid.get(n) == c:
                    reach.add(n)
                    stack.append(n)
        for p, col in grid.items():
            if col == c and p not in reach:
                return False
    return True


def grid_to_2d(grid, W, H):
    return [[grid[(x, y)] for x in range(W)] for y in range(H)]


def solve_one(W, H, C, endpoints):
    endpoint_pts = {c: [tuple(p) for p in pair]
                    for c, pair in enumerate(endpoints)}

    grid = {}
    endpoint_set = set()
    for c, pts in endpoint_pts.items():
        for p in pts:
            grid[p] = c
            endpoint_set.add(p)

    all_cells = [(x, y) for y in range(H) for x in range(W)]
    solutions = []

    def newly_complete_ok(x, y):
        # Nach Setzen von (x,y): jede Zelle, deren ALLE 4 Nachbarn jetzt
        # gefärbt sind, muss exakt den geforderten Grad haben.
        candidates = [(x, y)] + neighbors_of(x, y, W, H)
        for cx, cy in candidates:
            if (cx, cy) in grid and all(
                    n in grid for n in neighbors_of(cx, cy, W, H)):
                if not check_cell_complete(cx, cy, W, H, endpoint_pts, grid):
                    return False
        return True

    def backtrack(idx):
        if idx == len(all_cells):
            if verify_full(W, H, endpoint_pts, grid):
                solutions.append(grid_to_2d(grid, W, H))
            return

        x, y = all_cells[idx]

        if (x, y) in endpoint_set:
            backtrack(idx + 1)
            return

        for c in range(C):
            grid[(x, y)] = c

            partial = sum(1 for n in neighbors_of(x, y, W, H)
                          if grid.get(n) == c)
            ok = (partial <= 2)

            if ok:
                for n in neighbors_of(x, y, W, H):
                    if grid.get(n) == c:
                        nlim = 1 if n in endpoint_pts[c] else 2
                        nsame = sum(1 for nn in neighbors_of(*n, W, H)
                                    if grid.get(nn) == c)
                        if nsame > nlim:
                            ok = False
                            break

            if ok and not newly_complete_ok(x, y):
                ok = False

            if ok:
                backtrack(idx + 1)

            del grid[(x, y)]

    backtrack(0)
    return solutions


def main():
    if len(sys.argv) != 2:
        print("Aufruf: python bruteforce_solve.py {W}x{H}_{C}colors")
        sys.exit(1)

    config = sys.argv[1]
    base_dir = (Path(__file__).resolve().parent.parent.parent
                / "data" / "alle_instanzen" / config)
    if not base_dir.exists():
        print(f"Ordner {base_dir} existiert nicht.")
        sys.exit(1)

    inst_path = base_dir / "instances.json"
    if not inst_path.exists():
        print(f"{inst_path} fehlt — bitte zuerst generate_instances.py.")
        sys.exit(1)

    with open(inst_path) as f:
        data = json.load(f)

    W, H, C = data["width"], data["height"], data["num_colors"]
    instances = data["instances"]
    print(f"Lade {len(instances)} Instanzen ({W}x{H}, {C} Farben).")

    start = time.time()
    results = []
    progress_every = max(1, len(instances) // 50)

    for i, inst in enumerate(instances):
        sols = solve_one(W, H, C, inst["endpoints"])
        results.append({
            "id": inst["id"],
            "count": len(sols),
            "solutions": sols,
        })
        if (i + 1) % progress_every == 0:
            elapsed = time.time() - start
            rate = (i + 1) / elapsed
            eta = (len(instances) - i - 1) / rate
            print(f"  {i + 1}/{len(instances)} "
                  f"({rate:.0f}/s, ETA {eta:.0f}s)")

    elapsed = time.time() - start

    payload = {
        "width": W, "height": H, "num_colors": C,
        "elapsed_seconds": elapsed,
        "solutions": results,
    }
    out_path = base_dir / "solutions.json"
    with open(out_path, "w") as f:
        json.dump(payload, f, separators=(",", ":"))

    total = len(results)
    no_sol = sum(1 for r in results if r["count"] == 0)
    unique = sum(1 for r in results if r["count"] == 1)
    multi = sum(1 for r in results if r["count"] > 1)

    print(f"\nFertig in {elapsed:.1f}s. Gespeichert: {out_path}")
    print(f"  Keine Lösung:     {no_sol}/{total}")
    print(f"  Eindeutig:        {unique}/{total}")
    print(f"  Mehrere Lösungen: {multi}/{total}")


if __name__ == "__main__":
    main()

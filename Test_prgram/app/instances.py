"""Instance handling for the demo: example instances, user-created instances,
JSON serialisation for the frontend, and path ordering for the animation.

Reuses the project's own instance format + SAT check (src/instance_creator).
"""
import re
import sys
from pathlib import Path

from bridge import ROOT, SRC, load_instance, has_token   # noqa: E402

for _p in ("instance_creator", "sat"):
    sys.path.insert(0, str(SRC / _p))
from editor import render_instance_source, check_solvable   # noqa: E402

USER_DATA = Path(__file__).resolve().parent.parent / "user_data"
USER_DATA.mkdir(exist_ok=True)

# Example instances shipped with the demo. qa_embeddable=False -> 10x10 is too
# large for the QPU (matches the thesis finding: embedding is the wall).
EXAMPLES = [
    {"id": "ex_4x4", "name": "4×4  (easiest)",
     "path": "data/4x4/normal/v1.py", "qa_embeddable": True},
    {"id": "ex_5x5", "name": "5×5  (easy)",
     "path": "data/5x5/normal/v1.py", "qa_embeddable": True},
    {"id": "ex_7x7", "name": "7×7  (solvable)",
     "path": "data/7x7/normal/v1.py", "qa_embeddable": True},
    {"id": "ex_6x5_cycle", "name": "6×5  (cycle demo — embeddable, hard for QA)",
     "path": "data/6x5/normal/v1.py", "qa_embeddable": False,
     "default_encoding": "cell"},
    {"id": "ex_10x10", "name": "10×10  (SA / SAT only)",
     "path": "data/10x10/normal/v1.py", "qa_embeddable": False},
]


def _abs(rel):
    p = Path(rel)
    return p if p.is_absolute() else (ROOT / rel)


def instance_to_json(rel_path, meta=None):
    inst = load_instance(str(_abs(rel_path)))
    colors = [inst.COLOR_HEX[c] for c in range(inst.NUM_COLORS)]
    endpoints = []
    for c in range(inst.NUM_COLORS):
        for (x, y) in inst.ENDPOINTS[c]:
            endpoints.append({"x": x, "y": y, "color": c})
    d = {"width": inst.WIDTH, "height": inst.HEIGHT,
         "num_colors": inst.NUM_COLORS, "colors": colors,
         "endpoints": endpoints, "path": str(rel_path)}
    if meta:
        d.update(meta)
    return d


def list_examples():
    out = []
    for e in EXAMPLES:
        try:
            j = instance_to_json(e["path"],
                                 {"id": e["id"], "name": e["name"],
                                  "qa_embeddable": e["qa_embeddable"],
                                  "default_encoding": e.get("default_encoding"),
                                  "kind": "example"})
            out.append(j)
        except Exception:
            pass
    return out


def list_user_instances():
    out = []
    for f in sorted(USER_DATA.glob("**/v*.py")):
        try:
            rel = f.relative_to(ROOT) if ROOT in f.parents else f
            inst = load_instance(str(f))
            out.append(instance_to_json(
                str(f), {"id": "user_" + f.stem + "_" + f.parent.parent.name,
                         "name": f"{inst.WIDTH}×{inst.HEIGHT} (yours)",
                         "qa_embeddable": inst.WIDTH * inst.HEIGHT <= 49,
                         "kind": "user"}))
        except Exception:
            pass
    return out


def _next_version(folder):
    folder.mkdir(parents=True, exist_ok=True)
    nums = [int(m.group(1)) for f in folder.glob("v*.py")
            if (m := re.match(r"v(\d+)$", f.stem))]
    return f"v{(max(nums) + 1) if nums else 1}"


def create_instance(payload):
    """payload: {width,height, colors:[hex,...], endpoints:[{x,y,color}]}.
    Validates (2 endpoints/color + SAT-solvable) and saves. Returns dict."""
    w, h = int(payload["width"]), int(payload["height"])
    hexes = payload["colors"]
    eps = {}
    for ep in payload["endpoints"]:
        eps.setdefault(int(ep["color"]), []).append((int(ep["x"]), int(ep["y"])))
    if not eps:
        return {"ok": False, "error": "Place at least one color pair."}
    for c, pts in eps.items():
        if len(pts) != 2:
            return {"ok": False,
                    "error": f"Color {c + 1} needs exactly 2 endpoints "
                             f"(has {len(pts)})."}
    used_colors = [(f"Color{c + 1}", hexes[c], f"c{c + 1}")
                   for c in sorted(eps)]
    # remap to contiguous ids
    remap = {c: i for i, c in enumerate(sorted(eps))}
    endpoints = {remap[c]: eps[c] for c in eps}

    solvable = check_solvable(w, h, used_colors, endpoints)
    if solvable is False:
        return {"ok": False,
                "error": "This is not a valid Flow Free puzzle – the SAT "
                         "solver (Glucose3) found no solution."}

    folder = USER_DATA / f"{w}x{h}" / "normal"
    ver = _next_version(folder)
    path = folder / (ver + ".py")
    path.write_text(render_instance_source(w, h, used_colors, endpoints),
                    encoding="utf-8")
    j = instance_to_json(str(path),
                         {"id": "user_" + ver + "_" + f"{w}x{h}",
                          "name": f"{w}×{h} (yours)",
                          "qa_embeddable": w * h <= 49, "kind": "user"})
    j["ok"] = True
    j["solvable"] = bool(solvable)
    return j


# ----------------------------------------------------------------------------
# Ordered paths (for the looping solve animation)
# ----------------------------------------------------------------------------
def order_paths(rel_path, solution_cells):
    """Turn a {cell->color} solution into an ordered list of cells per color
    (endpoint -> ... -> endpoint), for drawing growing path lines."""
    inst = load_instance(str(_abs(rel_path)))
    sol = {(c["x"], c["y"]): c["color"] for c in solution_cells}
    paths = []
    for color in range(inst.NUM_COLORS):
        ends = list(inst.ENDPOINTS[color])
        if len(ends) != 2:
            continue
        start, goal = ends
        order = [start]
        visited = {start}
        cur = start
        while cur != goal:
            nxt = None
            for (nx, ny) in _neigh(cur, inst.WIDTH, inst.HEIGHT):
                if (nx, ny) in visited:
                    continue
                if sol.get((nx, ny)) == color:
                    nxt = (nx, ny)
                    break
            if nxt is None:
                break
            order.append(nxt)
            visited.add(nxt)
            cur = nxt
        paths.append({"color": color,
                      "hex": inst.COLOR_HEX[color],
                      "cells": [{"x": x, "y": y} for (x, y) in order]})
    return {"width": inst.WIDTH, "height": inst.HEIGHT,
            "num_colors": inst.NUM_COLORS,
            "colors": [inst.COLOR_HEX[c] for c in range(inst.NUM_COLORS)],
            "endpoints": [{"x": x, "y": y, "color": c}
                          for c in range(inst.NUM_COLORS)
                          for (x, y) in inst.ENDPOINTS[c]],
            "paths": paths}


def _neigh(cell, w, h):
    x, y = cell
    out = []
    for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        nx, ny = x + dx, y + dy
        if 0 <= nx < w and 0 <= ny < h:
            out.append((nx, ny))
    return out

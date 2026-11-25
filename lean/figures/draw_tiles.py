"""Draws the figures of lean/README.md from the Lean data (no third-party packages).

Reads the tile (TouchlessNP/Reduction.lean) and the kernel-checked local solutions of
Lemma 5 (TouchlessNP/LocalSolutions.lean) and writes SVG files next to this script:

  tile.svg             layout of a 13x13 tile: walls, ports, strips, quadrants, centre,
                       the 16 filler pairs
  local_solutions.svg  three of the ten local solutions (straight, bend, terminal tile)

Call (from lean/):  python figures/draw_tiles.py
"""
import json
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
LEAN = HERE.parent / "TouchlessNP"
K = 13
S = 26                        # pixel size of a cell
PAD = 34                      # margin around a tile
ROLE = ["#4e79a7", "#f28e2b", "#59a14f", "#b07aa1"]   # filler j has role j % 4 (a, b, c, d)
X_COL = "#d1352b"             # the through colour X
WALL = "#3b3b3b"
QUAD = {"N": "#e3ecf7", "E": "#fbeadb", "S": "#e4f1e1", "W": "#efe6ef"}
PORTS = {"E": (12, 6), "S": (6, 12), "W": (0, 6), "N": (6, 0)}


def lean_block(text, start, stop):
    i = text.index(start)
    j = text.index(stop, i + len(start))
    return text[i + len(start):j]


def pairs(block):
    nums = [int(v) for v in re.findall(r"\d+", block)]
    return [((nums[i], nums[i + 1]), (nums[i + 2], nums[i + 3])) for i in range(0, len(nums), 4)]


red = (LEAN / "Reduction.lean").read_text(encoding="utf-8")
FILL = pairs(lean_block(red, "def fillPairs : List (Cell × Cell) :=", "/--"))
WALLS = pairs(lean_block(red, "def wallPairs : List (Cell × Cell) :=", "/--"))
assert len(FILL) == 16 and len(WALLS) == 12

loc = (LEAN / "LocalSolutions.lean").read_text(encoding="utf-8")


def paths(name):
    block = lean_block(loc, f"def cfg_{name}_paths : List (List Cell) :=", "/--")
    return json.loads(block.replace("(", "[").replace(")", "]"))


def quadrant(x, y):
    """Quadrant of a region cell (the arms belong to the quadrant whose port they reach)."""
    if (x, y) == (6, 6):
        return None
    if x == 6 and y < 6 or (7 <= x <= 11 and 0 <= y <= 5):
        return "N"
    if y == 6 and x > 6 or (7 <= x <= 12 and 7 <= y <= 11):
        return "E"
    if x == 6 and y > 6 or (1 <= x <= 5 and 7 <= y <= 12):
        return "S"
    return "W"


def cx(x, ox):
    return ox + PAD + x * S + S / 2


def cy(y, oy):
    return oy + PAD + y * S + S / 2


def grid(ox, oy, shade):
    out = []
    wall = {c for p in WALLS for c in p}
    for y in range(K):
        for x in range(K):
            fill = "#ffffff"
            if shade and (x, y) not in wall and quadrant(x, y):
                fill = QUAD[quadrant(x, y)]
            out.append(f'<rect x="{ox + PAD + x * S}" y="{oy + PAD + y * S}" width="{S}" height="{S}" '
                       f'fill="{fill}" stroke="#dddddd" stroke-width="0.8"/>')
    for a, b in WALLS:                                    # dominoes
        x0, y0 = min(a[0], b[0]), min(a[1], b[1])
        w = (abs(a[0] - b[0]) + 1) * S - 6
        h = (abs(a[1] - b[1]) + 1) * S - 6
        out.append(f'<rect x="{ox + PAD + x0 * S + 3}" y="{oy + PAD + y0 * S + 3}" width="{w}" height="{h}" '
                   f'rx="6" fill="{WALL}"/>')
    return out


def label(x, y, text, size=14, weight="bold", anchor="middle", color="#000000"):
    return (f'<text x="{x}" y="{y}" font-family="Helvetica, Arial, sans-serif" font-size="{size}" '
            f'font-weight="{weight}" text-anchor="{anchor}" dominant-baseline="central" fill="{color}">{text}</text>')


def ports_and_centre(ox, oy):
    out = []
    for d, (x, y) in PORTS.items():
        out.append(f'<rect x="{ox + PAD + x * S}" y="{oy + PAD + y * S}" width="{S}" height="{S}" '
                   f'fill="none" stroke="#000000" stroke-width="2.5"/>')
        dx, dy = {"E": (1, 0), "S": (0, 1), "W": (-1, 0), "N": (0, -1)}[d]
        out.append(label(cx(x, ox) + dx * 0.95 * S, cy(y, oy) + dy * 0.95 * S, d))
    out.append(f'<rect x="{ox + PAD + 6 * S}" y="{oy + PAD + 6 * S}" width="{S}" height="{S}" '
               f'fill="none" stroke="#000000" stroke-width="2.5"/>')
    return out


def svg(width, height, body):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
            f'viewBox="0 0 {width} {height}">\n<rect width="100%" height="100%" fill="#ffffff"/>\n'
            + "\n".join(body) + "\n</svg>\n")


def tile_svg():
    body = grid(0, 0, shade=True) + ports_and_centre(0, 0)
    body.append(label(cx(6, 0), cy(6, 0), "C", 13))
    # 2x2 blocks without filler terminals (rotations of each other)
    for q, (x, y) in {"N": (8.5, 4.5), "E": (7.5, 8.5), "S": (3.5, 7.5), "W": (4.5, 3.5)}.items():
        body.append(label(cx(x, 0), cy(y, 0), f"Q<tspan font-size='11' dy='4'>{q}</tspan>", 18, "normal",
                          color="#666666"))
    for j, (a, b) in enumerate(FILL):
        for (x, y) in (a, b):
            body.append(f'<circle cx="{cx(x, 0)}" cy="{cy(y, 0)}" r="{S * 0.36}" fill="{ROLE[j % 4]}"/>')
            body.append(label(cx(x, 0), cy(y, 0), str(j), 10, "bold", color="#ffffff"))
    side = 2 * PAD + K * S
    return svg(side, side, body)


def solution_svg(panels):
    side = 2 * PAD + K * S
    body = []
    for n, (name, title, term) in enumerate(panels):
        ox, oy = n * side, 22
        body += grid(ox, oy, shade=False)
        body.append(label(ox + side / 2, 14, title, 15))
        for q, p in enumerate(paths(name)):
            col = X_COL if q == 16 else ROLE[q % 4]
            pts = " ".join(f"{cx(x, ox)},{cy(y, oy)}" for x, y in p)
            body.append(f'<polyline points="{pts}" fill="none" stroke="{col}" stroke-width="5" '
                        f'stroke-linecap="round" stroke-linejoin="round"/>')
            for x, y in p[1:-1]:
                body.append(f'<circle cx="{cx(x, ox)}" cy="{cy(y, oy)}" r="3" fill="{col}"/>')
            ends = [p[0], p[-1]] if q < 16 else ([(6, 6)] if term else [])
            for x, y in ends:
                body.append(f'<circle cx="{cx(x, ox)}" cy="{cy(y, oy)}" r="{S * 0.36}" fill="{col}"/>')
        body += ports_and_centre(ox, oy)
    return svg(len(panels) * side, side + 22, body)


(HERE / "tile.svg").write_text(tile_svg(), encoding="utf-8")
(HERE / "local_solutions.svg").write_text(solution_svg([
    ("through_EW", "free tile, straight: W – E", False),
    ("through_EN", "free tile, bend: E – N", False),
    ("term_S", "terminal tile: C – S", True)]), encoding="utf-8")
print("wrote", HERE / "tile.svg", "and", HERE / "local_solutions.svg")

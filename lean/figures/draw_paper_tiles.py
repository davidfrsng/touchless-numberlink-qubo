"""Draws the three tile figures of the paper from the Lean data (no third-party packages).

Reads the tile (TouchlessNP/Reduction.lean) and three of the kernel-checked local solutions
of Lemma 5 (TouchlessNP/LocalSolutions.lean) and writes one SVG per tile:

  tile_straight.svg   free tile, path straight through (W - E)
  tile_corner.svg     free tile, path around a corner (E - N)
  tile_terminal.svg   terminal tile, path from the centre to a port (C - S)
  tiles_preview.svg   all three next to each other, labelled (a), (b), (c)

Call (from lean/):  python figures/draw_paper_tiles.py [out dir]
The default out dir is figures/paper/. If PyMuPDF is installed, a PDF of every tile (the
files used in the paper) and a PNG of the preview are written too.
"""
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
LEAN = HERE.parent / "TouchlessNP"
OUT = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE / "paper"
K = 13
S = 26                        # pixel size of a cell
M = 10                        # margin around a tile
LW = 8.6                      # line width of a path
EDGE = 1.2                    # black outline of the through path
TICK = 7                      # length of the ticks at the openings of the border
FILL = "#8da1b5"              # all 16 filler pairs
X_COL = "#e3000f"             # the through colour X
WALL = "#3b3b3b"
BORDER = "#8a8a8a"
PORTS = {(12, 6): (1, 0), (6, 12): (0, 1), (0, 6): (-1, 0), (6, 0): (0, -1)}
PANELS = [("straight", "through_EW", False), ("corner", "through_EN", False), ("terminal", "term_S", True)]


def lean_block(text, start, stop):
    i = text.index(start)
    j = text.index(stop, i + len(start))
    return text[i + len(start):j]


def pairs(block):
    nums = [int(v) for v in re.findall(r"\d+", block)]
    return [((nums[i], nums[i + 1]), (nums[i + 2], nums[i + 3])) for i in range(0, len(nums), 4)]


red = (LEAN / "Reduction.lean").read_text(encoding="utf-8")
WALLS = pairs(lean_block(red, "def wallPairs : List (Cell × Cell) :=", "/--"))
assert len(WALLS) == 12
loc = (LEAN / "LocalSolutions.lean").read_text(encoding="utf-8")


def paths(name):
    block = lean_block(loc, f"def cfg_{name}_paths : List (List Cell) :=", "/--")
    return json.loads(block.replace("(", "[").replace(")", "]"))


def c(v, o):
    return o + M + v * S + S / 2


def tile(name, term, ox=0.0, oy=0.0):
    out = []
    for y in range(K):
        for x in range(K):
            out.append(f'<rect x="{ox + M + x * S:g}" y="{oy + M + y * S:g}" width="{S}" height="{S}" '
                       f'fill="#ffffff" stroke="#dddddd" stroke-width="0.8"/>')
    for a, b in WALLS:                                    # dominoes
        x0, y0 = min(a[0], b[0]), min(a[1], b[1])
        w = (abs(a[0] - b[0]) + 1) * S - 7
        h = (abs(a[1] - b[1]) + 1) * S - 7
        out.append(f'<rect x="{ox + M + x0 * S + 3.5:g}" y="{oy + M + y0 * S + 3.5:g}" width="{w}" height="{h}" '
                   f'rx="6" fill="{WALL}"/>')
    # border of the tile, open at the four ports, with a short tick on both sides of every opening
    a, b, e, T = M, M + K * S, M + 6 * S, TICK
    for x1, y1, x2, y2 in ((a, a, e, a), (e + S, a, b, a), (a, b, e, b), (e + S, b, b, b),
                           (a, a, a, e), (a, e + S, a, b), (b, a, b, e), (b, e + S, b, b),
                           (e, a - T, e, a), (e + S, a - T, e + S, a), (e, b, e, b + T), (e + S, b, e + S, b + T),
                           (a - T, e, a, e), (a - T, e + S, a, e + S), (b, e, b + T, e), (b, e + S, b + T, e + S)):
        out.append(f'<line x1="{ox + x1:g}" y1="{oy + y1:g}" x2="{ox + x2:g}" y2="{oy + y2:g}" '
                   f'stroke="{BORDER}" stroke-width="2" stroke-linecap="square"/>')
    ps = paths(name)
    for p in ps[:16]:                                     # the 16 filler pairs
        col = FILL
        pts = " ".join(f"{c(x, ox):g},{c(y, oy):g}" for x, y in p)
        out.append(f'<polyline points="{pts}" fill="none" stroke="{col}" stroke-width="{LW}" '
                   f'stroke-linecap="round" stroke-linejoin="round"/>')
        for x, y in (p[0], p[-1]):
            out.append(f'<circle cx="{c(x, ox):g}" cy="{c(y, oy):g}" r="{S * 0.36:g}" fill="{col}"/>')
    # the through path X: drawn through the opening at every port, with a thin outline
    xy = [(c(x, ox), c(y, oy)) for x, y in ps[16]]
    for i in (0, -1):
        d = PORTS.get(tuple(ps[16][i]))
        if d:
            xy[i] = (xy[i][0] + d[0] * (S / 2 + T), xy[i][1] + d[1] * (S / 2 + T))
    pts = " ".join(f"{x:g},{y:g}" for x, y in xy)
    centre = f'cx="{c(6, ox):g}" cy="{c(6, oy):g}"'
    for col, extra in (("#000000", 2 * EDGE), (X_COL, 0)):
        out.append(f'<polyline points="{pts}" fill="none" stroke="{col}" stroke-width="{LW + extra:g}" '
                   f'stroke-linecap="butt" stroke-linejoin="round"/>')
        if term:
            out.append(f'<circle {centre} r="{S * 0.36 + extra / 2:g}" fill="{col}"/>')
    if term:                                              # the line must not cut the terminal's outline
        out.append(f'<polyline points="{pts}" fill="none" stroke="{X_COL}" stroke-width="{LW}" '
                   f'stroke-linecap="butt" stroke-linejoin="round"/>')
    return out


def svg(width, height, body):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{width:g}" height="{height:g}" '
            f'viewBox="0 0 {width:g} {height:g}">\n<rect width="100%" height="100%" fill="#ffffff"/>\n'
            + "\n".join(body) + "\n</svg>\n")


side = 2 * M + K * S
OUT.mkdir(parents=True, exist_ok=True)
for short, name, term in PANELS:
    (OUT / f"tile_{short}.svg").write_text(svg(side, side, tile(name, term)), encoding="utf-8")

# preview of all three tiles next to each other, with the labels of the subfigures
GAP = 16
body = []
for n, (short, name, term) in enumerate(PANELS):
    ox = n * (side + GAP)
    body += tile(name, term, ox, 0)
    body.append(f'<text x="{ox + side / 2:g}" y="{side + 22:g}" font-family="Times New Roman, serif" '
                f'font-size="24" text-anchor="middle">({"abc"[n]})</text>')
preview = OUT / "tiles_preview.svg"
preview.write_text(svg(3 * side + 2 * GAP, side + 36, body), encoding="utf-8")

try:
    import fitz                                           # PyMuPDF, optional
except ImportError:
    fitz = None
if fitz:
    for short, _, _ in PANELS:
        f = OUT / f"tile_{short}.svg"
        fitz.open("pdf", fitz.open(f).convert_to_pdf()).save(f.with_suffix(".pdf"))
    fitz.open(preview)[0].get_pixmap(dpi=160).save(preview.with_suffix(".png"))
print("wrote", OUT)

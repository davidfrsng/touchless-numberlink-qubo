# Echte Flow-Free Instanz: 6x6, 6 Farben
#
# Layout (g=Gelb, b=Blau, f=Forest, p=Pink, v=Violett, l=Lime):
#   g x x x x g
#   b x x x x b
#   f x x x x f
#   p x x x x p
#   v x x x x v
#   l x x x x l
#
# Strukturell symmetrische Instanz: jede Zeile hat die gleiche Farbe an
# beiden Enden, dazwischen freie Zellen. Eindeutige Loesung = jede Zeile
# ist ihre eigene Farbe.
#
# Koordinaten: (x, y), x = Spalte, y = Zeile, (0,0) = oben-links

WIDTH      = 6
HEIGHT     = 6
NUM_COLORS = 6

# Farben als Konstanten
YELLOW = 0
BLUE   = 1
FOREST = 2
PINK   = 3
VIOLET = 4
LIME   = 5

COLOR_NAMES = {
    YELLOW: "Yellow",
    BLUE:   "Blue",
    FOREST: "Forest",
    PINK:   "Pink",
    VIOLET: "Violet",
    LIME:   "Lime",
}

COLOR_HEX = {
    YELLOW: "#F5E642",
    BLUE:   "#4287F5",
    FOREST: "#226622",
    PINK:   "#E848C8",
    VIOLET: "#9C42F5",
    LIME:   "#C2F542",
}

# Endpunkte: { farbe: [(x1,y1), (x2,y2)] }
ENDPOINTS = {
    YELLOW: [(0, 0), (5, 0)],
    BLUE:   [(0, 1), (5, 1)],
    FOREST: [(0, 2), (5, 2)],
    PINK:   [(0, 3), (5, 3)],
    VIOLET: [(0, 4), (5, 4)],
    LIME:   [(0, 5), (5, 5)],
}


def cell_index(x, y):
    return y * WIDTH + x


def variable_index(x, y, c):
    return cell_index(x, y) * NUM_COLORS + c


def neighbors(x, y):
    result = []
    for dx, dy in [(-1, 0), (1, 0), (0, -1), (0, 1)]:
        nx, ny = x + dx, y + dy
        if 0 <= nx < WIDTH and 0 <= ny < HEIGHT:
            result.append((nx, ny))
    return result


def is_endpoint(x, y, c):
    return (x, y) in ENDPOINTS.get(c, [])


def get_endpoint_color(x, y):
    for c, pts in ENDPOINTS.items():
        if (x, y) in pts:
            return c
    return None


if __name__ == "__main__":
    print(f"Instanz: {WIDTH}x{HEIGHT}, {NUM_COLORS} Farben")
    print(f"Gesamtvariablen: {WIDTH * HEIGHT * NUM_COLORS}")
    print()
    for c, pts in ENDPOINTS.items():
        print(f"  {COLOR_NAMES[c]:8s}: {pts[0]} -> {pts[1]}")
    print()
    print("Gitter:")
    short = {YELLOW: "g", BLUE: "b", FOREST: "f",
             PINK: "p", VIOLET: "v", LIME: "l"}
    for y in range(HEIGHT):
        row = ""
        for x in range(WIDTH):
            c = get_endpoint_color(x, y)
            row += (short[c] if c is not None else "x") + " "
        print(" ", row)

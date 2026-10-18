# Self-created instance, NOT from the Flow Free app: infeasible on purpose (SAT-verified), 6x6, 4 colors
#
# Layout (g=Gelb, r=Rot, b=Blau, v=Violett):
#   x x x x x g
#   x x x r b v
#   x x b x x x
#   x x x v x x
#   x x x x x x
#   x x x x g r
#
# Koordinaten: (x, y), x = Spalte, y = Zeile, (0,0) = oben-links

WIDTH      = 6
HEIGHT     = 6
NUM_COLORS = 4

# Farben als Konstanten
YELLOW = 0
RED    = 1
BLUE   = 2
VIOLET = 3

COLOR_NAMES = {
    YELLOW: "Yellow",
    RED:    "Red",
    BLUE:   "Blue",
    VIOLET: "Violet",
}

COLOR_HEX = {
    YELLOW: "#F5E642",
    RED:    "#F54242",
    BLUE:   "#4287F5",
    VIOLET: "#9C42F5",
}

# Endpunkte: { farbe: [(x1,y1), (x2,y2)] }
ENDPOINTS = {
    YELLOW: [(5, 0), (4, 5)],
    RED:    [(3, 1), (5, 5)],
    BLUE:   [(4, 1), (2, 2)],
    VIOLET: [(5, 1), (3, 3)],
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
    short = {YELLOW: "g", RED: "r", BLUE: "b", VIOLET: "v"}
    for y in range(HEIGHT):
        row = ""
        for x in range(WIDTH):
            c = get_endpoint_color(x, y)
            row += (short[c] if c is not None else "x") + " "
        print(" ", row)

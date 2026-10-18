# Flow Free instance, transcribed from the Flow Free app (pack/level not recorded), 6x6, 5 colors
#
# Layout (g=Green, r=Red, v=Violet, o=Orange, b=Blue):
#   x x x x x x
#   x g x r v x
#   x o x x x x
#   x x x r x x
#   x x g v x x
#   b o b x x x
#
# Pattern: xxxxxx,xgxrvx,xoxxxx,xxxrxx,xxgvxx,bobxxx
# Koordinaten: (x, y), x = Spalte, y = Zeile, (0,0) = oben-links

WIDTH      = 6
HEIGHT     = 6
NUM_COLORS = 5

# Farben als Konstanten
GREEN  = 0
RED    = 1
VIOLET = 2
ORANGE = 3
BLUE   = 4

COLOR_NAMES = {
    GREEN:  "Green",
    RED:    "Red",
    VIOLET: "Violet",
    ORANGE: "Orange",
    BLUE:   "Blue",
}

COLOR_HEX = {
    GREEN:  "#42F54E",
    RED:    "#F54242",
    VIOLET: "#9C42F5",
    ORANGE: "#F5A442",
    BLUE:   "#4287F5",
}

# Endpunkte: { farbe: [(x1,y1), (x2,y2)] }
ENDPOINTS = {
    GREEN:  [(1, 1), (2, 4)],
    RED:    [(3, 1), (3, 3)],
    VIOLET: [(4, 1), (3, 4)],
    ORANGE: [(1, 2), (1, 5)],
    BLUE:   [(0, 5), (2, 5)],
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
    short = {GREEN: "g", RED: "r", VIOLET: "v", ORANGE: "o", BLUE: "b"}
    for y in range(HEIGHT):
        row = ""
        for x in range(WIDTH):
            c = get_endpoint_color(x, y)
            row += (short[c] if c is not None else "x") + " "
        print(" ", row)

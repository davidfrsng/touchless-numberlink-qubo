# Flow Free instance, transcribed from the Flow Free app (pack/level not recorded), 8x8, 9 colors
#
# Layout (h=Cyan, g=Gruen, r=Rot, v=Violett, p=Pink, b=Blau, m=Magenta, o=Orange, s=Salmon):
#   h x x h g x x x
#   x x r v p x p x
#   x x b x x x x x
#   x x m x o s x x
#   x x x x v x x x
#   x x x r x x x x
#   x b x m x x o g
#   x x x x x x x s
#
# Koordinaten: (x, y), x = Spalte, y = Zeile, (0,0) = oben-links

WIDTH      = 8
HEIGHT     = 8
NUM_COLORS = 9

# Farben als Konstanten
CYAN    = 0
GREEN   = 1
RED     = 2
VIOLET  = 3
PINK    = 4
BLUE    = 5
MAGENTA = 6
ORANGE  = 7
SALMON  = 8

COLOR_NAMES = {
    CYAN:    "Cyan",
    GREEN:   "Green",
    RED:     "Red",
    VIOLET:  "Violet",
    PINK:    "Pink",
    BLUE:    "Blue",
    MAGENTA: "Magenta",
    ORANGE:  "Orange",
    SALMON:  "Salmon",
}

COLOR_HEX = {
    CYAN:    "#42D7F5",
    GREEN:   "#42F54E",
    RED:     "#F54242",
    VIOLET:  "#8B42F5",
    PINK:    "#E848C8",
    BLUE:    "#4287F5",
    MAGENTA: "#F542F5",
    ORANGE:  "#F5A442",
    SALMON:  "#FA8072",
}

# Endpunkte: { farbe: [(x1,y1), (x2,y2)] }
ENDPOINTS = {
    CYAN:    [(0, 0), (3, 0)],
    GREEN:   [(4, 0), (7, 6)],
    RED:     [(2, 1), (3, 5)],
    VIOLET:  [(3, 1), (4, 4)],
    PINK:    [(4, 1), (6, 1)],
    BLUE:    [(2, 2), (1, 6)],
    MAGENTA: [(2, 3), (3, 6)],
    ORANGE:  [(4, 3), (6, 6)],
    SALMON:  [(5, 3), (7, 7)],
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
        print(f"  {COLOR_NAMES[c]:10s}: {pts[0]} -> {pts[1]}")
    print()
    print("Gitter:")
    short = {CYAN: "h", GREEN: "g", RED: "r", VIOLET: "v",
             PINK: "p", BLUE: "b", MAGENTA: "m", ORANGE: "o", SALMON: "s"}
    for y in range(HEIGHT):
        row = ""
        for x in range(WIDTH):
            c = get_endpoint_color(x, y)
            row += (short[c] if c is not None else "x") + " "
        print(" ", row)

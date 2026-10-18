# Flow Free instance, transcribed from the Flow Free app (pack/level not recorded), 8x8, 9 colors
#
#  C  .  .  .  O  .  .  .
#  B  .  .  .  .  R  Y  R
#  C  .  B  .  .  Y  .  G
#  M  .  .  .  .  V  M  .
#  .  .  V  P  .  .  .  .
#  .  .  P  .  O  .  .  .
#  .  .  .  .  .  .  .  .
#  .  .  .  .  .  .  .  G
#
# Koordinaten: (x, y), x = Spalte, y = Zeile, (0,0) = oben-links

WIDTH      = 8
HEIGHT     = 8
NUM_COLORS = 9

# Farben als Konstanten
YELLOW = 0
BLUE = 1
GREEN = 2
RED = 3
ORANGE = 4
PINK = 5
CYAN = 6
MAGENTA = 7
VIOLET = 8

COLOR_NAMES = {
    YELLOW: "Yellow",
    BLUE: "Blue",
    GREEN: "Green",
    RED: "Red",
    ORANGE: "Orange",
    PINK: "Pink",
    CYAN: "Cyan",
    MAGENTA: "Magenta",
    VIOLET: "Violet",
}

COLOR_HEX = {
    YELLOW: "#F5E642",
    BLUE: "#4287F5",
    GREEN: "#42F54E",
    RED: "#F54242",
    ORANGE: "#F5A442",
    PINK: "#F542C8",
    CYAN: "#42E6F5",
    MAGENTA: "#B042F5",
    VIOLET: "#8A2BE2",
}

# Endpunkte: { farbe: [(x1,y1), (x2,y2)] }
ENDPOINTS = {
    YELLOW: [(6, 1), (5, 2)],
    BLUE: [(0, 1), (2, 2)],
    GREEN: [(7, 2), (7, 7)],
    RED: [(7, 1), (5, 1)],
    ORANGE: [(4, 0), (4, 5)],
    PINK: [(2, 5), (3, 4)],
    CYAN: [(0, 0), (0, 2)],
    MAGENTA: [(6, 3), (0, 3)],
    VIOLET: [(5, 3), (2, 4)],
}

def cell_index(x, y):
    return y * WIDTH + x

def variable_index(x, y, c):
    return cell_index(x, y) * NUM_COLORS + c

def neighbors(x, y):
    result = []
    for dx, dy in [(-1,0),(1,0),(0,-1),(0,1)]:
        nx, ny = x+dx, y+dy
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
    short = {YELLOW:"Y", BLUE:"B", GREEN:"G", RED:"R", ORANGE:"O", PINK:"P", CYAN:"C", MAGENTA:"M", VIOLET:"V"}
    for y in range(HEIGHT):
        row = ""
        for x in range(WIDTH):
            c = get_endpoint_color(x, y)
            row += (short[c] if c is not None else ".") + "  "
        print(" ", row)

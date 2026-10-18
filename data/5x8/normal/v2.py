# Flow Free instance, transcribed from the Flow Free app (pack/level not recorded), 5x8, 5 colors
#
#  R  .  .  G  Y
#  O  .  .  B  .
#  .  .  .  .  .
#  .  .  .  .  .
#  .  R  .  .  .
#  .  Y  .  .  .
#  .  .  G  B  .
#  O  .  .  .  .
#
# Koordinaten: (x, y), x = Spalte, y = Zeile, (0,0) = oben-links

WIDTH      = 5
HEIGHT     = 8
NUM_COLORS = 5

# Farben als Konstanten
YELLOW = 0
BLUE = 1
GREEN = 2
RED = 3
ORANGE = 4

COLOR_NAMES = {
    YELLOW: "Yellow",
    BLUE: "Blue",
    GREEN: "Green",
    RED: "Red",
    ORANGE: "Orange",
}

COLOR_HEX = {
    YELLOW: "#F5E642",
    BLUE: "#4287F5",
    GREEN: "#42F54E",
    RED: "#F54242",
    ORANGE: "#F5A442",
}

# Endpunkte: { farbe: [(x1,y1), (x2,y2)] }
ENDPOINTS = {
    YELLOW: [(4, 0), (1, 5)],
    BLUE: [(3, 1), (3, 6)],
    GREEN: [(3, 0), (2, 6)],
    RED: [(0, 0), (1, 4)],
    ORANGE: [(0, 1), (0, 7)],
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
    short = {YELLOW:"Y", BLUE:"B", GREEN:"G", RED:"R", ORANGE:"O"}
    for y in range(HEIGHT):
        row = ""
        for x in range(WIDTH):
            c = get_endpoint_color(x, y)
            row += (short[c] if c is not None else ".") + "  "
        print(" ", row)

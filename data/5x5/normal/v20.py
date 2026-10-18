# Self-created instance, NOT from the Flow Free app: degenerate (edge-relaxation counterexample), 5x5, 3 colors
#
#  .  .  .  .  R
#  .  .  R  .  .
#  .  .  G  .  .
#  .  .  B  B  .
#  G  .  .  .  .
#
# Koordinaten: (x, y), x = Spalte, y = Zeile, (0,0) = oben-links

WIDTH      = 5
HEIGHT     = 5
NUM_COLORS = 3

# Farben als Konstanten
GREEN = 0
RED = 1
BLUE = 2

COLOR_NAMES = {
    GREEN: "Green",
    RED: "Red",
    BLUE: "Blue",
}

COLOR_HEX = {
    GREEN: "#42F54E",
    RED: "#F54242",
    BLUE: "#4287F5",
}

# Endpunkte: { farbe: [(x1,y1), (x2,y2)] }
ENDPOINTS = {
    GREEN: [(2, 2), (0, 4)],
    RED: [(4, 0), (2, 1)],
    BLUE: [(3, 3), (2, 3)],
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
    short = {GREEN:"G", RED:"R", BLUE:"B"}
    for y in range(HEIGHT):
        row = ""
        for x in range(WIDTH):
            c = get_endpoint_color(x, y)
            row += (short[c] if c is not None else ".") + "  "
        print(" ", row)

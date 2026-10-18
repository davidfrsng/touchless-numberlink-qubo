# Flow Free instance, transcribed from the Flow Free app (level 29, pack not recorded), 9x9, 9 colors
#
#  .  .  .  Y  V  M  .  .  .
#  .  G  .  .  .  .  .  B  .
#  .  .  V  M  .  .  .  .  .
#  .  .  G  C  .  .  .  .  .
#  Y  .  .  .  .  .  .  .  .
#  R  .  O  .  .  B  O  .  .
#  .  .  P  .  .  .  .  .  .
#  .  .  .  .  .  .  .  C  P
#  .  .  .  .  .  .  .  .  R
#
# Koordinaten: (x, y), x = Spalte, y = Zeile, (0,0) = oben-links

WIDTH      = 9
HEIGHT     = 9
NUM_COLORS = 9

# Farben als Konstanten
YELLOW = 0
PURPLE = 1
MAROON = 2
GREEN = 3
BLUE = 4
CYAN = 5
RED = 6
ORANGE = 7
PINK = 8

COLOR_NAMES = {
    YELLOW: "Yellow",
    PURPLE: "Purple",
    MAROON: "Maroon",
    GREEN: "Green",
    BLUE: "Blue",
    CYAN: "Cyan",
    RED: "Red",
    ORANGE: "Orange",
    PINK: "Pink",
}

COLOR_HEX = {
    YELLOW: "#EEEE00",
    PURPLE: "#800080",
    MAROON: "#A52A2A",
    GREEN: "#008000",
    BLUE: "#0000FF",
    CYAN: "#00FFFF",
    RED: "#FF0000",
    ORANGE: "#FF8C00",
    PINK: "#FF00C8",
}

# Endpunkte: { farbe: [(x1,y1), (x2,y2)] }
ENDPOINTS = {
    YELLOW: [(3, 0), (0, 4)],
    PURPLE: [(4, 0), (2, 2)],
    MAROON: [(5, 0), (3, 2)],
    GREEN: [(1, 1), (2, 3)],
    BLUE: [(7, 1), (5, 5)],
    CYAN: [(3, 3), (7, 7)],
    RED: [(0, 5), (8, 8)],
    ORANGE: [(2, 5), (6, 5)],
    PINK: [(2, 6), (8, 7)],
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
    short = {YELLOW:"Y", PURPLE:"V", MAROON:"M", GREEN:"G", BLUE:"B", CYAN:"C", RED:"R", ORANGE:"O", PINK:"P"}
    for y in range(HEIGHT):
        row = ""
        for x in range(WIDTH):
            c = get_endpoint_color(x, y)
            row += (short[c] if c is not None else ".") + "  "
        print(" ", row)

# Flow Free instance, transcribed from the Flow Free app (level 17, pack not recorded), 8x8, 9 colors
#
#  P  .  P  .  .  .  .  .
#  M  .  .  .  C  .  .  V
#  Y  B  .  V  M  O  .  C
#  .  .  .  .  .  .  .  O
#  .  .  .  .  B  .  .  .
#  .  .  .  .  G  .  Y  .
#  R  G  .  .  .  .  .  .
#  .  R  .  .  .  .  .  .
#
# Koordinaten: (x, y), x = Spalte, y = Zeile, (0,0) = oben-links

WIDTH      = 8
HEIGHT     = 8
NUM_COLORS = 9

# Farben als Konstanten
PINK = 0
MAROON = 1
CYAN = 2
PURPLE = 3
YELLOW = 4
BLUE = 5
ORANGE = 6
GREEN = 7
RED = 8

COLOR_NAMES = {
    PINK: "Pink",
    MAROON: "Maroon",
    CYAN: "Cyan",
    PURPLE: "Purple",
    YELLOW: "Yellow",
    BLUE: "Blue",
    ORANGE: "Orange",
    GREEN: "Green",
    RED: "Red",
}

COLOR_HEX = {
    PINK: "#FF00C8",
    MAROON: "#A52A2A",
    CYAN: "#00FFFF",
    PURPLE: "#800080",
    YELLOW: "#EEEE00",
    BLUE: "#0000FF",
    ORANGE: "#FF8C00",
    GREEN: "#008000",
    RED: "#FF0000",
}

# Endpunkte: { farbe: [(x1,y1), (x2,y2)] }
ENDPOINTS = {
    PINK: [(0, 0), (2, 0)],
    MAROON: [(0, 1), (4, 2)],
    CYAN: [(4, 1), (7, 2)],
    PURPLE: [(7, 1), (3, 2)],
    YELLOW: [(0, 2), (6, 5)],
    BLUE: [(1, 2), (4, 4)],
    ORANGE: [(5, 2), (7, 3)],
    GREEN: [(4, 5), (1, 6)],
    RED: [(0, 6), (1, 7)],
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
    short = {PINK:"P", MAROON:"M", CYAN:"C", PURPLE:"V", YELLOW:"Y", BLUE:"B", ORANGE:"O", GREEN:"G", RED:"R"}
    for y in range(HEIGHT):
        row = ""
        for x in range(WIDTH):
            c = get_endpoint_color(x, y)
            row += (short[c] if c is not None else ".") + "  "
        print(" ", row)

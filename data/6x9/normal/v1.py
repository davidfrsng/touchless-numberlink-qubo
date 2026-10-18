# Flow Free instance, transcribed from the Flow Free app (level 43, pack not recorded), 6x9, 8 colors
#
#  P  .  .  .  P  R
#  G  .  R  .  .  .
#  Y  G  .  .  .  O
#  .  Y  .  .  .  .
#  .  .  .  .  M  B
#  .  B  .  .  .  C
#  .  .  .  O  .  .
#  C  M  .  .  .  .
#  .  .  .  .  .  .
#
# Koordinaten: (x, y), x = Spalte, y = Zeile, (0,0) = oben-links

WIDTH      = 6
HEIGHT     = 9
NUM_COLORS = 8

# Farben als Konstanten
PINK = 0
RED = 1
GREEN = 2
YELLOW = 3
ORANGE = 4
MAROON = 5
BLUE = 6
CYAN = 7

COLOR_NAMES = {
    PINK: "Pink",
    RED: "Red",
    GREEN: "Green",
    YELLOW: "Yellow",
    ORANGE: "Orange",
    MAROON: "Maroon",
    BLUE: "Blue",
    CYAN: "Cyan",
}

COLOR_HEX = {
    PINK: "#FF00C8",
    RED: "#FF0000",
    GREEN: "#008000",
    YELLOW: "#EEEE00",
    ORANGE: "#FF8C00",
    MAROON: "#A52A2A",
    BLUE: "#0000FF",
    CYAN: "#00FFFF",
}

# Endpunkte: { farbe: [(x1,y1), (x2,y2)] }
ENDPOINTS = {
    PINK: [(0, 0), (4, 0)],
    RED: [(5, 0), (2, 1)],
    GREEN: [(0, 1), (1, 2)],
    YELLOW: [(0, 2), (1, 3)],
    ORANGE: [(5, 2), (3, 6)],
    MAROON: [(4, 4), (1, 7)],
    BLUE: [(5, 4), (1, 5)],
    CYAN: [(5, 5), (0, 7)],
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
    short = {PINK:"P", RED:"R", GREEN:"G", YELLOW:"Y", ORANGE:"O", MAROON:"M", BLUE:"B", CYAN:"C"}
    for y in range(HEIGHT):
        row = ""
        for x in range(WIDTH):
            c = get_endpoint_color(x, y)
            row += (short[c] if c is not None else ".") + "  "
        print(" ", row)

# Flow Free instance, transcribed from the Flow Free app (level 14, pack not recorded), 7x7, 8 colors
#
#  .  .  .  .  .  .  .
#  .  O  M  R  C  P  .
#  .  .  G  .  .  .  R
#  .  O  B  .  .  .  .
#  .  B  .  G  .  Y  .
#  .  M  .  .  .  .  .
#  C  .  .  Y  .  .  P
#
# Koordinaten: (x, y), x = Spalte, y = Zeile, (0,0) = oben-links

WIDTH      = 7
HEIGHT     = 7
NUM_COLORS = 8

# Farben als Konstanten
ORANGE = 0
MAROON = 1
RED = 2
CYAN = 3
PINK = 4
GREEN = 5
BLUE = 6
YELLOW = 7

COLOR_NAMES = {
    ORANGE: "Orange",
    MAROON: "Maroon",
    RED: "Red",
    CYAN: "Cyan",
    PINK: "Pink",
    GREEN: "Green",
    BLUE: "Blue",
    YELLOW: "Yellow",
}

COLOR_HEX = {
    ORANGE: "#FF8C00",
    MAROON: "#A52A2A",
    RED: "#FF0000",
    CYAN: "#00FFFF",
    PINK: "#FF00C8",
    GREEN: "#008000",
    BLUE: "#0000FF",
    YELLOW: "#EEEE00",
}

# Endpunkte: { farbe: [(x1,y1), (x2,y2)] }
ENDPOINTS = {
    ORANGE: [(1, 1), (1, 3)],
    MAROON: [(2, 1), (1, 5)],
    RED: [(3, 1), (6, 2)],
    CYAN: [(4, 1), (0, 6)],
    PINK: [(5, 1), (6, 6)],
    GREEN: [(2, 2), (3, 4)],
    BLUE: [(2, 3), (1, 4)],
    YELLOW: [(5, 4), (3, 6)],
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
    short = {ORANGE:"O", MAROON:"M", RED:"R", CYAN:"C", PINK:"P", GREEN:"G", BLUE:"B", YELLOW:"Y"}
    for y in range(HEIGHT):
        row = ""
        for x in range(WIDTH):
            c = get_endpoint_color(x, y)
            row += (short[c] if c is not None else ".") + "  "
        print(" ", row)

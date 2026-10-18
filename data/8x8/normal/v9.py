# Flow Free instance, transcribed from the Flow Free app (level 5, pack not recorded), 8x8, 8 colors
#
#  .  .  .  .  G  B  .  .
#  G  M  .  .  .  .  .  .
#  B  C  .  .  Y  .  M  .
#  .  R  .  .  .  .  .  .
#  .  O  .  R  .  .  .  .
#  .  .  P  .  P  .  .  .
#  .  .  .  .  O  C  Y  .
#  .  .  .  .  .  .  .  .
#
# Koordinaten: (x, y), x = Spalte, y = Zeile, (0,0) = oben-links

WIDTH      = 8
HEIGHT     = 8
NUM_COLORS = 8

# Farben als Konstanten
GREEN = 0
BLUE = 1
MAROON = 2
CYAN = 3
YELLOW = 4
RED = 5
ORANGE = 6
PINK = 7

COLOR_NAMES = {
    GREEN: "Green",
    BLUE: "Blue",
    MAROON: "Maroon",
    CYAN: "Cyan",
    YELLOW: "Yellow",
    RED: "Red",
    ORANGE: "Orange",
    PINK: "Pink",
}

COLOR_HEX = {
    GREEN: "#008000",
    BLUE: "#0000FF",
    MAROON: "#A52A2A",
    CYAN: "#00FFFF",
    YELLOW: "#EEEE00",
    RED: "#FF0000",
    ORANGE: "#FF8C00",
    PINK: "#FF00C8",
}

# Endpunkte: { farbe: [(x1,y1), (x2,y2)] }
ENDPOINTS = {
    GREEN: [(4, 0), (0, 1)],
    BLUE: [(5, 0), (0, 2)],
    MAROON: [(1, 1), (6, 2)],
    CYAN: [(1, 2), (5, 6)],
    YELLOW: [(4, 2), (6, 6)],
    RED: [(1, 3), (3, 4)],
    ORANGE: [(1, 4), (4, 6)],
    PINK: [(2, 5), (4, 5)],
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
    short = {GREEN:"G", BLUE:"B", MAROON:"M", CYAN:"C", YELLOW:"Y", RED:"R", ORANGE:"O", PINK:"P"}
    for y in range(HEIGHT):
        row = ""
        for x in range(WIDTH):
            c = get_endpoint_color(x, y)
            row += (short[c] if c is not None else ".") + "  "
        print(" ", row)

# Flow Free instance, transcribed from the Flow Free app (level 40, pack not recorded), 6x8, 5 colors
#
#  .  Y  .  .  .  .
#  .  B  .  G  .  .
#  .  .  .  .  .  .
#  .  .  O  .  .  .
#  .  .  .  .  .  .
#  .  .  O  R  G  .
#  .  .  .  .  .  .
#  .  .  .  Y  B  R
#
# Koordinaten: (x, y), x = Spalte, y = Zeile, (0,0) = oben-links

WIDTH      = 6
HEIGHT     = 8
NUM_COLORS = 5

# Farben als Konstanten
YELLOW = 0
BLUE = 1
GREEN = 2
ORANGE = 3
RED = 4

COLOR_NAMES = {
    YELLOW: "Yellow",
    BLUE: "Blue",
    GREEN: "Green",
    ORANGE: "Orange",
    RED: "Red",
}

COLOR_HEX = {
    YELLOW: "#EEEE00",
    BLUE: "#0000FF",
    GREEN: "#008000",
    ORANGE: "#FF8C00",
    RED: "#FF0000",
}

# Endpunkte: { farbe: [(x1,y1), (x2,y2)] }
ENDPOINTS = {
    YELLOW: [(1, 0), (3, 7)],
    BLUE: [(1, 1), (4, 7)],
    GREEN: [(3, 1), (4, 5)],
    ORANGE: [(2, 3), (2, 5)],
    RED: [(3, 5), (5, 7)],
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
    short = {YELLOW:"Y", BLUE:"B", GREEN:"G", ORANGE:"O", RED:"R"}
    for y in range(HEIGHT):
        row = ""
        for x in range(WIDTH):
            c = get_endpoint_color(x, y)
            row += (short[c] if c is not None else ".") + "  "
        print(" ", row)

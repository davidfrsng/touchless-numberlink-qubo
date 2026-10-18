# Flow Free instance, transcribed from the Flow Free app (level 4, pack not recorded), 7x7, 5 colors
#
#  .  .  .  .  .  .  .
#  G  .  .  .  .  .  .
#  .  .  Y  .  .  .  .
#  .  .  .  .  Y  .  .
#  .  .  O  .  B  .  .
#  R  B  .  .  O  R  .
#  G  .  .  .  .  .  .
#
# Koordinaten: (x, y), x = Spalte, y = Zeile, (0,0) = oben-links

WIDTH      = 7
HEIGHT     = 7
NUM_COLORS = 5

# Farben als Konstanten
GREEN = 0
YELLOW = 1
ORANGE = 2
BLUE = 3
RED = 4

COLOR_NAMES = {
    GREEN: "Green",
    YELLOW: "Yellow",
    ORANGE: "Orange",
    BLUE: "Blue",
    RED: "Red",
}

COLOR_HEX = {
    GREEN: "#008000",
    YELLOW: "#EEEE00",
    ORANGE: "#FF8C00",
    BLUE: "#0000FF",
    RED: "#FF0000",
}

# Endpunkte: { farbe: [(x1,y1), (x2,y2)] }
ENDPOINTS = {
    GREEN: [(0, 1), (0, 6)],
    YELLOW: [(2, 2), (4, 3)],
    ORANGE: [(2, 4), (4, 5)],
    BLUE: [(4, 4), (1, 5)],
    RED: [(0, 5), (5, 5)],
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
    short = {GREEN:"G", YELLOW:"Y", ORANGE:"O", BLUE:"B", RED:"R"}
    for y in range(HEIGHT):
        row = ""
        for x in range(WIDTH):
            c = get_endpoint_color(x, y)
            row += (short[c] if c is not None else ".") + "  "
        print(" ", row)

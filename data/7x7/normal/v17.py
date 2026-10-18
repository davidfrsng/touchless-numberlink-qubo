# Flow Free instance, transcribed from the Flow Free app (level 7, pack not recorded), 7x7, 5 colors
#
#  .  .  .  .  .  .  .
#  G  R  .  .  .  R  .
#  O  G  .  .  .  .  .
#  .  B  .  B  .  .  .
#  .  Y  O  .  .  Y  .
#  .  .  .  .  .  .  .
#  .  .  .  .  .  .  .
#
# Koordinaten: (x, y), x = Spalte, y = Zeile, (0,0) = oben-links

WIDTH      = 7
HEIGHT     = 7
NUM_COLORS = 5

# Farben als Konstanten
GREEN = 0
RED = 1
ORANGE = 2
BLUE = 3
YELLOW = 4

COLOR_NAMES = {
    GREEN: "Green",
    RED: "Red",
    ORANGE: "Orange",
    BLUE: "Blue",
    YELLOW: "Yellow",
}

COLOR_HEX = {
    GREEN: "#008000",
    RED: "#FF0000",
    ORANGE: "#FF8C00",
    BLUE: "#0000FF",
    YELLOW: "#EEEE00",
}

# Endpunkte: { farbe: [(x1,y1), (x2,y2)] }
ENDPOINTS = {
    GREEN: [(0, 1), (1, 2)],
    RED: [(1, 1), (5, 1)],
    ORANGE: [(0, 2), (2, 4)],
    BLUE: [(1, 3), (3, 3)],
    YELLOW: [(1, 4), (5, 4)],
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
    short = {GREEN:"G", RED:"R", ORANGE:"O", BLUE:"B", YELLOW:"Y"}
    for y in range(HEIGHT):
        row = ""
        for x in range(WIDTH):
            c = get_endpoint_color(x, y)
            row += (short[c] if c is not None else ".") + "  "
        print(" ", row)

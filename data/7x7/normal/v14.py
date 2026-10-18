# Flow Free instance, transcribed from the Flow Free app (level 26, pack not recorded), 7x7, 5 colors
#
#  .  G  B  .  .  .  .
#  .  .  .  .  .  O  .
#  .  .  R  .  .  .  .
#  .  .  .  .  .  .  .
#  .  G  .  .  .  O  .
#  Y  .  .  R  .  Y  .
#  B  .  .  .  .  .  .
#
# Koordinaten: (x, y), x = Spalte, y = Zeile, (0,0) = oben-links

WIDTH      = 7
HEIGHT     = 7
NUM_COLORS = 5

# Farben als Konstanten
GREEN = 0
BLUE = 1
ORANGE = 2
RED = 3
YELLOW = 4

COLOR_NAMES = {
    GREEN: "Green",
    BLUE: "Blue",
    ORANGE: "Orange",
    RED: "Red",
    YELLOW: "Yellow",
}

COLOR_HEX = {
    GREEN: "#008000",
    BLUE: "#0000FF",
    ORANGE: "#FF8C00",
    RED: "#FF0000",
    YELLOW: "#EEEE00",
}

# Endpunkte: { farbe: [(x1,y1), (x2,y2)] }
ENDPOINTS = {
    GREEN: [(1, 0), (1, 4)],
    BLUE: [(2, 0), (0, 6)],
    ORANGE: [(5, 1), (5, 4)],
    RED: [(2, 2), (3, 5)],
    YELLOW: [(0, 5), (5, 5)],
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
    short = {GREEN:"G", BLUE:"B", ORANGE:"O", RED:"R", YELLOW:"Y"}
    for y in range(HEIGHT):
        row = ""
        for x in range(WIDTH):
            c = get_endpoint_color(x, y)
            row += (short[c] if c is not None else ".") + "  "
        print(" ", row)

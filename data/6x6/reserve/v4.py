# Flow Free instance, transcribed from the Flow Free app (level 74, pack not recorded), 6x6, 5 colors
#
#  .  .  .  B  .  .
#  .  Y  .  .  R  .
#  .  .  .  .  Y  .
#  .  .  .  .  O  B
#  .  .  G  .  .  .
#  R  .  .  .  O  G
#
# Koordinaten: (x, y), x = Spalte, y = Zeile, (0,0) = oben-links

WIDTH      = 6
HEIGHT     = 6
NUM_COLORS = 5

# Farben als Konstanten
BLUE = 0
YELLOW = 1
RED = 2
ORANGE = 3
GREEN = 4

COLOR_NAMES = {
    BLUE: "Blue",
    YELLOW: "Yellow",
    RED: "Red",
    ORANGE: "Orange",
    GREEN: "Green",
}

COLOR_HEX = {
    BLUE: "#0000FF",
    YELLOW: "#EEEE00",
    RED: "#FF0000",
    ORANGE: "#FF8C00",
    GREEN: "#008000",
}

# Endpunkte: { farbe: [(x1,y1), (x2,y2)] }
ENDPOINTS = {
    BLUE: [(3, 0), (5, 3)],
    YELLOW: [(1, 1), (4, 2)],
    RED: [(4, 1), (0, 5)],
    ORANGE: [(4, 3), (4, 5)],
    GREEN: [(2, 4), (5, 5)],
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
    short = {BLUE:"B", YELLOW:"Y", RED:"R", ORANGE:"O", GREEN:"G"}
    for y in range(HEIGHT):
        row = ""
        for x in range(WIDTH):
            c = get_endpoint_color(x, y)
            row += (short[c] if c is not None else ".") + "  "
        print(" ", row)

# Flow Free instance, transcribed from the Flow Free app (level 20, pack not recorded), 7x7, 7 colors
#
#  .  .  .  .  .  .  R
#  .  P  .  .  R  .  G
#  .  .  P  .  C  .  B
#  O  C  .  .  .  .  .
#  .  .  G  .  .  O  .
#  Y  .  .  .  .  Y  .
#  .  .  .  .  .  B  .
#
# Koordinaten: (x, y), x = Spalte, y = Zeile, (0,0) = oben-links

WIDTH      = 7
HEIGHT     = 7
NUM_COLORS = 7

# Farben als Konstanten
RED = 0
PINK = 1
GREEN = 2
CYAN = 3
BLUE = 4
ORANGE = 5
YELLOW = 6

COLOR_NAMES = {
    RED: "Red",
    PINK: "Pink",
    GREEN: "Green",
    CYAN: "Cyan",
    BLUE: "Blue",
    ORANGE: "Orange",
    YELLOW: "Yellow",
}

COLOR_HEX = {
    RED: "#FF0000",
    PINK: "#FF00C8",
    GREEN: "#008000",
    CYAN: "#00FFFF",
    BLUE: "#0000FF",
    ORANGE: "#FF8C00",
    YELLOW: "#EEEE00",
}

# Endpunkte: { farbe: [(x1,y1), (x2,y2)] }
ENDPOINTS = {
    RED: [(6, 0), (4, 1)],
    PINK: [(1, 1), (2, 2)],
    GREEN: [(6, 1), (2, 4)],
    CYAN: [(4, 2), (1, 3)],
    BLUE: [(6, 2), (5, 6)],
    ORANGE: [(0, 3), (5, 4)],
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
    short = {RED:"R", PINK:"P", GREEN:"G", CYAN:"C", BLUE:"B", ORANGE:"O", YELLOW:"Y"}
    for y in range(HEIGHT):
        row = ""
        for x in range(WIDTH):
            c = get_endpoint_color(x, y)
            row += (short[c] if c is not None else ".") + "  "
        print(" ", row)

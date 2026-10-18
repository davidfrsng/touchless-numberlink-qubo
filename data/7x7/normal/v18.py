# Flow Free instance, transcribed from the Flow Free app (level 39, pack not recorded), 7x7, 7 colors
#
#  .  .  .  .  .  .  .
#  .  B  .  .  .  .  R
#  .  G  .  .  .  .  .
#  .  .  .  O  .  G  .
#  .  .  P  .  C  .  B
#  .  .  .  P  Y  .  .
#  .  R  .  O  .  Y  C
#
# Koordinaten: (x, y), x = Spalte, y = Zeile, (0,0) = oben-links

WIDTH      = 7
HEIGHT     = 7
NUM_COLORS = 7

# Farben als Konstanten
BLUE = 0
RED = 1
GREEN = 2
ORANGE = 3
PINK = 4
CYAN = 5
YELLOW = 6

COLOR_NAMES = {
    BLUE: "Blue",
    RED: "Red",
    GREEN: "Green",
    ORANGE: "Orange",
    PINK: "Pink",
    CYAN: "Cyan",
    YELLOW: "Yellow",
}

COLOR_HEX = {
    BLUE: "#0000FF",
    RED: "#FF0000",
    GREEN: "#008000",
    ORANGE: "#FF8C00",
    PINK: "#FF00C8",
    CYAN: "#00FFFF",
    YELLOW: "#EEEE00",
}

# Endpunkte: { farbe: [(x1,y1), (x2,y2)] }
ENDPOINTS = {
    BLUE: [(1, 1), (6, 4)],
    RED: [(6, 1), (1, 6)],
    GREEN: [(1, 2), (5, 3)],
    ORANGE: [(3, 3), (3, 6)],
    PINK: [(2, 4), (3, 5)],
    CYAN: [(4, 4), (6, 6)],
    YELLOW: [(4, 5), (5, 6)],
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
    short = {BLUE:"B", RED:"R", GREEN:"G", ORANGE:"O", PINK:"P", CYAN:"C", YELLOW:"Y"}
    for y in range(HEIGHT):
        row = ""
        for x in range(WIDTH):
            c = get_endpoint_color(x, y)
            row += (short[c] if c is not None else ".") + "  "
        print(" ", row)

# Flow Free instance, transcribed from the Flow Free app (level 37, pack not recorded), 6x8, 7 colors
#
#  Y  .  O  R  .  .
#  .  .  .  .  C  .
#  Y  .  .  .  B  R
#  O  .  C  .  P  .
#  P  .  G  .  G  .
#  .  .  B  .  .  .
#  .  .  .  .  .  .
#  .  .  .  .  .  .
#
# Koordinaten: (x, y), x = Spalte, y = Zeile, (0,0) = oben-links

WIDTH      = 6
HEIGHT     = 8
NUM_COLORS = 7

# Farben als Konstanten
YELLOW = 0
ORANGE = 1
RED = 2
CYAN = 3
BLUE = 4
PINK = 5
GREEN = 6

COLOR_NAMES = {
    YELLOW: "Yellow",
    ORANGE: "Orange",
    RED: "Red",
    CYAN: "Cyan",
    BLUE: "Blue",
    PINK: "Pink",
    GREEN: "Green",
}

COLOR_HEX = {
    YELLOW: "#EEEE00",
    ORANGE: "#FF8C00",
    RED: "#FF0000",
    CYAN: "#00FFFF",
    BLUE: "#0000FF",
    PINK: "#FF00C8",
    GREEN: "#008000",
}

# Endpunkte: { farbe: [(x1,y1), (x2,y2)] }
ENDPOINTS = {
    YELLOW: [(0, 0), (0, 2)],
    ORANGE: [(2, 0), (0, 3)],
    RED: [(3, 0), (5, 2)],
    CYAN: [(4, 1), (2, 3)],
    BLUE: [(4, 2), (2, 5)],
    PINK: [(4, 3), (0, 4)],
    GREEN: [(2, 4), (4, 4)],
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
    short = {YELLOW:"Y", ORANGE:"O", RED:"R", CYAN:"C", BLUE:"B", PINK:"P", GREEN:"G"}
    for y in range(HEIGHT):
        row = ""
        for x in range(WIDTH):
            c = get_endpoint_color(x, y)
            row += (short[c] if c is not None else ".") + "  "
        print(" ", row)

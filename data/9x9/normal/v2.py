# Flow Free instance, transcribed from the Flow Free app (level 21, pack not recorded), 9x9, 10 colors
#
#  G  Y  R  W  .  .  W  V  .
#  .  .  .  .  .  P  .  M  .
#  .  .  B  .  .  R  .  .  V
#  .  .  .  .  .  .  .  .  .
#  .  G  .  .  O  .  .  .  .
#  C  .  C  .  .  .  .  P  .
#  .  .  .  .  .  O  .  B  .
#  .  M  .  .  .  .  .  .  .
#  .  .  .  .  .  .  .  .  Y
#
# Koordinaten: (x, y), x = Spalte, y = Zeile, (0,0) = oben-links

WIDTH      = 9
HEIGHT     = 9
NUM_COLORS = 10

# Farben als Konstanten
GREEN = 0
YELLOW = 1
RED = 2
WHITE = 3
PURPLE = 4
PINK = 5
MAROON = 6
BLUE = 7
ORANGE = 8
CYAN = 9

COLOR_NAMES = {
    GREEN: "Green",
    YELLOW: "Yellow",
    RED: "Red",
    WHITE: "White",
    PURPLE: "Purple",
    PINK: "Pink",
    MAROON: "Maroon",
    BLUE: "Blue",
    ORANGE: "Orange",
    CYAN: "Cyan",
}

COLOR_HEX = {
    GREEN: "#008000",
    YELLOW: "#EEEE00",
    RED: "#FF0000",
    WHITE: "#FFFFFF",
    PURPLE: "#800080",
    PINK: "#FF00C8",
    MAROON: "#A52A2A",
    BLUE: "#0000FF",
    ORANGE: "#FF8C00",
    CYAN: "#00FFFF",
}

# Endpunkte: { farbe: [(x1,y1), (x2,y2)] }
ENDPOINTS = {
    GREEN: [(0, 0), (1, 4)],
    YELLOW: [(1, 0), (8, 8)],
    RED: [(2, 0), (5, 2)],
    WHITE: [(3, 0), (6, 0)],
    PURPLE: [(7, 0), (8, 2)],
    PINK: [(5, 1), (7, 5)],
    MAROON: [(7, 1), (1, 7)],
    BLUE: [(2, 2), (7, 6)],
    ORANGE: [(4, 4), (5, 6)],
    CYAN: [(0, 5), (2, 5)],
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
    short = {GREEN:"G", YELLOW:"Y", RED:"R", WHITE:"W", PURPLE:"V", PINK:"P", MAROON:"M", BLUE:"B", ORANGE:"O", CYAN:"C"}
    for y in range(HEIGHT):
        row = ""
        for x in range(WIDTH):
            c = get_endpoint_color(x, y)
            row += (short[c] if c is not None else ".") + "  "
        print(" ", row)

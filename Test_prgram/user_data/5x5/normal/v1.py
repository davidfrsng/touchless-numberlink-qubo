# Flow-Free Instanz (manuell erstellt), 5x5, 5 Farben
#
#  .  .  .  .  c1
#  .  c2  c3  c4  c5
#  .  .  .  .  .
#  .  .  .  .  .
#  c1  c2  c3  c4  c5
#
# Koordinaten: (x, y), x = Spalte, y = Zeile, (0,0) = oben-links

WIDTH      = 5
HEIGHT     = 5
NUM_COLORS = 5

# Farben als Konstanten
COLOR1 = 0
COLOR2 = 1
COLOR3 = 2
COLOR4 = 3
COLOR5 = 4

COLOR_NAMES = {
    COLOR1: "Color1",
    COLOR2: "Color2",
    COLOR3: "Color3",
    COLOR4: "Color4",
    COLOR5: "Color5",
}

COLOR_HEX = {
    COLOR1: "#F54242",
    COLOR2: "#4287F5",
    COLOR3: "#42F54E",
    COLOR4: "#F5A742",
    COLOR5: "#C342F5",
}

# Endpunkte: { farbe: [(x1,y1), (x2,y2)] }
ENDPOINTS = {
    COLOR1: [(0, 4), (4, 0)],
    COLOR2: [(1, 1), (1, 4)],
    COLOR3: [(2, 1), (2, 4)],
    COLOR4: [(3, 1), (3, 4)],
    COLOR5: [(4, 1), (4, 4)],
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
    short = {COLOR1:"c1", COLOR2:"c2", COLOR3:"c3", COLOR4:"c4", COLOR5:"c5"}
    for y in range(HEIGHT):
        row = ""
        for x in range(WIDTH):
            c = get_endpoint_color(x, y)
            row += (short[c] if c is not None else ".") + "  "
        print(" ", row)

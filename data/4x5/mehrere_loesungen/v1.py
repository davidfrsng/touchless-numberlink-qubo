# Flow Free 4x5 (H=4, W=5), 3 Farben — Instanz "xxxx3,x1x2x,x2x1x,3xxxx":
#
#  .  .  .  .  3
#  .  1  .  2  .
#  .  2  .  1  .
#  3  .  .  .  .
#
# Mehrere Lösungen (>= 4): 180°-Drehsymmetrie + alternative Pfad-Topologien.
# Koordinaten: (x, y), x = Spalte, y = Zeile, (0,0) = oben-links

WIDTH      = 5
HEIGHT     = 4
NUM_COLORS = 3

C1 = 0  # Puzzle-Label "1"
C2 = 1  # Puzzle-Label "2"
C3 = 2  # Puzzle-Label "3"

COLOR_NAMES = {
    C1: "1",
    C2: "2",
    C3: "3",
}

COLOR_HEX = {
    C1: "#F54242",  # rot
    C2: "#4287F5",  # blau
    C3: "#42F54E",  # grün
}

ENDPOINTS = {
    C1: [(1, 1), (3, 2)],
    C2: [(3, 1), (1, 2)],
    C3: [(4, 0), (0, 3)],
}


def cell_index(x, y):
    return y * WIDTH + x


def variable_index(x, y, c):
    return cell_index(x, y) * NUM_COLORS + c


def neighbors(x, y):
    result = []
    for dx, dy in [(-1, 0), (1, 0), (0, -1), (0, 1)]:
        nx, ny = x + dx, y + dy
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
        print(f"  {COLOR_NAMES[c]}: {pts[0]} → {pts[1]}")
    print()
    print("Gitter:")
    for y in range(HEIGHT):
        row = ""
        for x in range(WIDTH):
            c = get_endpoint_color(x, y)
            row += (COLOR_NAMES[c] if c is not None else ".") + "  "
        print(" ", row)

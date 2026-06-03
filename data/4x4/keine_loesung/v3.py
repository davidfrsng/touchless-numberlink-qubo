# Flow Free 4x4, 2 Farben — Instanz "2xx1,xxxx,xxxx,1xx2":
#
#  2  .  .  1
#  .  .  .  .
#  .  .  .  .
#  1  .  .  2
#
# Endpunkte über Kreuz angeordnet → keine kreuzungsfreie Pfadbelegung
# möglich, die alle Zellen abdeckt. Test-Instanz für "no solution".

WIDTH      = 4
HEIGHT     = 4
NUM_COLORS = 2

C1 = 0  # Puzzle-Label "1"
C2 = 1  # Puzzle-Label "2"

COLOR_NAMES = {C1: "1", C2: "2"}
COLOR_HEX = {
    C1: "#F54242",
    C2: "#4287F5",
}

ENDPOINTS = {
    C1: [(3, 0), (0, 3)],
    C2: [(0, 0), (3, 3)],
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
    for c, pts in ENDPOINTS.items():
        print(f"  {COLOR_NAMES[c]}: {pts[0]} → {pts[1]}")
    for y in range(HEIGHT):
        row = ""
        for x in range(WIDTH):
            c = get_endpoint_color(x, y)
            row += (COLOR_NAMES[c] if c is not None else ".") + "  "
        print(" ", row)

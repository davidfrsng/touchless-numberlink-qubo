# User-Instanz 'Dave' — generiert via Webapp
WIDTH      = 6
HEIGHT     = 8
NUM_COLORS = 6

COLOR_NAMES = {
    0: "1",
    1: "2",
    2: "3",
    3: "4",
    4: "5",
    5: "6",
}

COLOR_HEX = {
    0: "#F54242",
    1: "#4287F5",
    2: "#42F54E",
    3: "#F5C842",
    4: "#A142F5",
    5: "#42F5E8",
}

ENDPOINTS = {
    0: [(0, 0), (5, 7)],
    1: [(0, 1), (4, 7)],
    2: [(0, 2), (3, 7)],
    3: [(0, 3), (2, 7)],
    4: [(0, 5), (0, 7)],
    5: [(1, 5), (1, 7)],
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

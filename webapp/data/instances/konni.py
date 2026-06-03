# User-Instanz 'konni' — generiert via Webapp
WIDTH      = 4
HEIGHT     = 4
NUM_COLORS = 3

COLOR_NAMES = {
    0: "1",
    1: "2",
    2: "3",
}

COLOR_HEX = {
    0: "#F54242",
    1: "#4287F5",
    2: "#42F54E",
}

ENDPOINTS = {
    0: [(2, 1), (3, 3)],
    1: [(2, 2), (3, 0)],
    2: [(1, 1), (1, 2)],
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

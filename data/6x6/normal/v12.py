# Flow Free instance, transcribed from the Flow Free app (pack/level not recorded), 6x6, 3 colors
"""
Flow Free 6x6 - Normal v12

Layout (x = leer):
    m x x x x x
    x x x x x x
    x x x b x x
    x x x x x x
    x r x x m r
    x x x x x b

Farb-Indizes: 0=m, 1=b, 2=r
"""

WIDTH = 6
HEIGHT = 6
NUM_COLORS = 3

COLOR_NAMES = {
    0: "Magenta",
    1: "Blue",
    2: "Red"
}

COLOR_HEX = {
    0: "#F542F5",
    1: "#4287F5",
    2: "#F54242"
}

# Endpunkte: color_id -> [(x1,y1), (x2,y2)]
ENDPOINTS = {
    0: [(0, 0), (4, 4)],   # m
    1: [(3, 2), (5, 5)],   # b
    2: [(1, 4), (5, 4)],   # r
}


def variable_index(x, y, c):
    return (y * WIDTH + x) * NUM_COLORS + c


def neighbors(x, y):
    result = []
    for dx, dy in ((0, 1), (0, -1), (1, 0), (-1, 0)):
        nx, ny = x + dx, y + dy
        if 0 <= nx < WIDTH and 0 <= ny < HEIGHT:
            result.append((nx, ny))
    return result


def is_endpoint(x, y, c):
    return (x, y) in ENDPOINTS[c]


def get_endpoint_color(x, y):
    for c, pts in ENDPOINTS.items():
        if (x, y) in pts:
            return c
    return None

# Flow Free instance, transcribed from the Flow Free app (pack/level not recorded), 5x5, 4 colors
"""
Flow Free 5x5 - Normal v2

Layout (x = leer):
    r x m g b
    b x x x x
    x x m x x
    x x r g x
    x x x x x

Farb-Indizes: 0=r, 1=m, 2=g, 3=b
"""

WIDTH = 5
HEIGHT = 5
NUM_COLORS = 4

COLOR_NAMES = {
    0: "Red",
    1: "Magenta",
    2: "Green",
    3: "Blue"
}

COLOR_HEX = {
    0: "#F54242",
    1: "#F542F5",
    2: "#42F54E",
    3: "#4287F5"
}

# Endpunkte: color_id -> [(x1,y1), (x2,y2)]
ENDPOINTS = {
    0: [(0, 0), (2, 3)],   # r
    1: [(2, 0), (2, 2)],   # m
    2: [(3, 0), (3, 3)],   # g
    3: [(4, 0), (0, 1)],   # b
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

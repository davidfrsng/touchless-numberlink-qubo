# Flow Free instance, transcribed from the Flow Free app (pack/level not recorded), 5x5, 4 colors
"""
Flow Free 5x5 - Normal v5

Layout (x = leer):
    b x x g x
    m x x x x
    g x m b x
    x r x r x
    x x x x x

Farb-Indizes: 0=b, 1=g, 2=m, 3=r
"""

WIDTH = 5
HEIGHT = 5
NUM_COLORS = 4

COLOR_NAMES = {
    0: "Blue",
    1: "Green",
    2: "Magenta",
    3: "Red"
}

COLOR_HEX = {
    0: "#4287F5",
    1: "#42F54E",
    2: "#F542F5",
    3: "#F54242"
}

# Endpunkte: color_id -> [(x1,y1), (x2,y2)]
ENDPOINTS = {
    0: [(0, 0), (3, 2)],   # b
    1: [(3, 0), (0, 2)],   # g
    2: [(0, 1), (2, 2)],   # m
    3: [(1, 3), (3, 3)],   # r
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

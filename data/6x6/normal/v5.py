# Flow Free instance, transcribed from the Flow Free app (pack/level not recorded), 6x6, 5 colors
"""
Flow Free 6x6 - Normal v5

Layout (x = leer):
    x x x x x o
    x x x x x x
    x g r x x x
    o x x m x x
    m x x b r x
    b x x g x x

Farb-Indizes: 0=g, 1=r, 2=o, 3=m, 4=b
"""

WIDTH = 6
HEIGHT = 6
NUM_COLORS = 5

COLOR_NAMES = {
    0: "Green",
    1: "Red",
    2: "Orange",
    3: "Magenta",
    4: "Blue",
}

COLOR_HEX = {
    0: "#42F54E",
    1: "#F54242",
    2: "#F5A442",
    3: "#F542F5",
    4: "#4287F5",
}

# Endpunkte: color_id -> [(x1,y1), (x2,y2)]
ENDPOINTS = {
    0: [(1, 2), (3, 5)],   # g
    1: [(2, 2), (4, 4)],   # r
    2: [(5, 0), (0, 3)],   # o
    3: [(3, 3), (0, 4)],   # m
    4: [(3, 4), (0, 5)],   # b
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

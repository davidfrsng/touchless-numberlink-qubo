# Flow Free instance, transcribed from the Flow Free app (pack/level not recorded), 6x6, 5 colors
"""
Flow Free 6x6 - Normal v7

Layout (x = leer):
    b x r x x x
    g x x x m x
    x x o b x x
    x x r x m x
    x x x x x x
    x g x x x o

Farb-Indizes: 0=b, 1=r, 2=g, 3=m, 4=o
"""

WIDTH = 6
HEIGHT = 6
NUM_COLORS = 5

COLOR_NAMES = {
    0: "Blue",
    1: "Red",
    2: "Green",
    3: "Magenta",
    4: "Orange"
}

COLOR_HEX = {
    0: "#4287F5",
    1: "#F54242",
    2: "#42F54E",
    3: "#F542F5",
    4: "#F5A442"
}

# Endpunkte: color_id -> [(x1,y1), (x2,y2)]
ENDPOINTS = {
    0: [(0, 0), (3, 2)],   # b
    1: [(2, 0), (2, 3)],   # r
    2: [(0, 1), (1, 5)],   # g
    3: [(4, 1), (4, 3)],   # m
    4: [(2, 2), (5, 5)],   # o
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

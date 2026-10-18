# Flow Free instance, transcribed from the Flow Free app (pack/level not recorded), 6x6, 6 colors
"""
Flow Free 6x6 - Normal v4

Layout (x = leer):
    x x x r h o
    x g x x x x
    r x h x m x
    g x m x x x
    o x x x x d
    d x x x x x

Farb-Indizes: 0=r, 1=h, 2=o, 3=g, 4=m, 5=d
"""

WIDTH = 6
HEIGHT = 6
NUM_COLORS = 6

COLOR_NAMES = {
    0: "Red",
    1: "Cyan",
    2: "Orange",
    3: "Green",
    4: "Magenta",
    5: "Blue",
}

COLOR_HEX = {
    0: "#F54242",
    1: "#42D7F5",
    2: "#F5A442",
    3: "#42F54E",
    4: "#F542F5",
    5: "#4287F5",
}

# Endpunkte: color_id -> [(x1,y1), (x2,y2)]
ENDPOINTS = {
    0: [(3, 0), (0, 2)],   # r
    1: [(4, 0), (2, 2)],   # h
    2: [(5, 0), (0, 4)],   # o
    3: [(1, 1), (0, 3)],   # g
    4: [(4, 2), (2, 3)],   # m
    5: [(5, 4), (0, 5)],   # d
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

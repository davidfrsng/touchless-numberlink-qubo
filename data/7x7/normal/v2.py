# Flow Free instance, transcribed from the Flow Free app (pack/level not recorded), 7x7, 7 colors
"""
Flow Free 7x7 - Normal v2

Layout (x = leer):
    x x x x x x x
    x h g x x x x
    x x r x x x b
    x x o l x x g
    b h x x x r l
    o x x x x x x
    m x x x x x m

Farb-Indizes: 0=h, 1=g, 2=r, 3=b, 4=o, 5=l, 6=m
"""

WIDTH = 7
HEIGHT = 7
NUM_COLORS = 7

COLOR_NAMES = {
    0: "Cyan",
    1: "Green",
    2: "Red",
    3: "Blue",
    4: "Orange",
    5: "Purple",
    6: "Magenta"
}

COLOR_HEX = {
    0: "#42D7F5",
    1: "#42F54E",
    2: "#F54242",
    3: "#4287F5",
    4: "#F5A442",
    5: "#9B42F5",
    6: "#F542F5"
}

# Endpunkte: color_id -> [(x1,y1), (x2,y2)]
ENDPOINTS = {
    0: [(1, 1), (1, 4)],   # h
    1: [(2, 1), (6, 3)],   # g
    2: [(2, 2), (5, 4)],   # r
    3: [(6, 2), (0, 4)],   # b
    4: [(2, 3), (0, 5)],   # o
    5: [(3, 3), (6, 4)],   # l
    6: [(0, 6), (6, 6)],   # m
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

# Flow Free instance, transcribed from the Flow Free app (pack/level not recorded), 6x6, 7 colors
"""
Flow Free 6x6 - Normal v6

Layout (x = leer):
    l x m x x m
    r x g x x x
    x x x x l x
    x o h x b g
    x x x x x b
    x r o x x h

Farb-Indizes: 0=l, 1=m, 2=r, 3=g, 4=o, 5=h, 6=b
"""

WIDTH = 6
HEIGHT = 6
NUM_COLORS = 7

COLOR_NAMES = {
    0: "Purple",
    1: "Magenta",
    2: "Red",
    3: "Green",
    4: "Orange",
    5: "Cyan",
    6: "Blue"
}

COLOR_HEX = {
    0: "#9B42F5",
    1: "#F542F5",
    2: "#F54242",
    3: "#42F54E",
    4: "#F5A442",
    5: "#42D7F5",
    6: "#4287F5"
}

# Endpunkte: color_id -> [(x1,y1), (x2,y2)]
ENDPOINTS = {
    0: [(0, 0), (4, 2)],   # l
    1: [(2, 0), (5, 0)],   # m
    2: [(0, 1), (1, 5)],   # r
    3: [(2, 1), (5, 3)],   # g
    4: [(1, 3), (2, 5)],   # o
    5: [(2, 3), (5, 5)],   # h
    6: [(4, 3), (5, 4)],   # b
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

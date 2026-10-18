# Flow Free instance, transcribed from the Flow Free app (pack/level not recorded), 6x6, 7 colors
"""
Flow Free 6x6 - Normal v13

Layout (x = leer):
    x x r b x b
    r x h g x x
    h x m x x x
    x x x x x x
    l x o x m x
    o x l x g x

Farb-Indizes: 0=r, 1=b, 2=h, 3=g, 4=m, 5=l, 6=o
"""

WIDTH = 6
HEIGHT = 6
NUM_COLORS = 7

COLOR_NAMES = {
    0: "Red",
    1: "Blue",
    2: "Cyan",
    3: "Green",
    4: "Magenta",
    5: "Purple",
    6: "Orange"
}

COLOR_HEX = {
    0: "#F54242",
    1: "#4287F5",
    2: "#42D7F5",
    3: "#42F54E",
    4: "#F542F5",
    5: "#9B42F5",
    6: "#F5A442"
}

# Endpunkte: color_id -> [(x1,y1), (x2,y2)]
ENDPOINTS = {
    0: [(2, 0), (0, 1)],   # r
    1: [(3, 0), (5, 0)],   # b
    2: [(2, 1), (0, 2)],   # h
    3: [(3, 1), (4, 5)],   # g
    4: [(2, 2), (4, 4)],   # m
    5: [(0, 4), (2, 5)],   # l
    6: [(2, 4), (0, 5)],   # o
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

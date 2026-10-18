# Flow Free instance, transcribed from the Flow Free app (pack/level not recorded), 6x6, 6 colors
"""
Flow Free 6x6 - Normal v11

Layout (x = leer):
    x x x x x x
    x x m r b x
    x x h x x g
    x m x x x x
    g h x x x x
    o x x o r b

Farb-Indizes: 0=m, 1=r, 2=b, 3=h, 4=g, 5=o
"""

WIDTH = 6
HEIGHT = 6
NUM_COLORS = 6

COLOR_NAMES = {
    0: "Magenta",
    1: "Red",
    2: "Blue",
    3: "Cyan",
    4: "Green",
    5: "Orange"
}

COLOR_HEX = {
    0: "#F542F5",
    1: "#F54242",
    2: "#4287F5",
    3: "#42D7F5",
    4: "#42F54E",
    5: "#F5A442"
}

# Endpunkte: color_id -> [(x1,y1), (x2,y2)]
ENDPOINTS = {
    0: [(2, 1), (1, 3)],   # m
    1: [(3, 1), (4, 5)],   # r
    2: [(4, 1), (5, 5)],   # b
    3: [(2, 2), (1, 4)],   # h
    4: [(5, 2), (0, 4)],   # g
    5: [(0, 5), (3, 5)],   # o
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

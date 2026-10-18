# Flow Free instance, transcribed from the Flow Free app (pack/level not recorded), 6x6, 6 colors
"""
Flow Free 6x6 - Normal v10

Layout (x = leer):
    x x x x b h
    x o x x x x
    x r x x b x
    m g o r g h
    x x x x x m
    x x x x x x

Farb-Indizes: 0=b, 1=h, 2=o, 3=r, 4=m, 5=g
"""

WIDTH = 6
HEIGHT = 6
NUM_COLORS = 6

COLOR_NAMES = {
    0: "Blue",
    1: "Cyan",
    2: "Orange",
    3: "Red",
    4: "Magenta",
    5: "Green"
}

COLOR_HEX = {
    0: "#4287F5",
    1: "#42D7F5",
    2: "#F5A442",
    3: "#F54242",
    4: "#F542F5",
    5: "#42F54E"
}

# Endpunkte: color_id -> [(x1,y1), (x2,y2)]
ENDPOINTS = {
    0: [(4, 0), (4, 2)],   # b
    1: [(5, 0), (5, 3)],   # h
    2: [(1, 1), (2, 3)],   # o
    3: [(1, 2), (3, 3)],   # r
    4: [(0, 3), (5, 4)],   # m
    5: [(1, 3), (4, 3)],   # g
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

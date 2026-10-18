# Flow Free instance, transcribed from the Flow Free app (pack/level not recorded), 6x6, 4 colors
"""
Flow Free 6x6 - Normal v9

Layout (x = leer):
    x x x x x r
    x x x x x x
    x x g b x x
    x x x m x x
    x b x x g x
    m r x x x x

Farb-Indizes: 0=r, 1=g, 2=b, 3=m
"""

WIDTH = 6
HEIGHT = 6
NUM_COLORS = 4

COLOR_NAMES = {
    0: "Red",
    1: "Green",
    2: "Blue",
    3: "Magenta"
}

COLOR_HEX = {
    0: "#F54242",
    1: "#42F54E",
    2: "#4287F5",
    3: "#F542F5"
}

# Endpunkte: color_id -> [(x1,y1), (x2,y2)]
ENDPOINTS = {
    0: [(5, 0), (1, 5)],   # r
    1: [(2, 2), (4, 4)],   # g
    2: [(3, 2), (1, 4)],   # b
    3: [(3, 3), (0, 5)],   # m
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

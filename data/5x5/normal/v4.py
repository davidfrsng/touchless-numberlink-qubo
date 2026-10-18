# Flow Free instance, transcribed from the Flow Free app (pack/level not recorded), 5x5, 4 colors
"""
Flow Free 5x5 - Normal v4

Layout (x = leer):
    g x b r m
    x x x x x
    x x x m x
    x b x x r
    x x x x g

Farb-Indizes: 0=g, 1=b, 2=r, 3=m
"""

WIDTH = 5
HEIGHT = 5
NUM_COLORS = 4

COLOR_NAMES = {
    0: "Green",
    1: "Blue",
    2: "Red",
    3: "Magenta"
}

COLOR_HEX = {
    0: "#42F54E",
    1: "#4287F5",
    2: "#F54242",
    3: "#F542F5"
}

# Endpunkte: color_id -> [(x1,y1), (x2,y2)]
ENDPOINTS = {
    0: [(0, 0), (4, 4)],   # g
    1: [(2, 0), (1, 3)],   # b
    2: [(3, 0), (4, 3)],   # r
    3: [(4, 0), (3, 2)],   # m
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

# Flow Free instance, transcribed from the Flow Free app (pack/level not recorded), 6x6, 6 colors
"""
Flow Free 6x6 - Normal v8

Layout (x = leer):
    x x x h b x
    x x x x r x
    x r o x o x
    x x x x x x
    x x g x x g
    h x b m x m

Farb-Indizes: 0=h, 1=b, 2=r, 3=o, 4=g, 5=m
"""

WIDTH = 6
HEIGHT = 6
NUM_COLORS = 6

COLOR_NAMES = {
    0: "Cyan",
    1: "Blue",
    2: "Red",
    3: "Orange",
    4: "Green",
    5: "Magenta"
}

COLOR_HEX = {
    0: "#42D7F5",
    1: "#4287F5",
    2: "#F54242",
    3: "#F5A442",
    4: "#42F54E",
    5: "#F542F5"
}

# Endpunkte: color_id -> [(x1,y1), (x2,y2)]
ENDPOINTS = {
    0: [(3, 0), (0, 5)],   # h
    1: [(4, 0), (2, 5)],   # b
    2: [(4, 1), (1, 2)],   # r
    3: [(2, 2), (4, 2)],   # o
    4: [(2, 4), (5, 4)],   # g
    5: [(3, 5), (5, 5)],   # m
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

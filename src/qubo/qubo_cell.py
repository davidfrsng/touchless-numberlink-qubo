"""Cell-Color-Encoding fuer Flow Free (vormals src/sa/qubo.py).

Eine binaere Variable x_{v,c} pro (Zelle, Farbe). Constraints:
  A: H_cover  — jede Zelle genau eine Farbe.
  B: H_deg    — Grad-Constraint (kubisch -> Rosenberg-Quadratisierung).
  M: Rosenberg-Penalty (>=4*B, Summenregel: Aux von bis zu 2 gemeinsamen
     Nachbarn geteilt, je 2B) zur Quadratisierung von H_deg.

Zyklen werden NICHT statisch im QUBO verboten, sondern dynamisch zur
Laufzeit per CEGAR (add_cycle_penalty, gesteuert von qa_solver/run.py):
nach jedem Sample werden gefundene Zyklen als No-Good nachgereicht. So
werden auch groessere Zyklen erfasst, nicht nur 2x2-Bloecke.

build_qubo_cell(inst, A, B, M, allowed=None)   -> (Q, next_aux)
add_cycle_penalty(Q, vars, next_aux, M)         -> in-place No-Good-Penalty
qubo_stats_cell(inst, A, B, M, allowed=None)    -> dict Groessen-/Dichte-Statistik
fix_endpoints_cell(bqm, inst)                   -> Endpunkt-Variablen fixieren
reconstruct_cell(inst, sample)                  -> {(x,y): color}

inst: Instanz-Modul mit WIDTH, HEIGHT, NUM_COLORS, variable_index,
       neighbors, is_endpoint, ENDPOINTS.

allowed: optional Filter-Dict {(x, y): set(allowed_colors)} aus
       src/heuristics/preprocessing.py. (cell, color)-Variablen die
       NICHT in der Menge stehen, werden gar nicht erst erzeugt
       (implizit auf 0 fixiert). Default None = keine Filterung.
"""


def _add(Q, i, j, val):
    if val == 0:
        return
    if i > j:
        i, j = j, i
    Q[(i, j)] = Q.get((i, j), 0.0) + val


def _make_allowed_check(allowed):
    if allowed is None:
        return lambda x, y, c: True
    return lambda x, y, c: c in allowed.get((x, y), ())


def build_qubo_cell(inst, A=50.0, B=20.0, M=300.0, allowed=None):
    """Baut die QUBO-Matrix aus dem Instanz-Modul.
    A: H_cover (jede Zelle genau eine Farbe).
    B: H_deg  (Grad-Constraint).
    M: Rosenberg-Penalty zur Quadratisierung kubischer Terme (>=4·B).
    allowed: optional Filter-Dict (siehe Modul-Docstring).
    Rückgabe: (Q, next_aux) — next_aux ist Liste [k] mit nächster freier
              Aux-ID, für nachträgliche No-Good-Penalties.
    """
    WIDTH = inst.WIDTH
    HEIGHT = inst.HEIGHT
    NUM_COLORS = inst.NUM_COLORS
    variable_index = inst.variable_index
    neighbors = inst.neighbors
    is_endpoint = inst.is_endpoint
    NUM_CELL_VARS = WIDTH * HEIGHT * NUM_COLORS
    is_allowed = _make_allowed_check(allowed)

    Q = {}
    aux_id = {}
    next_aux = [NUM_CELL_VARS]

    def get_aux(a_idx, b_idx, c):
        if a_idx > b_idx:
            a_idx, b_idx = b_idx, a_idx
        key = (a_idx, b_idx, c)
        if key not in aux_id:
            aux_id[key] = next_aux[0]
            next_aux[0] += 1
        return aux_id[key]

    # H_cover = A · (1 − Σc x_{v,c})²
    # Nur ueber erlaubte Farben summieren. Zellen mit leerer Menge
    # werden komplett uebersprungen (Constraint trivial verletzt -
    # das sollte das Preprocessing vorher abfangen).
    for y in range(HEIGHT):
        for x in range(WIDTH):
            vs = [variable_index(x, y, c) for c in range(NUM_COLORS)
                  if is_allowed(x, y, c)]
            if not vs:
                continue
            for v in vs:
                _add(Q, v, v, -A)
            for i in range(len(vs)):
                for j in range(i + 1, len(vs)):
                    _add(Q, vs[i], vs[j], 2 * A)

    # H_deg = B · x_v · (Σu x_u − d)²  (kubisch → Rosenberg)
    # Nur ueber (zelle, farbe)-Paare iterieren die erlaubt sind.
    # Nachbarn ebenfalls auf erlaubte Farbe filtern - ausgefilterte
    # Nachbarn sind implizit 0 und tragen nicht zur Summe bei.
    for c in range(NUM_COLORS):
        for y in range(HEIGHT):
            for x in range(WIDTH):
                if not is_allowed(x, y, c):
                    continue
                v = variable_index(x, y, c)
                d = 1 if is_endpoint(x, y, c) else 2
                nbrs = [(nx, ny) for (nx, ny) in neighbors(x, y)
                        if is_allowed(nx, ny, c)]
                nbr_cell_idx = [ny * WIDTH + nx for (nx, ny) in nbrs]
                nbr_vars = [variable_index(nx, ny, c) for (nx, ny) in nbrs]

                _add(Q, v, v, B * d * d)
                for u in nbr_vars:
                    _add(Q, v, u, B * (1 - 2 * d))
                for i in range(len(nbrs)):
                    for j in range(i + 1, len(nbrs)):
                        y_aux = get_aux(nbr_cell_idx[i], nbr_cell_idx[j], c)
                        _add(Q, v, y_aux, 2 * B)

    # Rosenberg: M · (x_a·x_b − 2·x_a·y − 2·x_b·y + 3·y)
    for (a_idx, b_idx, c), y_aux in aux_id.items():
        a_x, a_y = a_idx % WIDTH, a_idx // WIDTH
        b_x, b_y = b_idx % WIDTH, b_idx // WIDTH
        a_var = variable_index(a_x, a_y, c)
        b_var = variable_index(b_x, b_y, c)
        _add(Q, a_var, b_var, M)
        _add(Q, a_var, y_aux, -2 * M)
        _add(Q, b_var, y_aux, -2 * M)
        _add(Q, y_aux, y_aux, 3 * M)

    # Zyklen werden dynamisch per CEGAR behandelt (add_cycle_penalty zur
    # Laufzeit), nicht statisch hier im QUBO. Siehe qa_solver/run.py.
    return Q, next_aux


def enumerate_cell_aux(inst, allowed=None):
    """Rosenberg-Aux-Zuordnung {(a_idx, b_idx, c): aux_id} der Grad-Quadratisierung.

    Repliziert EXAKT die Aux-Erzeugung aus build_qubo_cell (gleiche Schleifen-
    reihenfolge + get_aux), damit die zurueckgegebenen aux_id mit den Variablen-
    Labels des via build_qubo_cell/build_bqm_fixed gebauten BQM uebereinstimmen.
    a_idx<b_idx sind Zellindizes (y*WIDTH+x); die Aux-Variable kodiert das Produkt
    x_{a,c}*x_{b,c} (zwei Nachbarn von v im kubischen Grad-Term). Nur fuer das
    Cell-Encoding; das Edge-Encoding hat keine Aux.
    """
    WIDTH = inst.WIDTH
    HEIGHT = inst.HEIGHT
    NUM_COLORS = inst.NUM_COLORS
    neighbors = inst.neighbors
    is_allowed = _make_allowed_check(allowed)
    NUM_CELL_VARS = WIDTH * HEIGHT * NUM_COLORS

    aux_id = {}
    next_aux = [NUM_CELL_VARS]

    def get_aux(a_idx, b_idx, c):
        if a_idx > b_idx:
            a_idx, b_idx = b_idx, a_idx
        key = (a_idx, b_idx, c)
        if key not in aux_id:
            aux_id[key] = next_aux[0]
            next_aux[0] += 1
        return aux_id[key]

    for c in range(NUM_COLORS):
        for y in range(HEIGHT):
            for x in range(WIDTH):
                if not is_allowed(x, y, c):
                    continue
                nbrs = [(nx, ny) for (nx, ny) in neighbors(x, y)
                        if is_allowed(nx, ny, c)]
                nbr_cell_idx = [ny * WIDTH + nx for (nx, ny) in nbrs]
                for i in range(len(nbrs)):
                    for j in range(i + 1, len(nbrs)):
                        get_aux(nbr_cell_idx[i], nbr_cell_idx[j], c)
    return aux_id


def add_cycle_penalty(Q, cell_vars, next_aux, M):
    """Verbiete: alle cell_vars gleichzeitig 1 (= entdeckter Zyklus
    oder Disconnect).
    - 1 Zelle: lineare Penalty M·x_v (Disconnect: Zelle muss = 0).
    - k≥2 Zellen: M · ∏ cell_vars via kaskadierter Rosenberg-Reduktion
      (k−1 neue Aux-Vars). M_ros=2M, damit Kaskaden-Bruch nie lohnt.
    """
    if len(cell_vars) == 0:
        return
    if len(cell_vars) == 1:
        _add(Q, cell_vars[0], cell_vars[0], M)
        return
    M_ros = 2 * M
    prev = cell_vars[0]
    for k in range(1, len(cell_vars)):
        x = cell_vars[k]
        y = next_aux[0]
        next_aux[0] += 1
        _add(Q, prev, x, M_ros)
        _add(Q, prev, y, -2 * M_ros)
        _add(Q, x, y, -2 * M_ros)
        _add(Q, y, y, 3 * M_ros)
        prev = y
    _add(Q, prev, prev, M)


def qubo_stats_cell(inst, A=50.0, B=20.0, M=300.0, allowed=None):
    """Baut das QUBO einmal und liefert Größen-/Dichte-Statistik
    für Experiment-Logs. Returns dict mit n_logical, n_aux, n_total,
    n_quadratic, n_linear, density, n_endpoints, n_free_cells,
    n_logical_used (Anzahl tatsaechlich benutzter logischer Variablen
    nach Anwendung von allowed)."""
    Q, next_aux = build_qubo_cell(inst, A=A, B=B, M=M, allowed=allowed)
    n_logical = inst.WIDTH * inst.HEIGHT * inst.NUM_COLORS
    n_total = next_aux[0]
    n_aux = n_total - n_logical
    n_quad = sum(1 for (i, j) in Q if i != j)
    n_lin = sum(1 for (i, j) in Q if i == j)
    density = (len(Q) / (n_total * (n_total + 1) / 2)
               if n_total else 0.0)
    n_endpoints = sum(len(pts) for pts in inst.ENDPOINTS.values())
    n_free = inst.WIDTH * inst.HEIGHT - n_endpoints

    if allowed is None:
        n_logical_used = n_logical
    else:
        n_logical_used = sum(len(allowed.get((x, y), ()))
                             for y in range(inst.HEIGHT)
                             for x in range(inst.WIDTH))
    return {
        "encoding": "cell",
        "num_logical_variables": n_logical,
        "num_logical_variables_used": n_logical_used,
        "num_aux_variables": n_aux,
        "num_total_variables": n_total,
        "num_quadratic_terms": n_quad,
        "num_linear_terms": n_lin,
        "qubo_density": density,
        "num_endpoints": n_endpoints,
        "num_free_cells": n_free,
    }


def fix_endpoints_cell(bqm, inst):
    """Fixiert Endpunkt-Variablen: eigene Farbe = 1, andere Farben = 0."""
    for c, pts in inst.ENDPOINTS.items():
        for (x, y) in pts:
            v = inst.variable_index(x, y, c)
            if v in bqm.variables:
                bqm.fix_variable(v, 1)
            for c2 in range(inst.NUM_COLORS):
                if c2 != c:
                    v2 = inst.variable_index(x, y, c2)
                    if v2 in bqm.variables:
                        bqm.fix_variable(v2, 0)


def reconstruct_cell(inst, sample):
    """Rekonstruiert {(x,y): color} aus einem Cell-Color-Sample.
    Mehrfarbige Zellen -> -1. Endpunkte werden auf ihre Farbe gesetzt."""
    solution = {}
    for y in range(inst.HEIGHT):
        for x in range(inst.WIDTH):
            for c in range(inst.NUM_COLORS):
                v = inst.variable_index(x, y, c)
                if sample.get(v, 0) == 1:
                    if (x, y) in solution:
                        solution[(x, y)] = -1
                    else:
                        solution[(x, y)] = c
    for c, pts in inst.ENDPOINTS.items():
        for (x, y) in pts:
            solution[(x, y)] = c
    return solution

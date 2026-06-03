"""Heuristisches Preprocessing fuer Flow-Free QUBOs.

Reduziert pro Zelle die Menge der moeglichen Farben BEVOR der QUBO
gebaut wird. Output aller Funktionen ist immer ein Dictionary
   {(x, y): set(erlaubte_farben)}

Der QUBO-Builder kann damit fuer (zelle, farbe)-Kombinationen, die nicht
in der Menge stehen, die Variable x_{cell, color} weglassen
(implizit fixiert auf 0). Spart Variablen, quadratische Terme und
Embedding-Qubits.

Drei Filter-Passes (additiv kombinierbar, vom billigsten zum staerksten):
  endpoint_color_filter(inst)
    Trivialer Filter: Endpunkt-Zellen bekommen Singleton {c} ihrer
    Farbe, alle uebrigen Zellen die volle Farbmenge {0..k-1}.
    Beschreibt den Suchraum k^(n*n - 2k).

  manhattan_distance_filter(inst, allowed=None)
    Geometrischer Filter: entfernt Farbe c aus einer freien Zelle,
    wenn der kuerzeste Pfad A -> (x,y) -> B nicht in das verfuegbare
    Zellen-Budget fuer Farbe c passt.
    Notwendige aber nicht hinreichende Bedingung -> nur garantiert
    unmoegliche (zelle, farbe)-Paare werden eliminiert.

  degree_consistency_filter(inst, allowed=None, max_iter=20)
    Topologischer Filter: iterative Arc-Konsistenz auf der Degree-
    Constraint. Subsumiert Dead-End-Ecken (eine Eckzelle braucht
    Farben, die beide ihrer 2 Nachbarn erlauben) und umzingelte
    Zellen (eine freie Zelle kann nur Farben annehmen, fuer die
    mindestens 2 Nachbarn die Farbe noch zulassen).

Empfohlene Pipeline:
   allowed = endpoint_color_filter(inst)
   allowed = manhattan_distance_filter(inst, allowed)
   allowed = degree_consistency_filter(inst, allowed)
"""


def _manhattan(a, b):
    return abs(a[0] - b[0]) + abs(a[1] - b[1])


def _endpoint_lookup(inst):
    """{(x, y): color} fuer alle Endpunkt-Zellen."""
    ep = {}
    for c, pts in inst.ENDPOINTS.items():
        for p in pts:
            ep[tuple(p)] = c
    return ep


def endpoint_color_filter(inst):
    """Pass 1 - nur Endpunkte fixieren.

    Returns:
        {(x, y): set(allowed_colors)}
        Endpunkt-Zelle (x,y) der Farbe c -> {c}.
        Freie Zelle                       -> {0, 1, ..., k-1}.
    """
    all_colors = set(range(inst.NUM_COLORS))
    endpoint_of = _endpoint_lookup(inst)

    allowed = {}
    for y in range(inst.HEIGHT):
        for x in range(inst.WIDTH):
            if (x, y) in endpoint_of:
                allowed[(x, y)] = {endpoint_of[(x, y)]}
            else:
                allowed[(x, y)] = set(all_colors)
    return allowed


def manhattan_distance_filter(inst, allowed=None):
    """Pass 2 - geometrische Erreichbarkeit via Manhattan-Distanz.

    Args:
        inst:    Flow-Free-Instanz.
        allowed: Optional Output von endpoint_color_filter (oder ein
                 anderer Vorfilter). Default: frischer endpoint-Filter.

    Returns:
        {(x, y): set(allowed_colors)} - kann fuer freie Zellen kleinere
        Farb-Mengen enthalten als die Eingabe.

    Raises:
        ValueError: wenn die Summe der minimalen Pfad-Zellen das
            Gesamt-Zellen-Budget uebersteigt (Instanz infeasible).
    """
    if allowed is None:
        allowed = endpoint_color_filter(inst)

    n_cells = inst.WIDTH * inst.HEIGHT

    # Minimale Zellen pro Farbe = Manhattan(ep1, ep2) + 1
    min_cells = {}
    for c, pts in inst.ENDPOINTS.items():
        ep1, ep2 = tuple(pts[0]), tuple(pts[1])
        min_cells[c] = _manhattan(ep1, ep2) + 1

    total_min = sum(min_cells.values())
    if total_min > n_cells:
        raise ValueError(
            f"Instanz infeasible: Summe der minimalen Pfad-Zellen "
            f"({total_min}) > Gesamt-Zellen ({n_cells}).")

    # Max-Zellen-Budget pro Farbe = n*n - Summe der Minima der anderen
    max_cells = {c: n_cells - (total_min - min_cells[c])
                 for c in min_cells}

    endpoint_of = _endpoint_lookup(inst)
    pruned = {}
    for (x, y), colors in allowed.items():
        if (x, y) in endpoint_of:
            pruned[(x, y)] = set(colors)
            continue
        new_colors = set()
        for c in colors:
            ep1, ep2 = inst.ENDPOINTS[c]
            ep1, ep2 = tuple(ep1), tuple(ep2)
            detour_cells = (_manhattan(ep1, (x, y))
                            + _manhattan((x, y), ep2) + 1)
            if detour_cells <= max_cells[c]:
                new_colors.add(c)
        pruned[(x, y)] = new_colors
    return pruned


def degree_consistency_filter(inst, allowed=None, max_iter=20):
    """Pass 3 - Arc-Konsistenz auf der Degree-Constraint.

    Fuer jede (Zelle, Farbe c) wird geprueft, ob genug Nachbarn die
    Farbe c noch erlauben um die Degree-Bedingung erfuellen zu koennen:
        required = 1 falls Zelle Endpunkt der Farbe c
                   2 sonst (Pfad-Zelle braucht 2 gleichfarbige Nachbarn)
        possible = #Nachbarn (nx, ny) mit c in allowed[(nx, ny)]
    Wenn possible < required, ist c an dieser Zelle unmoeglich und
    wird aus allowed[(x, y)] entfernt.

    Wird bis zum Fixpunkt iteriert (eine Eliminierung kann an Nachbarn
    weitere Eliminierungen triggern). max_iter ist eine Sicherheits-
    grenze - sollte fast nie erreicht werden.

    Args:
        inst:     Flow-Free-Instanz.
        allowed:  Optional Vorfilter-Output. Default: frischer
                  endpoint_color_filter.
        max_iter: Sicherheitsgrenze fuer die Fixpunkt-Iteration.

    Returns:
        {(x, y): set(allowed_colors)}, in der Regel kleiner als input.
    """
    if allowed is None:
        allowed = endpoint_color_filter(inst)

    pruned = {k: set(v) for k, v in allowed.items()}
    endpoint_of = _endpoint_lookup(inst)

    for _ in range(max_iter):
        changed = False
        for (x, y), colors in list(pruned.items()):
            nbrs = inst.neighbors(x, y)
            new_colors = set()
            for c in colors:
                if (x, y) in endpoint_of:
                    required = 1 if endpoint_of[(x, y)] == c else 0
                else:
                    required = 2
                if required == 0:
                    # Endpunkt-Zelle, c ist nicht ihre Farbe -
                    # sollte ohnehin nicht in allowed sein, aber safety.
                    continue
                possible = sum(1 for (nx, ny) in nbrs
                               if c in pruned.get((nx, ny), ()))
                if possible >= required:
                    new_colors.add(c)
            if new_colors != colors:
                pruned[(x, y)] = new_colors
                changed = True
        if not changed:
            break
    return pruned


def filter_stats(inst, allowed):
    """Diagnose-Helper: wie stark hat der Filter geschrumpft?

    Returns dict mit:
        n_cells                  - Gesamt-Zellen n*n
        n_endpoints              - Anzahl Endpunkt-Zellen
        n_free                   - Anzahl freie Zellen
        n_variables_before       - k * n_free (ohne Filter)
        n_variables_after        - Summe |allowed[(x,y)]| ueber freie Zellen
        reduction_factor         - n_variables_after / n_variables_before
        search_space_before      - k ** n_free
        search_space_after       - Produkt von |allowed[(x,y)]| ueber freie Zellen
        cells_fully_eliminated   - Liste (x,y) mit allowed = {} (Instanz infeasible!)
    """
    k = inst.NUM_COLORS
    endpoint_of = _endpoint_lookup(inst)
    free_cells = [(x, y) for y in range(inst.HEIGHT)
                  for x in range(inst.WIDTH)
                  if (x, y) not in endpoint_of]

    n_free = len(free_cells)
    n_vars_before = k * n_free
    n_vars_after = sum(len(allowed[cell]) for cell in free_cells)

    search_before = k ** n_free if n_free > 0 else 1
    search_after = 1
    for cell in free_cells:
        size = len(allowed[cell])
        if size == 0:
            search_after = 0
            break
        search_after *= size

    empty = [cell for cell in free_cells if not allowed[cell]]
    return {
        "n_cells": inst.WIDTH * inst.HEIGHT,
        "n_endpoints": len(endpoint_of),
        "n_free": n_free,
        "n_variables_before": n_vars_before,
        "n_variables_after": n_vars_after,
        "reduction_factor": (n_vars_after / n_vars_before
                             if n_vars_before else 1.0),
        "search_space_before": search_before,
        "search_space_after": search_after,
        "cells_fully_eliminated": empty,
    }

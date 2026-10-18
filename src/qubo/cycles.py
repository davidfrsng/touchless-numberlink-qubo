"""Echte Zyklen (genuine cycles) fuer die korrigierte CEGAR-Schleife.

Ersetzt fuer neue Experimente (final_experiment, cycle_PoC) die Kombination
sa_solver.find_cycles + cegar.cycle_components. Diese meldet JEDE vom ersten
Terminal unerreichbare Zelle, also auch Fragmente. Die alte Version bleibt fuer
die Reproduzierbarkeit der Thesis unveraendert.

Gemeldet wird nur eine geschlossene Schleife einer Farbe c:
  cell: Zusammenhangskomponente K von Zellen der Farbe c (Gitter-Nachbarschaft)
        ohne Terminal, in der jede Zelle genau 2 Nachbarn der Farbe c hat.
  edge: Zusammenhangskomponente aktiver Kanten der Farbe c ohne Terminal, in
        der jeder Knoten genau 2 aktive Kanten der Farbe c hat.
Nie gemeldet: Pfade, Fragmente, Komponenten mit Terminal, Einzelzellen.

find_genuine_cycles(inst, encoding, board=None, sample=None, var_of=None)
    -> [{"color", "r", "cells", "edges", "var_ids"}, ...]
       cells:   geordnete Zellfolge entlang der Schleife [(x, y), ...]
       edges:   geordnete Kantenfolge [((x1, y1), (x2, y2)), ...] (nur edge)
       var_ids: No-Good-Variablen fuer add_cycle_penalty
                (cell: x_{v,c} der r Zyklus-Zellen, edge: die r aktiven Kanten)
"""


def _terminal_cells(inst):
    return {tuple(p) for pts in inst.ENDPOINTS.values() for p in pts}


def _components(nodes, adj):
    seen, comps = set(), []
    for s in sorted(nodes):
        if s in seen:
            continue
        comp, stack = [s], [s]
        seen.add(s)
        while stack:
            u = stack.pop()
            for v in adj[u]:
                if v not in seen:
                    seen.add(v)
                    comp.append(v)
                    stack.append(v)
        comps.append(comp)
    return comps


def _walk(comp, adj):
    """Ordnet eine 2-regulaere Komponente als geschlossene Knotenfolge."""
    start = min(comp)
    order, prev, cur = [start], None, start
    while True:
        nxt = next(v for v in sorted(adj[cur]) if v != prev)
        if nxt == start:
            return order
        order.append(nxt)
        prev, cur = cur, nxt


def _cell_cycles(inst, board):
    terminals = _terminal_cells(inst)
    out = []
    for c in range(inst.NUM_COLORS):
        cells = {p for p, col in board.items() if col == c}
        adj = {p: [q for q in inst.neighbors(*p) if q in cells] for p in cells}
        for comp in _components(cells, adj):
            if any(p in terminals for p in comp):
                continue
            if len(comp) < 4 or any(len(adj[p]) != 2 for p in comp):
                continue
            order = _walk(comp, adj)
            out.append({"color": c, "r": len(order), "cells": order,
                        "edges": None,
                        "var_ids": [inst.variable_index(x, y, c)
                                    for (x, y) in order]})
    return out


def _edge_cycles(inst, sample, var_of):
    W = inst.WIDTH
    terminals = {y * W + x for (x, y) in _terminal_cells(inst)}
    out = []
    for c in range(inst.NUM_COLORS):
        adj, vid_of = {}, {}
        for (a, b, col), vid in var_of.items():
            if col != c or sample.get(vid, 0) != 1:
                continue
            adj.setdefault(a, []).append(b)
            adj.setdefault(b, []).append(a)
            vid_of[frozenset((a, b))] = vid
        for comp in _components(set(adj), adj):
            if any(v in terminals for v in comp):
                continue
            if any(len(adj[v]) != 2 for v in comp):
                continue
            order = _walk(comp, adj)
            ring = list(zip(order, order[1:] + order[:1]))
            out.append({"color": c, "r": len(ring),
                        "cells": [(v % W, v // W) for v in order],
                        "edges": [((a % W, a // W), (b % W, b // W))
                                  for a, b in ring],
                        "var_ids": [vid_of[frozenset(e)] for e in ring]})
    return out


def find_genuine_cycles(inst, encoding, board=None, sample=None, var_of=None):
    """Alle echten Zyklen eines Reads.
    cell: braucht board {(x,y): farbe} (z.B. aus reconstruct).
    edge: braucht sample {var_id: 0/1} und var_of aus enumerate_edge_vars,
          weil die Zyklen auf den aktiven KANTEN gesucht werden (das
          dekodierte Board verliert die Kanteninformation)."""
    if encoding == "cell":
        return _cell_cycles(inst, board)
    if encoding == "edge":
        return _edge_cycles(inst, sample, var_of)
    raise ValueError(f"Unbekanntes Encoding {encoding!r}")

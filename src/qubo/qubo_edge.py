"""Edge-Color-Encoding fuer Flow Free.

Eine binaere Variable e_{{u,v},c} pro (Kante, Farbe):
    e_{{u,v},c} = 1  <=>  der Pfad der Farbe c benutzt Kante {u,v}.

Nativ quadratisch, KEINE Aux-Variablen (kein Rosenberg). Das Hamiltonian
besteht aus zwei nicht-negativen, rein quadratischen Penalty-Termen pro
Knoten v (mit s_{v,c} = Summe der an v anliegenden aktiven Kanten der
Farbe c und S_v = Σ_c s_{v,c}):

  H_deg = A · Σ_v (S_v − d_v)²
      Gesamtgrad: S_v muss d_v sein (d_v=1 fuer Terminals, sonst 2).
      =0 nur bei S_v=d_v, >0 sonst. Verbietet das "Matching"-Artefakt
      (S_v=1), das die naive Per-Farb-Formel s(s−d) belohnen wuerde.

  H_col = B · Σ_v Σ_{c<c'} s_{v,c} · s_{v,c'}
      Farb-Disjunktheit: an einem Knoten darf hoechstens eine Farbe
      aktiv sein. =0 nur wenn nicht zwei verschiedene Farben anliegen.

Zusammen erzwingen sie exakt: genau d_v aktive Kanten EINER Farbe pro
Knoten — die Flow-Free-Grad-Bedingung. Gueltige Loesungen haben Energie
0 und sind Grundzustand (Konnektivitaet/Zyklen werden wie beim
Cell-Encoding post-hoc per verify geprueft, nicht im QUBO).

Endpunkte: an einem Terminal der Farbe c_T existieren nur Kanten der
Farbe c_T (alle Fremdfarb-Kanten werden gar nicht erst erzeugt), und
d_T=1 erzwingt genau eine aktive davon.

build_qubo_edge(inst, A, B, M=None, allowed=None)  -> (Q, next_aux)
qubo_stats_edge(inst, A, B, M, allowed=None)        -> dict
reconstruct_edge(inst, sample, allowed=None)        -> {(x,y): color}
fix_endpoints_edge(bqm, inst)                       -> no-op (Constraints
                                                       erledigen das)

Der Parameter M wird nur fuer eine einheitliche Aufrufsignatur mit dem
Cell-Encoding akzeptiert und ignoriert.
"""


def _add(Q, i, j, val):
    if val == 0:
        return
    if i > j:
        i, j = j, i
    Q[(i, j)] = Q.get((i, j), 0.0) + val


def _endpoint_colors(inst):
    """{(x,y): color} fuer alle Terminal-Zellen."""
    ep = {}
    for c, pts in inst.ENDPOINTS.items():
        for (x, y) in pts:
            ep[(x, y)] = c
    return ep


def _make_cell_allows(inst, ep_colors, allowed):
    """cell_allows(x,y,c): darf Zelle (x,y) Farbe c tragen?
    Terminals nur ihre eigene Farbe; sonst optionaler allowed-Filter."""
    def cell_allows(x, y, c):
        if (x, y) in ep_colors:
            return c == ep_colors[(x, y)]
        if allowed is None:
            return True
        return c in allowed.get((x, y), ())
    return cell_allows


def enumerate_edge_vars(inst, allowed=None):
    """Deterministische Zuordnung (a_idx, b_idx, c) -> var_id mit
    a_idx < b_idx (Zellindizes y*WIDTH+x). Eine (Kante, Farbe)-Variable
    existiert nur, wenn BEIDE Endzellen die Farbe c tragen duerfen.
    Rueckgabe: dict {(a_idx, b_idx, c): var_id}."""
    WIDTH = inst.WIDTH
    HEIGHT = inst.HEIGHT
    NUM_COLORS = inst.NUM_COLORS
    ep_colors = _endpoint_colors(inst)
    cell_allows = _make_cell_allows(inst, ep_colors, allowed)

    var_of = {}
    next_id = 0
    for y in range(HEIGHT):
        for x in range(WIDTH):
            a_idx = y * WIDTH + x
            for (nx, ny) in inst.neighbors(x, y):
                b_idx = ny * WIDTH + nx
                if b_idx <= a_idx:
                    continue  # jede Kante nur einmal (a_idx < b_idx)
                for c in range(NUM_COLORS):
                    if cell_allows(x, y, c) and cell_allows(nx, ny, c):
                        var_of[(a_idx, b_idx, c)] = next_id
                        next_id += 1
    return var_of


def _incident_by_cell(inst, var_of):
    """{cell_idx: [(var_id, color), ...]} — anliegende Kanten-Variablen."""
    incident = {}
    for (a_idx, b_idx, c), vid in var_of.items():
        incident.setdefault(a_idx, []).append((vid, c))
        incident.setdefault(b_idx, []).append((vid, c))
    return incident


def build_qubo_edge(inst, A=6.0, B=6.0, M=None, allowed=None):
    """Baut die Edge-Color-QUBO.
    A: Gewicht H_deg (Gesamtgrad-Constraint).
    B: Gewicht H_col (Farb-Disjunktheit).
    M: ignoriert (nur Signatur-Kompatibilitaet zum Cell-Encoding).
    Rueckgabe: (Q, next_aux) mit next_aux=[Anzahl Variablen] (keine Aux).
    """
    WIDTH = inst.WIDTH
    ep_colors = _endpoint_colors(inst)
    var_of = enumerate_edge_vars(inst, allowed)
    incident = _incident_by_cell(inst, var_of)

    Q = {}
    for cell_idx, lst in incident.items():
        x, y = cell_idx % WIDTH, cell_idx // WIDTH
        d = 1 if (x, y) in ep_colors else 2
        # H_deg, linear: (1 - 2d) je anliegender Variable (e^2 -> e und -2d e)
        for (vid, _c) in lst:
            _add(Q, vid, vid, A * (1 - 2 * d))
        # H_deg quadratisch: 2A je Paar; H_col: +B fuer Farb-Kreuzpaare
        n = len(lst)
        for i in range(n):
            vi, ci = lst[i]
            for j in range(i + 1, n):
                vj, cj = lst[j]
                coeff = 2 * A
                if ci != cj:
                    coeff += B
                _add(Q, vi, vj, coeff)

    return Q, [len(var_of)]


def num_grid_edges(inst):
    """|E| = (W-1)*H + W*(H-1) fuer ein Gittergraph."""
    W, H = inst.WIDTH, inst.HEIGHT
    return (W - 1) * H + W * (H - 1)


def qubo_stats_edge(inst, A=6.0, B=6.0, M=None, allowed=None):
    """Groessen-/Dichte-Statistik analog qubo_cell.qubo_stats_cell.
    num_logical_variables = |E|·k (vor Filter), num_aux_variables = 0."""
    var_of = enumerate_edge_vars(inst, allowed)
    Q, _ = build_qubo_edge(inst, A=A, B=B, allowed=allowed)
    n_edges = num_grid_edges(inst)
    n_logical = n_edges * inst.NUM_COLORS
    n_used = len(var_of)
    n_total = n_used
    n_quad = sum(1 for (i, j) in Q if i != j)
    n_lin = sum(1 for (i, j) in Q if i == j)
    density = (len(Q) / (n_total * (n_total + 1) / 2)
               if n_total else 0.0)
    n_endpoints = sum(len(pts) for pts in inst.ENDPOINTS.values())
    n_free = inst.WIDTH * inst.HEIGHT - n_endpoints
    return {
        "encoding": "edge",
        "num_logical_variables": n_logical,
        "num_logical_variables_used": n_used,
        "num_aux_variables": 0,
        "num_total_variables": n_total,
        "num_quadratic_terms": n_quad,
        "num_linear_terms": n_lin,
        "qubo_density": density,
        "num_endpoints": n_endpoints,
        "num_free_cells": n_free,
    }


def fix_endpoints_edge(bqm, inst):
    """Kein Variablen-Fixing noetig: Fremdfarb-Kanten an Terminals werden
    gar nicht erzeugt, und d_T=1 erzwingt genau eine aktive Eigenfarb-Kante.
    Funktion existiert nur fuer API-Symmetrie zum Cell-Encoding."""
    return


def reconstruct_edge(inst, sample, allowed=None):
    """Rekonstruiert {(x,y): color} aus einem Edge-Color-Sample.
    Zellfarbe = Farbe, deren anliegende Kanten aktiv sind. Liegen Kanten
    mehrerer Farben an -> -1. Zellen ohne aktive Kante fehlen (unbedeckt).
    Endpunkte werden auf ihre Farbe gesetzt."""
    WIDTH = inst.WIDTH
    var_of = enumerate_edge_vars(inst, allowed)
    cell_colors = {}
    for (a_idx, b_idx, c), vid in var_of.items():
        if sample.get(vid, 0) == 1:
            for cell_idx in (a_idx, b_idx):
                xy = (cell_idx % WIDTH, cell_idx // WIDTH)
                cell_colors.setdefault(xy, set()).add(c)

    solution = {}
    for xy, colors in cell_colors.items():
        solution[xy] = next(iter(colors)) if len(colors) == 1 else -1

    for c, pts in inst.ENDPOINTS.items():
        for (x, y) in pts:
            solution[(x, y)] = c
    return solution


def active_edges_for_plot(inst, sample, allowed=None):
    """Aktive Kanten eines Edge-Samples als [(x1, y1, x2, y2, color), ...] fuer
    die Visualisierung (visualize.draw_instance(edges=...)). Zeigt die ECHTE
    Struktur: nur tatsaechlich aktive Kanten werden verbunden, gleichfarbige
    Nachbarzellen ohne aktive Kante bleiben getrennt. Gibt [] bei None-Sample."""
    if sample is None:
        return []
    WIDTH = inst.WIDTH
    var_of = enumerate_edge_vars(inst, allowed)
    edges = []
    for (a_idx, b_idx, c), vid in var_of.items():
        if sample.get(vid, 0) == 1:
            edges.append((a_idx % WIDTH, a_idx // WIDTH,
                          b_idx % WIDTH, b_idx // WIDTH, c))
    return edges

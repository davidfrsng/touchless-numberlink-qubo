"""Exakte Aufzaehlung aller QUBO-Grundzustaende per SAT (Grundzustands-Census).

Grundzustand = Belegung, bei der alle Penalty-Terme 0 sind (Energie E_min):
  cell: jede Zelle genau eine (erlaubte) Farbe; jede Zelle der Farbe c hat
        genau d gleichfarbige Nachbarn (d=1 Terminal, sonst 2).
        Konnektivitaet wird NICHT gefordert -> Zyklen bleiben moeglich.
  edge: jeder Knoten hat genau d aktive Kanten, alle von EINER Farbe.
Beides eingeschraenkt auf das `allowed` des Preprocessings (= was gesampelt wird).

Jeder Grundzustand wird eingeordnet:
  valid   - der Verifier meldet nichts
  cyclic  - enthaelt mindestens einen echten Zyklus (find_genuine_cycles)
  relaxed - nur edge: azyklisch, aber Pfad beruehrt sich selbst (Grad-Verletzung)
  other   - alles andere (darf nicht vorkommen -> Formulierungsfehler)

enumerate_ground_states(inst, encoding, allowed, cap) -> dict
"""
import contextlib
import io
from itertools import combinations

from pysat.card import CardEnc, EncType
from pysat.formula import IDPool
from pysat.solvers import Glucose3

from qubo.cycles import find_genuine_cycles
from qubo.qubo_edge import enumerate_edge_vars, reconstruct_edge
from benchmark_stats import categorize_violations
from solution_verifier import verify


def _verify(inst, board):
    with contextlib.redirect_stdout(io.StringIO()):
        return verify(inst, board)


def _classify(inst, encoding, board, sample, var_of):
    viol = _verify(inst, board)
    if not viol:
        return "valid", [], categorize_violations(viol)
    cats = categorize_violations(viol)
    cycles = find_genuine_cycles(inst, encoding, board=board, sample=sample,
                                 var_of=var_of)
    if cycles:
        return "cyclic", cycles, cats
    if encoding == "edge" and cats["degree"] and not (
            cats["coverage"] or cats["endpoint"] or cats["other"]):
        return "relaxed", [], cats
    return "other", [], cats


def _cell_solver(inst, allowed):
    W, H, K = inst.WIDTH, inst.HEIGHT, inst.NUM_COLORS
    pool = IDPool()

    def X(x, y, c):
        return pool.id(("x", x, y, c))

    s = Glucose3()
    for y in range(H):
        for x in range(W):
            cols = [c for c in range(K) if c in allowed[(x, y)]]
            s.add_clause([X(x, y, c) for c in cols])
            for c1, c2 in combinations(cols, 2):
                s.add_clause([-X(x, y, c1), -X(x, y, c2)])
            for c in set(range(K)) - set(cols):
                s.add_clause([-X(x, y, c)])
    for c in range(K):
        for y in range(H):
            for x in range(W):
                if c not in allowed[(x, y)]:
                    continue
                d = 1 if inst.is_endpoint(x, y, c) else 2
                nb = [X(nx, ny, c) for nx, ny in inst.neighbors(x, y)]
                enc = CardEnc.equals(lits=nb, bound=d, vpool=pool,
                                     encoding=EncType.seqcounter)
                for cl in enc.clauses:
                    s.add_clause([-X(x, y, c)] + cl)
    keys = [(x, y, c) for y in range(H) for x in range(W) for c in range(K)]
    return s, {k: X(*k) for k in keys}


def _edge_solver(inst, allowed, var_of):
    W = inst.WIDTH
    terminals = {y * W + x for pts in inst.ENDPOINTS.values() for (x, y) in pts}
    incident = {}
    for (a, b, c), vid in var_of.items():
        incident.setdefault(a, []).append((vid + 1, c))
        incident.setdefault(b, []).append((vid + 1, c))
    pool = IDPool(start_from=len(var_of) + 1)
    s = Glucose3()
    for cell in range(W * inst.HEIGHT):
        lst = incident.get(cell, [])
        d = 1 if cell in terminals else 2
        if len(lst) < d:
            s.add_clause([1])
            s.add_clause([-1])          # unerfuellbar
            continue
        for cl in CardEnc.equals(lits=[v for v, _ in lst], bound=d, vpool=pool,
                                 encoding=EncType.seqcounter).clauses:
            s.add_clause(cl)
        for (v1, c1), (v2, c2) in combinations(lst, 2):
            if c1 != c2:
                s.add_clause([-v1, -v2])
    return s


def enumerate_ground_states(inst, encoding, allowed, cap=1000):
    """Zaehlt und klassifiziert alle Grundzustaende (hoechstens `cap`).
    Rueckgabe: {"counts": {valid, cyclic, relaxed, other}, "cap_hit": bool,
                "states": [{"class", "board", "sample" (nur edge), "cycles",
                            "violation_categories"}, ...]}"""
    counts = {"valid": 0, "cyclic": 0, "relaxed": 0, "other": 0}
    states = []
    cap_hit = False
    if encoding == "cell":
        s, X = _cell_solver(inst, allowed)
        while s.solve():
            model = {l for l in s.get_model() if l > 0}
            board = {(x, y): c for (x, y, c), v in X.items() if v in model}
            cls, cycles, cats = _classify(inst, "cell", board, None, None)
            counts[cls] += 1
            states.append({"class": cls, "board": board, "sample": None,
                           "cycles": cycles, "violation_categories": cats})
            s.add_clause([-v for v in X.values() if v in model])
            if len(states) >= cap:
                cap_hit = True
                break
    else:
        var_of = enumerate_edge_vars(inst, allowed)
        s = _edge_solver(inst, allowed, var_of)
        lits = [vid + 1 for vid in var_of.values()]
        while s.solve():
            model = {l for l in s.get_model() if l > 0}
            sample = {vid: int(vid + 1 in model) for vid in var_of.values()}
            board = reconstruct_edge(inst, sample, allowed=allowed)
            cls, cycles, cats = _classify(inst, "edge", board, sample, var_of)
            counts[cls] += 1
            states.append({"class": cls, "board": board, "sample": sample,
                           "cycles": cycles, "violation_categories": cats})
            s.add_clause([-l for l in lits if l in model])
            if len(states) >= cap:
                cap_hit = True
                break
    s.delete()
    return {"counts": counts, "cap_hit": cap_hit, "states": states}

"""Instanz laden, Preprocessing und QUBO-Modell - gemeinsam fuer alle Phasen.

Alle Phasen bauen das QUBO ueber genau diese Funktionen. Damit sind
`allowed`-Menge, QUBO und BQM pro (Instanz, Encoding) identisch (Abschnitt 5.2).
Der Hash des BQM (bqm_sha256) wird im Preflight gespeichert und vor jedem
Sampling geprueft.
"""
import contextlib
import importlib.util
import io
import time
from pathlib import Path

import dimod

from qubo import build_qubo, qubo_cell, qubo_edge, theoretical_min_energy
from preprocessing import (endpoint_color_filter, manhattan_distance_filter,
                           degree_consistency_filter)
from sat_solver import solve_sat

from .config import PARAMS, ROOT
from .io import sha256_text, dumps


def instance_id(rel):
    """data/6x6/normal/v3.py -> 6x6_normal_v3"""
    parts = Path(rel).with_suffix("").parts
    return "_".join(parts[1:])


def load_instance(rel):
    path = ROOT / rel
    spec = importlib.util.spec_from_file_location(f"inst_{instance_id(rel)}", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def solve_sat_quiet(inst, allowed=None):
    """solve_sat ohne Konsolenausgabe. -> (loesung|None, wall_s, iter, stats)"""
    with contextlib.redirect_stdout(io.StringIO()):
        return solve_sat(inst, allowed=allowed, return_stats=True)


def _count(allowed):
    return sum(len(s) for s in allowed.values())


def preprocess(inst):
    """Die drei Thesis-Filter bis zum Fixpunkt (Abschnitt 5.1).
    -> (allowed, stats, stages) mit stages = Zwischenstand nach jedem Filter
       (fuer den Soundness-Check, der den schuldigen Filter benennt)."""
    t0 = time.perf_counter()
    a1 = endpoint_color_filter(inst)
    t1 = time.perf_counter()
    a2 = manhattan_distance_filter(inst, {k: set(v) for k, v in a1.items()})
    t2 = time.perf_counter()
    a3 = degree_consistency_filter(inst, {k: set(v) for k, v in a2.items()})
    t3 = time.perf_counter()
    full = inst.WIDTH * inst.HEIGHT * inst.NUM_COLORS
    stats = {
        "pairs_full": full,
        "pairs_after_endpoint": _count(a1),
        "pairs_after_manhattan": _count(a2),
        "pairs_after_degree": _count(a3),
        "time_endpoint_s": t1 - t0,
        "time_manhattan_s": t2 - t1,
        "time_degree_s": t3 - t2,
        "time_total_s": t3 - t0,
        "reduction_pct": 100.0 * (1 - _count(a3) / _count(a1)) if _count(a1) else 0.0,
    }
    stages = {"endpoint": a1, "manhattan": a2, "degree": a3}
    return a3, stats, stages


def to_bqm(Q, inst, encoding):
    """QUBO-Dict -> BQM; im Cell-Encoding werden die Terminals fixiert."""
    bqm = dimod.BinaryQuadraticModel.from_qubo(Q)
    if encoding == "cell":
        qubo_cell.fix_endpoints_cell(bqm, inst)
    return bqm


class Model:
    """QUBO einer (Instanz, Encoding) inkl. aller Hilfsgroessen."""

    def __init__(self, inst, encoding, allowed):
        p = PARAMS[encoding]
        self.inst, self.encoding, self.allowed = inst, encoding, allowed
        self.Q, self.next_aux = build_qubo(inst, encoding=encoding, A=p["A"],
                                           B=p["B"], M=p["M"], allowed=allowed)
        self.var_of = (qubo_edge.enumerate_edge_vars(inst, allowed)
                       if encoding == "edge" else None)
        if encoding == "cell":
            self.n_logical = inst.WIDTH * inst.HEIGHT * inst.NUM_COLORS
            self.cell_aux = qubo_cell.enumerate_cell_aux(inst, allowed)
        else:
            self.n_logical = len(self.var_of)
            self.cell_aux = None
        self.bqm = to_bqm(self.Q, inst, encoding)

    def e_min(self, ref):
        return theoretical_min_energy(self.bqm, self.inst, self.encoding, ref,
                                      self.allowed)

    def board_sample(self, board, cascades=()):
        """Bitstring zu einem Board {(x,y): farbe} ueber ALLE Variablen des
        (ggf. CEGAR-erweiterten) QUBOs: logische Variablen aus dem Board,
        Rosenberg-Aux exakt (y = x_a x_b), Kaskaden-Aux exakt
        (w_j = w_{j-1} z_{j+1}). Nur fuer Boards, deren Kanten sich aus
        gleichfarbigen Nachbarn ergeben (gilt fuer gueltige Loesungen)."""
        inst, W, K = self.inst, self.inst.WIDTH, self.inst.NUM_COLORS
        s = {}
        if self.encoding == "cell":
            for y in range(inst.HEIGHT):
                for x in range(W):
                    for c in range(K):
                        s[inst.variable_index(x, y, c)] = int(board.get((x, y)) == c)
            for (a, b, c), aux in self.cell_aux.items():
                s[aux] = int(board.get((a % W, a // W)) == c
                             and board.get((b % W, b // W)) == c)
        else:
            for (a, b, c), vid in self.var_of.items():
                s[vid] = int(board.get((a % W, a // W)) == c
                             and board.get((b % W, b // W)) == c)
        return extend_cascades(s, cascades)

    def size(self, bqm=None):
        bqm = bqm if bqm is not None else self.bqm
        return bqm_size(bqm, self.n_logical)


def extend_cascades(sample, cascades):
    """Setzt die Aux-Variablen der Zyklus-Kaskaden exakt (Produkt-Praefixe)."""
    s = dict(sample)
    for var_ids, aux_ids in cascades:
        prev = s.get(var_ids[0], 0)
        for k, aux in enumerate(aux_ids):
            prev = prev * s.get(var_ids[k + 1], 0)
            s[aux] = prev
    return s


def restrict(sample, bqm):
    return {v: sample.get(v, 0) for v in bqm.variables}


def bqm_size(bqm, n_logical):
    n = bqm.num_variables
    aux = sum(1 for v in bqm.variables if v >= n_logical)
    coefs = [abs(b) for b in bqm.linear.values() if b != 0]
    coefs += [abs(b) for b in bqm.quadratic.values() if b != 0]
    return {
        "variables": n, "logical": n - aux, "aux": aux,
        "quadratic_terms": bqm.num_interactions,
        "density": bqm.num_interactions / (n * (n - 1) / 2) if n > 1 else 0.0,
        "coef_min_abs": min(coefs) if coefs else 0.0,
        "coef_max_abs": max(coefs) if coefs else 0.0,
    }


def bqm_sha256(bqm):
    """Kanonischer Hash eines BQM (unabhaengig von der Einfuegereihenfolge)."""
    lin = sorted((int(v), float(b)) for v, b in bqm.linear.items())
    quad = sorted((min(int(u), int(v)), max(int(u), int(v)), float(b))
                  for (u, v), b in bqm.quadratic.items())
    return sha256_text(dumps([lin, quad, float(bqm.offset)]))


def board_to_grid(board, inst):
    """{(x,y): c} -> Zeilenliste (None = unbelegt, -1 = mehrfarbig)."""
    return [[board.get((x, y)) for x in range(inst.WIDTH)]
            for y in range(inst.HEIGHT)]


def grid_to_board(grid):
    return {(x, y): c for y, row in enumerate(grid) for x, c in enumerate(row)
            if c is not None}

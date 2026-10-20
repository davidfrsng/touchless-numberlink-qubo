"""Verletzungen eines Reads nach der formalen Definition, gleich fuer Cell-
und Edge-Encoding (Paper, Problem Definition: (G1) Grad, (G2) Zusammenhang,
(P5) Coverage, (P6) keine Selbstberuehrung).

Gezaehlt wird auf dem dekodierten Spielfeld. Jede Zelle traegt die MENGE der
Farben, die ihr der Read gibt:
  cell: {c : x_{v,c} = 1}
  edge: Farben der an der Zelle anliegenden aktiven Kanten
Endpunkte tragen per Definition genau ihre Farbe (sie sind fixiert) und
sind nie verletzt; ihre Variablen im Read werden ignoriert.

  coverage            freie Zellen ohne Farbe (coverage_empty) oder mit
                      mehreren Farben (coverage_multi)
  degree              (Zelle, Farbe)-Paare mit falscher Zahl gleichfarbiger
                      Nachbarn: Endpunkt der Farbe genau 1, sonst genau 2.
                      Eine mehrfarbige Zelle zaehlt fuer jede ihrer Farben
                      als Nachbar. Ein Pfad, der sich selbst beruehrt, ist
                      damit eine Verletzung (P6), auch im Edge-Encoding.
  cycles              echte Zyklen: Zusammenhangskomponente einer Farbe
                      ohne Endpunkt, in der jede Zelle genau 2 gleichfarbige
                      Nachbarn hat (geschlossener Ring)
  disconnected_cells  freie (Zelle, Farbe)-Paare in einer Komponente, die
                      nicht beide Endpunkte der Farbe enthaelt und kein
                      echter Zyklus ist (Bruchstuecke, abgerissene Pfade)
Nur edge, Sicht der Kanten (das, was das Edge-QUBO bestraft):
  edge_degree         (Zelle, Farbe)-Paare mit falscher Zahl aktiver Kanten
                      der Farbe: Endpunkt genau 1, sonst genau 2. Freie
                      Zellen ohne Kante der Farbe zaehlen hier nicht (das
                      ist coverage).
  edge_cycles         echte Zyklen auf den aktiven Kanten, find_genuine_cycles
                      (dieselbe Funktion, die CEGAR ausloest)
Gegen die Referenzloesung (nur wenn ref gegeben):
  correct_cells       freie Zellen, die genau die Referenzfarbe tragen
  hamming             logische Variablen, die von der Referenzloesung
                      abweichen (ohne Hilfsvariablen, ohne Endpunkt-
                      Variablen im Cell-Encoding)
  class               "solution" (keine Verletzung auf dem Spielfeld),
                      "cycle" (mindestens ein echter Zyklus), sonst "invalid"

Der alte Verifier (solution_verifier.verify) bleibt fuer die Thesis
unveraendert. Seine Kategorie "cycle" zaehlt jede vom ersten Endpunkt
unerreichbare Zelle, also auch Bruchstuecke, und eine mehrfarbige Zelle
zaehlt dort fuer keine Farbe.
"""
from collections import Counter

from .cycles import find_genuine_cycles


class ReadChecker:
    """Prueft Reads einer (Instanz, Encoding). Alles, was nicht vom Read
    abhaengt, wird einmal vorberechnet.

    ref:    Referenzloesung {(x, y): farbe} oder None
    var_of: Edge-Encoding: {(a_idx, b_idx, c): var_id} aus
            enumerate_edge_vars mit derselben allowed-Menge wie das QUBO
    """

    def __init__(self, inst, encoding, ref=None, var_of=None):
        if encoding not in ("cell", "edge"):
            raise ValueError(f"Unbekanntes Encoding {encoding!r}")
        if encoding == "edge" and var_of is None:
            raise ValueError("Edge-Encoding braucht var_of")
        self.inst, self.encoding, self.var_of = inst, encoding, var_of
        W, H, K = inst.WIDTH, inst.HEIGHT, inst.NUM_COLORS
        self.K = K
        self.cells = [(x, y) for y in range(H) for x in range(W)]
        self.term = {tuple(p): c for c, pts in inst.ENDPOINTS.items() for p in pts}
        self.free = [p for p in self.cells if p not in self.term]
        self.nbrs = {p: [tuple(q) for q in inst.neighbors(*p)] for p in self.cells}
        self.ref = {tuple(p): c for p, c in ref.items()} if ref is not None else None
        if encoding == "cell":
            self.cell_vars = [(p, c, inst.variable_index(p[0], p[1], c))
                              for p in self.free for c in range(K)]
            bits = [((p, c), v) for p, c, v in self.cell_vars]
        else:
            self.edges = [((a % W, a // W), (b % W, b // W), c, v)
                          for (a, b, c), v in var_of.items()]
            bits = [((p, q, c), v) for p, q, c, v in self.edges]
        if self.ref is not None:
            if encoding == "cell":
                self.ref_bits = {v: int(self.ref[key[0]] == key[1]) for key, v in bits}
            else:
                self.ref_bits = {v: int(self.ref[p] == c and self.ref[q] == c)
                                 for (p, q, c), v in bits}

    def colors(self, sample):
        """{(x, y): set(farben)} des Reads; Endpunkte = ihre Farbe."""
        col = {p: set() for p in self.free}
        if self.encoding == "cell":
            for p, c, v in self.cell_vars:
                if sample.get(v, 0) == 1:
                    col[p].add(c)
        else:
            for p, q, c, v in self.edges:
                if sample.get(v, 0) == 1:
                    for r in (p, q):
                        if r in col:
                            col[r].add(c)
        for p, c in self.term.items():
            col[p] = {c}
        return col

    def check(self, sample):
        """sample: {var_id: 0/1} (fehlende Variablen = 0) -> dict"""
        col = self.colors(sample)
        empty = sum(1 for p in self.free if not col[p])
        multi = sum(1 for p in self.free if len(col[p]) > 1)

        deg = {}
        degree = 0
        for p, cs in col.items():
            for c in cs:
                n = sum(1 for q in self.nbrs[p] if c in col[q])
                deg[(p, c)] = n
                if n != (1 if self.term.get(p) == c else 2):
                    degree += 1

        cycle_lengths, disconnected = [], 0
        for c in range(self.K):
            nodes = {p for p in self.cells if c in col[p]}
            seen = set()
            for s in sorted(nodes):
                if s in seen:
                    continue
                comp, stack = [s], [s]
                seen.add(s)
                while stack:
                    u = stack.pop()
                    for v in self.nbrs[u]:
                        if v in nodes and v not in seen:
                            seen.add(v)
                            comp.append(v)
                            stack.append(v)
                n_term = sum(1 for p in comp if self.term.get(p) == c)
                if n_term == 2:
                    continue
                if n_term == 0 and all(deg[(p, c)] == 2 for p in comp):
                    cycle_lengths.append(len(comp))
                    continue
                disconnected += sum(1 for p in comp if p not in self.term)

        coverage = empty + multi
        if coverage == degree == disconnected == len(cycle_lengths) == 0:
            cls = "solution"
        elif cycle_lengths:
            cls = "cycle"
        else:
            cls = "invalid"
        out = {
            "class": cls,
            "coverage": coverage, "coverage_empty": empty, "coverage_multi": multi,
            "degree": degree,
            "n_cycles": len(cycle_lengths), "cycle_lengths": sorted(cycle_lengths),
            "disconnected_cells": disconnected,
            "edge_degree": None, "edge_cycles": None,
            "n_free_cells": len(self.free),
            "correct_cells": None, "hamming": None,
        }
        if self.encoding == "edge":
            edeg = Counter()
            for p, q, c, v in self.edges:
                if sample.get(v, 0) == 1:
                    edeg[(p, c)] += 1
                    edeg[(q, c)] += 1
            bad = sum(1 for (p, c), n in edeg.items()
                      if n != (1 if self.term.get(p) == c else 2))
            bad += sum(1 for p, c in self.term.items() if edeg[(p, c)] == 0)
            out["edge_degree"] = bad
            out["edge_cycles"] = len(find_genuine_cycles(
                self.inst, "edge", sample=sample, var_of=self.var_of))
        if self.ref is not None:
            out["correct_cells"] = sum(1 for p in self.free if col[p] == {self.ref[p]})
            out["hamming"] = sum(1 for v, b in self.ref_bits.items()
                                 if int(sample.get(v, 0) == 1) != b)
        return out

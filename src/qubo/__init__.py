"""QUBO-Builder fuer Flow Free — zwei Encodings, gemeinsame Schnittstelle.

  - "cell": Cell-Color-Encoding (x_{v,c}), Grad-Constraint via Rosenberg
            (Aux-Variablen). Siehe qubo_cell.py.
  - "edge": Edge-Color-Encoding (e_{{u,v},c}), nativ quadratisch, keine
            Aux-Variablen. Siehe qubo_edge.py.

Gemeinsame, encoding-bewusste API:
  build_qubo(inst, encoding=..., A, B, M, allowed)   -> (Q, next_aux)
  qubo_stats(inst, encoding=..., A, B, M, allowed)    -> dict
  build_bqm_fixed(inst, encoding=..., A, B, M, allowed) -> dimod BQM
  reconstruct(inst, sample, encoding=..., allowed)    -> {(x,y): color}
  add_cycle_penalty(...)  -> Zyklus-No-Good als Rosenberg-Kaskade, beide Encodings
  add_cycle_penalty_log(...) -> derselbe No-Good mit ceil(log2 r) - 1 Aux (cycle_log.py)

Default-Encoding ist "edge". Per Aufruf (CLI --qubo=cell|edge in den
Experimenten) waehlbar.
"""
from . import qubo_cell, qubo_edge
from .cegar import cycle_components, cycle_no_good_vars
from .ground_state import theoretical_min_energy, reference_solution

DEFAULT_ENCODING = "edge"
ENCODINGS = ("cell", "edge")

# Zyklus-No-Good (CEGAR) fuer beide Encodings: ein Produkt beliebiger Binaervariablen
add_cycle_penalty = qubo_cell.add_cycle_penalty
from .cycle_log import add_cycle_penalty_log  # noqa: E402,F401


def _check(encoding):
    if encoding not in ENCODINGS:
        raise ValueError(
            f"Unbekanntes Encoding {encoding!r}, erlaubt: {ENCODINGS}")


def build_qubo(inst, encoding=DEFAULT_ENCODING,
               A=50.0, B=20.0, M=300.0, allowed=None):
    _check(encoding)
    if encoding == "cell":
        return qubo_cell.build_qubo_cell(inst, A=A, B=B, M=M, allowed=allowed)
    return qubo_edge.build_qubo_edge(inst, A=A, B=B, allowed=allowed)


def qubo_stats(inst, encoding=DEFAULT_ENCODING,
               A=50.0, B=20.0, M=300.0, allowed=None):
    _check(encoding)
    if encoding == "cell":
        return qubo_cell.qubo_stats_cell(inst, A=A, B=B, M=M, allowed=allowed)
    return qubo_edge.qubo_stats_edge(inst, A=A, B=B, allowed=allowed)


def build_bqm_fixed(inst, encoding=DEFAULT_ENCODING,
                    A=50.0, B=20.0, M=300.0, allowed=None):
    """Baut die QUBO, erzeugt ein dimod-BQM und fixiert Endpunkte
    (encoding-spezifisch). Rueckgabe: dimod.BinaryQuadraticModel."""
    _check(encoding)
    import dimod
    Q, _ = build_qubo(inst, encoding=encoding, A=A, B=B, M=M, allowed=allowed)
    bqm = dimod.BinaryQuadraticModel.from_qubo(Q)
    if encoding == "cell":
        qubo_cell.fix_endpoints_cell(bqm, inst)
    else:
        qubo_edge.fix_endpoints_edge(bqm, inst)
    return bqm


def reconstruct(inst, sample, encoding=DEFAULT_ENCODING, allowed=None):
    _check(encoding)
    if encoding == "cell":
        return qubo_cell.reconstruct_cell(inst, sample)
    return qubo_edge.reconstruct_edge(inst, sample, allowed=allowed)

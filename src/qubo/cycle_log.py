"""Cycle no-good with logarithmically many auxiliary variables.

Forbids that all r variables z_1..z_r of a detected cycle are 1 at the same time:

    H = P/2 * x (x - 1),   x = sum_i z_i - 2 t,   t = sum_j c_j a_j

with m = ceil(log2 r) - 1 binary auxiliaries a_j. The coefficients
c = (1, 2, ..., 2^(m-2), K - (2^(m-1) - 1)) with K = r/2 - 1 let t take exactly
the values 0..K (bounded binary encoding; plain powers of two would allow
t = r/2 for some r, e.g. r = 6, and leave the full cycle unpenalized).
For an integer x, x (x - 1) / 2 >= 0 with equality iff x is 0 or 1:
  - s = sum z < r: t = floor(s / 2) <= K gives x in {0, 1}, so min H = 0;
  - s = r:         x = r - 2t >= 2 for every t <= K, so min H = P (at t = K).
A valid solution never contains a whole penalized cycle, so E_min is unchanged,
and the full cycle costs at least P. Every cycle on a grid has an even length
(grid graphs are bipartite), which the construction needs.

Compared with the Rosenberg cascade (qubo_cell.add_cycle_penalty: r - 1
auxiliaries, 3 (r - 1) couplings) this term needs only ceil(log2 r) - 1
auxiliaries, but couples all r cycle variables pairwise (r (r - 1) / 2 couplings).
"""
import math

from .qubo_cell import _add


def log_coefficients(r):
    """Coefficients c_j of t = sum_j c_j a_j; t takes exactly the values 0..r/2 - 1."""
    if r < 4 or r % 2:
        raise ValueError(f"log cycle term needs an even cycle length r >= 4, got {r}")
    k = r // 2 - 1
    m = math.ceil(math.log2(r)) - 1
    return [1 << j for j in range(m - 1)] + [k - ((1 << (m - 1)) - 1)]


def add_cycle_penalty_log(Q, var_ids, next_aux, P):
    """Adds P/2 * x (x - 1) for the cycle variables var_ids to Q (dict, upper
    triangle). Returns the new auxiliary variable ids."""
    coeffs = log_coefficients(len(var_ids))
    aux = list(range(next_aux[0], next_aux[0] + len(coeffs)))
    next_aux[0] += len(coeffs)
    for i, zi in enumerate(var_ids):
        for zk in var_ids[i + 1:]:
            _add(Q, zi, zk, P)
    for c, a in zip(coeffs, aux):
        for z in var_ids:
            _add(Q, z, a, -2 * P * c)
        _add(Q, a, a, P * (2 * c * c + c))
    for j, (cj, aj) in enumerate(zip(coeffs, aux)):
        for cl, al in zip(coeffs[j + 1:], aux[j + 1:]):
            _add(Q, aj, al, 4 * P * cj * cl)
    return aux


def log_aux_values(z_values):
    """Auxiliary values that minimize the term for the given cycle variable values
    (H = 0 if not all are 1, H = P if all are 1)."""
    coeffs = log_coefficients(len(z_values))
    t = min(sum(z_values) // 2, sum(coeffs))
    m = len(coeffs)
    bits = [0] * m
    rest = t
    if t > (1 << (m - 1)) - 1:
        bits[-1] = 1
        rest = t - coeffs[-1]
    for j in range(m - 1):
        bits[j] = (rest >> j) & 1
    return bits

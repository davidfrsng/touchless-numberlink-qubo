"""Exhaustive check of the logarithmic cycle term (src/qubo/cycle_log.py).

For every even cycle length r = 4..16 and every assignment of the r cycle
variables, the minimum over the auxiliaries must be 0 if not all are 1 and
exactly P if all are 1; log_aux_values must attain that minimum, and the number
of auxiliaries must be ceil(log2 r) - 1. Needs no D-Wave packages.

Run: python experiments/cycle_static_log/tests/test_log_term.py
"""
import itertools
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "src"))
from qubo.cycle_log import add_cycle_penalty_log, log_aux_values, log_coefficients  # noqa: E402


def energy(Q, x):
    return sum(v * x[i] * x[j] for (i, j), v in Q.items())


def check(r, P):
    Q, next_aux = {}, [r]
    aux = add_cycle_penalty_log(Q, list(range(r)), next_aux, P)
    assert len(aux) == math.ceil(math.log2(r)) - 1, (r, len(aux))
    assert sum(log_coefficients(r)) == r // 2 - 1
    for z in itertools.product((0, 1), repeat=r):
        best = min(energy(Q, list(z) + list(a))
                   for a in itertools.product((0, 1), repeat=len(aux)))
        want = P if all(z) else 0.0
        assert abs(best - want) < 1e-9, (r, z, best)
        got = energy(Q, list(z) + log_aux_values(list(z)))
        assert abs(got - want) < 1e-9, (r, z, got)
    return len(aux)


if __name__ == "__main__":
    for r in range(4, 17, 2):
        for P in (1.0, 2.0):
            m = check(r, P)
        print(f"OK  r = {r:2d}: {m} auxiliaries (cascade: {r - 1})")
    for bad in (3, 5, 2):
        try:
            log_coefficients(bad)
            raise AssertionError(f"r = {bad} not rejected")
        except ValueError:
            pass
    print("all checks passed")

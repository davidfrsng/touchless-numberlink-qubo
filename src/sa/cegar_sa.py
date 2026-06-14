"""CEGAR-Schleife fuer den SA-Solver (sa_solver/run.py).

Analog zu qa.sampling.solve_run_penalty, nur mit SimulatedAnnealingSampler
statt QPU: SA sampelt -> find_cycles -> add_cycle_penalty ins QUBO -> neu
sampeln, bis zyklenfrei oder max_iter erreicht.

Erwartet src, src/sa auf sys.path (durch das aufrufende run.py gesetzt),
damit `from qubo import ...` und `from sa_solver import find_cycles`
aufgeloest werden.
"""
import dimod
from dwave.samplers import SimulatedAnnealingSampler

from sa_solver import find_cycles
from qubo import (
    build_qubo, reconstruct, add_cycle_penalty, qubo_cell, qubo_edge,
    cycle_components, cycle_no_good_vars)


def solve_run_cegar_sa(inst, encoding, A, B, M, allowed,
                       num_reads, num_sweeps, seed,
                       cycle_penalty, max_iter):
    """CEGAR fuer SA (analog zu solve_run_penalty in qa.sampling):
    SA sampelt -> find_cycles -> add_cycle_penalty ins QUBO -> neu sampeln,
    bis zyklenfrei oder max_iter erreicht."""
    Q, next_aux = build_qubo(inst, encoding=encoding, A=A, B=B, M=M,
                             allowed=allowed)
    var_of = (qubo_edge.enumerate_edge_vars(inst, allowed)
              if encoding == "edge" else None)

    res = None
    it = 0
    first_energies = first_occ = None
    num_reads_effective = num_reads
    for it in range(1, max_iter + 1):
        bqm_p = dimod.BinaryQuadraticModel.from_qubo(Q)
        if encoding == "cell":
            qubo_cell.fix_endpoints_cell(bqm_p, inst)

        sampleset = SimulatedAnnealingSampler().sample(
            bqm_p, num_reads=num_reads, num_sweeps=num_sweeps,
            seed=seed + it)
        best = sampleset.first
        sample = dict(best.sample)
        solution = reconstruct(inst, sample, encoding=encoding, allowed=allowed)
        num_reads_effective = len(sampleset.record)
        if it == 1:
            # Read-Verteilung der ersten Iteration (Basis-QUBO, ohne
            # Zyklus-Penalties) - Grundlage fuer read-level p_gs im Tuning.
            # Bestehende Aufrufer ignorieren diese Felder.
            first_energies = [float(e) for e in sampleset.record.energy]
            first_occ = [int(n) for n in sampleset.record.num_occurrences]

        cycles = find_cycles(inst, solution)
        if not cycles:
            break

        added = False
        for comp in cycle_components(inst, cycles):
            vids = cycle_no_good_vars(inst, encoding, comp, sample, var_of)
            if vids:
                add_cycle_penalty(Q, vids, next_aux, cycle_penalty)
                added = True
        if not added:
            break

    return {
        "energy": float(best.energy),
        "sample": sample,
        "solution": solution,
        "cycle_iterations": it,
        "num_reads_effective": num_reads_effective,
        "first_iter_energies": first_energies,
        "first_iter_occurrences": first_occ,
    }

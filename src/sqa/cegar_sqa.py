"""CEGAR-Schleife fuer Simulated Quantum Annealing (SQA / Pfadintegral-QMC).

Klon von sa.cegar_sa.solve_run_cegar_sa, nur mit dem PathIntegralAnnealingSampler
(dwave.samplers) statt dem SimulatedAnnealingSampler. Der SQA-Sampler simuliert
KLASSISCH ein transversales Feld (Trotter-Replikas) und bildet damit
Quanten-Tunneln nach - der direkte SA-vs-SQA-Vergleich auf dem IDENTISCHEN QUBO
isoliert den Tunnel-Mechanismus von der thermischen Hopping-Dynamik (0 QPU,
kein Embedding noetig).

WICHTIG: Ohne expliziten Hd_field-Schedule setzt der Sampler das Transversalfeld
auf NULL -> dann ist "SQA" faktisch SA. build_sqa_schedule baut daher einen
echten Quanten-Anneal-Schedule: das Problemfeld Hp folgt der gleichen
(automatisch aus dem Modell bestimmten) geometrischen beta-Range wie SA, das
Transversalfeld Hd faehrt von hoch (Gamma0 * beta_max) auf 0 herunter. Gamma0
ist der einzige SQA-spezifische Knopf.
"""
import numpy as np
import dimod
from dwave.samplers import PathIntegralAnnealingSampler
from dwave.samplers.sqa.sampler import _default_ising_beta_range

from sa_solver import find_cycles
from qubo import (
    build_qubo, reconstruct, add_cycle_penalty, qubo_cell, qubo_edge,
    cycle_components, cycle_no_good_vars)

# Default-Transversalfeldstaerke. Empirisch auf der WSC-Positivkontrolle bestimmt:
# ab Gamma0=3 schlaegt SQA dort SA klar (p_gs ~1.5-2x), bei 2 nur knapp. Gamma0
# hat keinen SA-Pendant ("ungetunte Baseline" gilt nur fuer reads x sweeps);
# dieser Wert ist die Transversalfeldstaerke, bei der die Kontrolle Tunneln
# nachweisbar macht. Pro Lauf via --Gamma0 ueberschreibbar.
DEFAULT_GAMMA0 = 3.0


def build_sqa_schedule(bqm, num_sweeps, Gamma0=DEFAULT_GAMMA0):
    """Echter SQA-Anneal-Schedule fuer den PathIntegralAnnealingSampler.
    Gibt (beta_range, Hd_field) zurueck:
      - beta_range: automatisch aus dem Modell (gleiche Heuristik wie SA) -> das
        Problemfeld Hp folgt intern geomspace(beta_range, num_sweeps).
      - Hd_field: transversales Feld, linear von Gamma0*beta_max auf 0 (laenge
        num_sweeps), skaliert mit der Ziel-inversen-Temperatur (beta_max).
    Aufrufer gibt zusaetzlich beta_schedule_type='geometric',
    num_sweeps_per_beta=1 und beta_range an den Sampler."""
    ising = bqm.spin
    beta_range = list(_default_ising_beta_range(ising.linear, ising.quadratic))
    beta_max = beta_range[-1]
    s = np.linspace(0.0, 1.0, num_sweeps)
    Hd_field = beta_max * Gamma0 * (1.0 - s)
    return beta_range, Hd_field


def solve_run_cegar_sqa(inst, encoding, A, B, M, allowed,
                        num_reads, num_sweeps, seed,
                        cycle_penalty, max_iter, Gamma0=DEFAULT_GAMMA0):
    """CEGAR fuer SQA (analog zu sa.cegar_sa.solve_run_cegar_sa): der
    PathIntegralAnnealingSampler sampelt (mit Transversalfeld-Schedule) ->
    find_cycles -> add_cycle_penalty ins QUBO -> neu sampeln, bis zyklenfrei
    oder max_iter erreicht."""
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

        beta_range, Hd_field = build_sqa_schedule(bqm_p, num_sweeps, Gamma0)
        sampleset = PathIntegralAnnealingSampler().sample(
            bqm_p, num_reads=num_reads, num_sweeps=num_sweeps,
            num_sweeps_per_beta=1, beta_schedule_type="geometric",
            beta_range=beta_range, Hd_field=Hd_field, seed=seed + it)
        best = sampleset.first
        sample = dict(best.sample)
        solution = reconstruct(inst, sample, encoding=encoding, allowed=allowed)
        num_reads_effective = len(sampleset.record)
        if it == 1:
            # Read-Verteilung der ersten Iteration (Basis-QUBO, ohne
            # Zyklus-Penalties) - Grundlage fuer read-level p_gs.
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

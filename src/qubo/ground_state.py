"""QUBO-Grundzustand: theoretisches Energie-Minimum (Energie einer gueltigen
Loesung unter dem Penalty-QUBO) plus die dafuer noetige klassische
Referenzloesung. Beide QPU-frei.
"""
from . import qubo_edge


def theoretical_min_energy(bqm, inst, encoding, ref_sol, allowed):
    """Theoretisches Energie-Minimum (QUBO-Grundzustand): die Energie einer
    GUELTIGEN Loesung unter dem (Endpunkt-fixierten) BQM. Bei korrekt
    konstruiertem Penalty-QUBO (A, B > 0, M >= 4B) nehmen alle Penalty-Terme an
    einer gueltigen Loesung Wert 0 an -> diese Loesung ist der Grundzustand.

    Vorgehen: logische Variablen auf die klassische Referenzloesung ref_sol
    fixieren, dann die verbleibenden Variablen (nur die Rosenberg-Aux im
    Cell-Encoding; Edge hat keine) energetisch optimal setzen. Die Aux sind
    im Basis-QUBO untereinander entkoppelt (nur logisch<->aux-Kopplungen),
    nach dem Fixieren also rein linear -> exaktes Per-Variable-Minimum.

    Gilt fuer das BASIS-QUBO ohne CEGAR-Zyklus-Penalties; eine gueltige
    (azyklische) Loesung wird von keiner Zyklus-Penalty getroffen, daher
    bleibt dieser Wert auch das Ziel der CEGAR-Iteration."""
    resid = bqm.copy()
    W = inst.WIDTH
    K = inst.NUM_COLORS
    if encoding == "cell":
        n_cell = W * inst.HEIGHT * K
        for v in list(resid.variables):
            if v < n_cell:
                cell, c = divmod(v, K)
                val = 1 if ref_sol.get((cell % W, cell // W)) == c else 0
                resid.fix_variable(v, val)
    else:
        inv = {vid: key for key, vid
               in qubo_edge.enumerate_edge_vars(inst, allowed).items()}
        for v in list(resid.variables):
            a, b, c = inv.get(v, (None, None, None))
            if a is None:
                continue
            val = 1 if (ref_sol.get((a % W, a // W)) == c
                        and ref_sol.get((b % W, b // W)) == c) else 0
            resid.fix_variable(v, val)
    # Residual: nur entkoppelte Aux (Cell) bzw. leer (Edge) -> linear minimieren.
    energy = float(resid.offset)
    for v in resid.variables:
        energy += min(0.0, float(resid.get_linear(v)))
    return energy


def reference_solution(inst):
    """Garantiert gueltige, azyklische Referenzloesung (QPU-frei) fuer die
    Berechnung des theoretischen Energie-Minimums. Bevorzugt SAT (exakt),
    faellt auf SA zurueck. Gibt {(x,y): farbe} oder None."""
    try:
        from sat_solver import solve_sat
        sol, _, _ = solve_sat(inst)
        if sol:
            return sol
    except Exception as e:  # pysat fehlt / Instanz infeasible
        print(f"  [!] SAT-Referenz nicht verfuegbar ({e}); versuche SA-Seed")
    try:
        from sa_solver_easy import solve as _sa_solve
        sol, _, _ = _sa_solve(inst, num_reads=1000, num_sweeps=2000)
        return sol or None
    except Exception:
        return None

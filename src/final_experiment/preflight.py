"""Phase `preflight` (Abschnitt 11): harte Korrektheits-Gates vor jedem Sampling.

Pro (Instanz, Encoding):
  2  SAT-Referenz existiert, Verifier meldet 0 Verstoesse
  3  Energie der Referenz == E_min
  4  SAT-Grundzustands-Census: alle Null-Penalty-Belegungen aufzaehlen, jede
     muss Energie E_min haben; genau eine gueltige (= Referenz)
  5  Decoder-Round-Trip: Referenz -> Bitstring -> reconstruct == Referenz
  6  Preprocessing-Soundness: jedes (Zelle, Farbe)-Paar der Referenz bleibt erlaubt
Global:
  7  FindCycles-Tests auf konstruierten Boards + Zyklus-Term-Test
  8  Penalty-Schranken
  9  Umgebung (Token, Solver erreichbar) - aus environment.json
Ein Verstoss gegen 2-8 ist ein Code-Fehler -> BugAbort.
"""
import itertools
import time

from qubo import add_cycle_penalty, reconstruct
from qubo.cycles import find_genuine_cycles
from qubo.qubo_edge import enumerate_edge_vars
from ground_states import enumerate_ground_states
from solution_verifier import verify

from .config import (ROOT, ENCODINGS, PARAMS, GS_EPS, CENSUS_CAP,
                     CYCLE_TEST_INSTANCE, cycle_penalty)
from .io import BugAbort, sha256_file, atomic_write_json
from .model import (load_instance, preprocess, Model, to_bqm, restrict,
                    bqm_sha256, grid_to_board, solve_sat_quiet)


def _bug(msg, **dump):
    raise BugAbort(msg, dump)


def preflight_job(args):
    """Worker: alle Instanz-Gates. Gibt {"bug": ...} statt einer Exception
    zurueck, damit der Dump den Prozesswechsel uebersteht."""
    rec, run_dir = args
    try:
        return _preflight_instance(rec, run_dir)
    except BugAbort as e:
        return {"bug": {"message": str(e), "dump": e.dump, "instance": rec["id"]}}


def _preflight_instance(rec, run_dir):
    t0 = time.perf_counter()
    rel = rec["path"]
    if sha256_file(ROOT / rel) != rec["sha256"]:
        _bug("Instanzdatei seit dem Manifest geaendert", path=rel)
    inst = load_instance(rel)
    ref = grid_to_board(rec["reference_solution"])
    out = {"id": rec["id"], "encodings": {}, "warnings": []}

    # 2: Referenz gueltig
    viol = verify(inst, ref)
    if viol:
        _bug("SAT-Referenz verletzt den Verifier", violations=viol)
    out["check2_reference_valid"] = True

    # 6: Preprocessing-Soundness, schuldigen Filter benennen
    allowed, _, stages = preprocess(inst)
    for name, stage in stages.items():
        lost = [[x, y, c] for (x, y), c in ref.items() if c not in stage[(x, y)]]
        if lost:
            _bug(f"Preprocessing unsound: Filter '{name}' entfernt Referenzpaare",
                 filter=name, lost_pairs=lost)
    out["check6_preprocessing_sound"] = True

    for enc in ENCODINGS:
        m = Model(inst, enc, allowed)
        e_min = m.e_min(ref)
        r = {"E_min": e_min, "size": m.size(), "bqm_sha256": bqm_sha256(m.bqm)}
        # 3: Energie der Referenz
        rs = restrict(m.board_sample(ref), m.bqm)
        e_ref = m.bqm.energy(rs)
        if abs(e_ref - e_min) > GS_EPS:
            _bug("E(Referenz) != E_min", encoding=enc, E_ref=e_ref, E_min=e_min)
        r["check3_reference_energy"] = e_ref
        # 5: Decoder-Round-Trip
        back = reconstruct(inst, rs, encoding=enc, allowed=allowed)
        diff = [[x, y] for (x, y) in ref if back.get((x, y)) != ref[(x, y)]]
        if diff:
            _bug("Decoder-Round-Trip liefert nicht die Referenz", encoding=enc,
                 differing_cells=diff)
        r["check5_round_trip"] = True
        # 4: Census
        tc = time.perf_counter()
        census = enumerate_ground_states(inst, enc, allowed, cap=CENSUS_CAP)
        for st in census["states"]:
            if enc == "cell":
                smp = restrict(m.board_sample(st["board"]), m.bqm)
            else:
                smp = restrict(st["sample"], m.bqm)
            e = m.bqm.energy(smp)
            if abs(e - e_min) > GS_EPS:
                _bug("SAT-Grundzustand hat nicht die Energie E_min",
                     encoding=enc, energy=e, E_min=e_min, cls=st["class"])
        cnt = census["counts"]
        if cnt["other"]:
            _bug("Grundzustand, der weder gueltig, zyklisch noch relaxiert ist",
                 encoding=enc, counts=cnt)
        valid = [st for st in census["states"] if st["class"] == "valid"]
        if rec.get("unique_solution") and len(valid) != 1:
            _bug("Census findet nicht genau eine gueltige Loesung", encoding=enc,
                 counts=cnt)
        if valid and any(valid[0]["board"].get(p) != c for p, c in ref.items()):
            _bug("Gueltiger Grundzustand != Referenzloesung", encoding=enc)
        if cnt["cyclic"] or cnt["relaxed"]:
            out["warnings"].append(f"{rec['id']}/{enc}: Grundzustaende mit Zyklus "
                                   f"{cnt['cyclic']}, relaxiert {cnt['relaxed']}")
        if census["cap_hit"]:
            out["warnings"].append(f"{rec['id']}/{enc}: Census-Grenze "
                                   f"{CENSUS_CAP} erreicht")
        r["check4_census"] = {**cnt, "cap_hit": census["cap_hit"],
                              "wall_s": time.perf_counter() - tc}
        # Basis-QUBO fuer die Laufzeit-Pruefung speichern
        atomic_write_json(run_dir / "qubos" / f"{rec['id']}__{enc}.json",
                          {"bqm_sha256": r["bqm_sha256"], "E_min": e_min,
                           "bqm": m.bqm.to_serializable()})
        out["encodings"][enc] = r
    out["wall_s"] = time.perf_counter() - t0
    return out


# ---------------------------------------------------------------------------
# Check 7: FindCycles auf konstruierten Boards + Zyklus-Term-Test
# ---------------------------------------------------------------------------
class _Synth:
    """Minimale Instanz fuer die Unit-Tests (5x5, zwei Farben)."""
    WIDTH = HEIGHT = 5
    NUM_COLORS = 2
    ENDPOINTS = {0: [(0, 0), (4, 0)], 1: [(0, 4), (4, 4)]}

    def neighbors(self, x, y):
        return [(x + dx, y + dy) for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1))
                if 0 <= x + dx < 5 and 0 <= y + dy < 5]

    def is_endpoint(self, x, y, c):
        return (x, y) in self.ENDPOINTS.get(c, [])

    def variable_index(self, x, y, c):
        return (y * 5 + x) * 2 + c


def _edge_sample(inst, var_of, cells_ring, color):
    """Aktiviert die Kanten zwischen aufeinanderfolgenden Zellen (Ring)."""
    W = inst.WIDTH
    s = {vid: 0 for vid in var_of.values()}
    for (a, b) in cells_ring:
        ia, ib = a[1] * W + a[0], b[1] * W + b[0]
        s[var_of[(min(ia, ib), max(ia, ib), color)]] = 1
    return s


def findcycles_unit_tests():
    inst = _Synth()
    block = [(1, 2), (2, 2), (2, 3), (1, 3)]
    ring8 = [(1, 1), (2, 1), (3, 1), (3, 2), (3, 3), (2, 3), (1, 3), (1, 2)]
    cases = {
        "cell_2x2_cycle_found": (lambda: find_genuine_cycles(
            inst, "cell", board={p: 0 for p in block}), 1),
        "cell_ring8_cycle_found": (lambda: find_genuine_cycles(
            inst, "cell", board={**{p: 1 for p in ring8}, (2, 2): 0}), 1),
        "cell_fragment_not_found": (lambda: find_genuine_cycles(
            inst, "cell", board={(2, 2): 0}), 0),
        "cell_open_path_not_found": (lambda: find_genuine_cycles(
            inst, "cell", board={(1, 2): 0, (2, 2): 0, (3, 2): 0}), 0),
        "cell_terminal_component_not_found": (lambda: find_genuine_cycles(
            inst, "cell", board={(0, 0): 0, (1, 0): 0, (1, 1): 0, (0, 1): 0}), 0),
    }
    var_of = enumerate_edge_vars(inst, None)
    ring_edges = list(zip(block, block[1:] + block[:1]))
    term_ring = [(0, 0), (1, 0), (1, 1), (0, 1)]
    cases.update({
        "edge_4cycle_found": (lambda: find_genuine_cycles(
            inst, "edge", sample=_edge_sample(inst, var_of, ring_edges, 0),
            var_of=var_of), 1),
        "edge_open_path_not_found": (lambda: find_genuine_cycles(
            inst, "edge", sample=_edge_sample(inst, var_of, ring_edges[:3], 0),
            var_of=var_of), 0),
        "edge_terminal_cycle_not_found": (lambda: find_genuine_cycles(
            inst, "edge", sample=_edge_sample(
                inst, var_of, list(zip(term_ring, term_ring[1:] + term_ring[:1])), 0),
            var_of=var_of), 0),
    })
    res = {}
    for name, (fn, expected) in cases.items():
        got = len(fn())
        res[name] = {"expected_cycles": expected, "found_cycles": got,
                     "ok": got == expected}
    return res


def cycle_term_test():
    """Auf der Zyklus-Demo-Instanz: ein Zyklus-Grundzustand liegt auf E_min;
    nach dem H_cycle-Term liegt er (bei optimalen Kaskaden-Aux) darueber,
    die gueltige Loesung bleibt bei E_min."""
    inst = load_instance(CYCLE_TEST_INSTANCE)
    ref = solve_sat_quiet(inst)[0]
    allowed = preprocess(inst)[0]
    out = {}
    for enc in ENCODINGS:
        m = Model(inst, enc, allowed)
        e_min = m.e_min(ref)
        census = enumerate_ground_states(inst, enc, allowed, cap=CENSUS_CAP)
        cyc = [s for s in census["states"] if s["class"] == "cyclic"]
        if not cyc:
            out[enc] = {"ok": False, "reason": "kein Zyklus-Grundzustand"}
            continue
        st = min(cyc, key=lambda s: sum(c["r"] for c in s["cycles"]))
        Q, next_aux, cascades = dict(m.Q), list(m.next_aux), []
        for c in st["cycles"]:
            a0 = next_aux[0]
            add_cycle_penalty(Q, c["var_ids"], next_aux, cycle_penalty(enc))
            cascades.append((c["var_ids"], list(range(a0, next_aux[0]))))
        bqm2 = to_bqm(Q, inst, enc)
        base = m.board_sample(st["board"]) if enc == "cell" else dict(st["sample"])
        e_cycle_before = m.bqm.energy(restrict(base, m.bqm))
        aux = [a for _, ids in cascades for a in ids]
        best = min(bqm2.energy(restrict({**base, **dict(zip(aux, combo))}, bqm2))
                   for combo in itertools.product((0, 1), repeat=len(aux)))
        e_valid = bqm2.energy(restrict(m.board_sample(ref, cascades), bqm2))
        ok = (abs(e_cycle_before - e_min) <= GS_EPS and best > e_min + GS_EPS
              and abs(e_valid - e_min) <= GS_EPS)
        out[enc] = {"ok": ok, "E_min": e_min, "E_cycle_before": e_cycle_before,
                    "E_cycle_after_min_over_aux": best, "E_valid_after": e_valid,
                    "cycle_lengths": [c["r"] for c in st["cycles"]]}
    return out


def penalty_bounds():
    res = {}
    for enc in ENCODINGS:
        p = PARAMS[enc]
        P = cycle_penalty(enc)
        Q, na = {}, [10]
        add_cycle_penalty(Q, [0, 1], na, P)
        mros_ok = (abs(Q[(0, 1)] - 2 * P) < 1e-12
                   and abs(Q[(10, 10)] - (3 * 2 * P + P)) < 1e-12)
        ok = p["A"] > 0 and p["B"] > 0 and P > 0 and mros_ok
        if enc == "cell":
            ok = ok and p["M"] >= 4 * p["B"]
        res[enc] = {"ok": ok, "A": p["A"], "B": p["B"], "M": p["M"], "P": P,
                    "M_ros": 2 * P, "M_ros_in_add_cycle_penalty": mros_ok}
    return res


def global_checks(environment, need_qpu):
    g = {"check7_findcycles": findcycles_unit_tests(),
         "check7_cycle_term": cycle_term_test(),
         "check8_penalty_bounds": penalty_bounds()}
    bad = [k for k, v in g["check7_findcycles"].items() if not v["ok"]]
    bad += [f"cycle_term/{k}" for k, v in g["check7_cycle_term"].items() if not v["ok"]]
    bad += [f"penalty/{k}" for k, v in g["check8_penalty_bounds"].items() if not v["ok"]]
    env_ok = True
    if need_qpu:
        q = (environment or {}).get("qpu", {})
        env_ok = bool(q.get("token_present") and q.get("solver_reachable"))
        if not env_ok:
            bad.append("environment: Token fehlt oder Solver nicht erreichbar")
    g["check9_environment"] = {"ok": env_ok, "qpu_needed": need_qpu}
    if bad:
        raise BugAbort("Globaler Preflight-Check fehlgeschlagen", {"failed": bad,
                                                                  "checks": g})
    return g

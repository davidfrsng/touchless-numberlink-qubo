"""Unit-Tests fuer src/cycle_static_local/core.py (ohne pytest).

Aufruf: python experiments/cycle_static_local/tests/test_core.py
Braucht fuer test_trigger_on_base_data den lokalen Hauptlauf (config.BASE_RUN).
"""
import json
import sys
import traceback
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "src"))
import cycle_static_local  # noqa: E402,F401
from cycle_static_local import config as C  # noqa: E402
from cycle_static_local import core as K  # noqa: E402
from final_experiment.config import CYCLE_TEST_INSTANCE, CENSUS_CAP, GS_EPS  # noqa: E402
from final_experiment.model import (Model, load_instance, preprocess, restrict,  # noqa: E402
                                    solve_sat_quiet)
from ground_states import enumerate_ground_states  # noqa: E402

import dimod  # noqa: E402

_CACHE = {}


def demo(enc):
    """Zyklus-Demo-Instanz 6x5/v1: hat gueltige und zyklische Grundzustaende."""
    if enc not in _CACHE:
        inst = load_instance(CYCLE_TEST_INSTANCE)
        allowed = preprocess(inst)[0]
        model = Model(inst, enc, allowed)
        census = enumerate_ground_states(inst, enc, allowed, cap=CENSUS_CAP)
        valid = [s for s in census["states"] if s["class"] == "valid"]
        cyclic = [s for s in census["states"] if s["class"] == "cyclic"]
        ref = solve_sat_quiet(inst)[0]
        _CACHE[enc] = (inst, model, ref, valid, cyclic)
    return _CACHE[enc]


def state_sample(model, st):
    """Bitstring eines Census-Zustands ueber alle Variablen des Basis-QUBOs."""
    return model.board_sample(st["board"]) if model.encoding == "cell" else dict(st["sample"])


def sampleset(bqm, samples):
    rows = [restrict(s, bqm) for s in samples]
    return dimod.SampleSet.from_samples_bqm(rows, bqm)


def make_state(enc, trigger_state, max_iter=C.CEGAR_MAX_ITER, term="cascade", colors="found"):
    inst, model, ref, _, _ = demo(enc)
    spec = {"instance": {"id": "6x5_normal_v1", "unique_solution": True},
            "E_min": model.e_min(ref), "max_iter": max_iter, "arm": f"sa_{enc}",
            "cycle_term": term, "cycle_colors": colors}
    trig = {"cycles": [K.cycle_json(c) for c in trigger_state["cycles"]]}
    return K.RunState(spec, inst, model, ref, trig)


def higher_energy_cyclic(model, st):
    """Zyklischer Zustand mit zusaetzlichem Defekt -> Energie ueber E_min,
    der Zyklus bleibt erhalten (fuer den Fall 'Read nicht bei E_min')."""
    s = state_sample(model, st)
    cyc_vars = {v for c in st["cycles"] for v in c["var_ids"]}
    flip = next(v for v in sorted(model.bqm.variables)
                if v < model.n_logical and v not in cyc_vars and s.get(v, 0) == 1)
    s = dict(s)
    s[flip] = 0
    return s


# ---------------------------------------------------------------------------
def test_pending_steps():
    N = None
    P = lambda c, k, sc, sk, m=10: K.pending_steps(  # noqa: E731
        {"cegar": c, "control": k}, {"cegar": sc, "control": sk}, m)
    # ITERATION_RULE "fixed": beide Zweige immer bis max_iter
    assert P(1, 1, N, N) == [("cegar", 2), ("control", 2)]
    # eine Loesung beendet keinen Zweig (bis 2026-11-14: doch)
    assert P(2, 2, N, "solved") == [("cegar", 3), ("control", 3)]
    assert P(3, 3, "solved", N) == [("cegar", 4), ("control", 4)]
    assert P(3, 3, "solved", "solved") == [("cegar", 4), ("control", 4)]
    # Abbruch zwischen den Zweigen -> der zurueckliegende Zweig holt auf
    assert P(3, 2, N, N) == [("control", 3)]
    assert P(3, 2, "solved", "solved") == [("control", 3)]
    assert P(2, 3, N, N) == [("cegar", 3)]
    # reembed_failed (nur QA) beendet nur cegar
    assert P(3, 3, "reembed_failed", N) == [("control", 4)]
    # max_iter erreicht
    assert P(10, 10, "solved", N) == []
    assert P(10, 10, "exhausted", "solved") == []
    assert P(9, 9, N, N) == [("cegar", 10), ("control", 10)]
    assert P(10, 9, "exhausted", N) == [("control", 10)]


def test_lowest_energy_cycles():
    for enc in ("cell", "edge"):
        inst, model, ref, valid, cyclic = demo(enc)
        assert cyclic, f"{enc}: Demo-Instanz ohne Zyklus-Grundzustand"
        e_min = model.e_min(ref)
        cyc = cyclic[0]
        ss = sampleset(model.bqm, [state_sample(model, cyc), state_sample(model, valid[0]),
                                   higher_energy_cyclic(model, cyclic[-1])])
        cycles, meta = K.lowest_energy_cycles(model, model.bqm, ss)
        assert abs(meta["E_lowest"] - e_min) <= GS_EPS
        assert meta["n_distinct_reads"] == 2 and meta["n_distinct_with_cycle"] == 1
        assert set(cycles) == {K.cycle_key(c) for c in cyc["cycles"]}, enc
        # nur der Zustand ueber E_min: dessen Zyklen zaehlen
        hi = higher_energy_cyclic(model, cyclic[-1])
        ss = sampleset(model.bqm, [hi, hi])
        cycles, meta = K.lowest_energy_cycles(model, model.bqm, ss)
        assert meta["E_lowest"] > e_min + GS_EPS
        assert meta["n_distinct_reads"] == 1 and meta["n_reads"] == 2
        assert set(cycles) == {K.cycle_key(c) for c in cyclic[-1]["cycles"]}, enc


def test_add_cycles_and_statuses():
    """ITERATION_RULE "fixed": kein Zweig endet vorzeitig, "solved" bleibt ab der
    ersten Loesung, cegar ohne Loesung -> "exhausted" nach max_iter."""
    for enc, term in [(e, t) for e in ("cell", "edge") for t in C.CYCLE_TERMS]:
        inst, model, ref, valid, cyclic = demo(enc)
        st = make_state(enc, cyclic[0], max_iter=5, term=term)
        n0 = len(st.penalized)
        assert n0 == len(cyclic[0]["cycles"]) and st.cascades
        # derselbe Zyklus ein zweites Mal -> kein neuer Term
        assert st.add_cycles(cyclic[0]["cycles"]) == []
        # cegar-BQM hat Aux-Variablen mehr, E_min unveraendert (sonst BugAbort)
        assert st.bqm("cegar").num_variables > model.bqm.num_variables
        assert st.bqm("control") is model.bqm
        bqm = st.bqm("cegar")
        hi = higher_energy_cyclic(model, cyclic[0])     # nur schon bestrafte Zyklen
        bad = dict(state_sample(model, valid[0]))       # gueltig bis auf eine Zelle
        v = next(v for v in sorted(model.bqm.variables)    # Terminals sind fixiert
                 if v < model.n_logical and bad.get(v, 0) == 1)
        bad[v] = 0
        # it 2: cegar ohne neuen Zyklus, Kontrolle loest -> beide laufen weiter
        rec = st.apply("cegar", 2, bqm, sampleset(bqm, [hi]), {}, "c2")
        assert rec["status_after"] is None and rec["cycles_added"] == [], enc
        rec = st.apply("control", 2, model.bqm,
                       sampleset(model.bqm, [state_sample(model, valid[0])]), {}, "k2")
        assert rec["status_after"] == "solved", enc
        assert st.pending() == [("cegar", 3), ("control", 3)], enc
        # it 3: wieder kein neuer Zyklus (frueher no_new_cycle) -> kein Abbruch;
        # Kontrolle ohne Loesung -> bleibt solved
        rec = st.apply("cegar", 3, bqm, sampleset(bqm, [hi]), {}, "c3")
        assert rec["status_after"] is None, (enc, rec["status_after"])
        rec = st.apply("control", 3, model.bqm, sampleset(model.bqm, [bad]), {}, "k3")
        assert rec["status_after"] == "solved", enc
        assert st.pending() == [("cegar", 4), ("control", 4)], enc
        # it 4: cegar loest; it 5 (= max_iter) ohne Loesung -> bleibt solved
        good = st.ref_sample()
        rec = st.apply("cegar", 4, bqm, sampleset(bqm, [good]), {}, "c4")
        assert rec["status_after"] == "solved", (enc, rec["status_after"])
        st.apply("control", 4, model.bqm, sampleset(model.bqm, [bad]), {}, "k4")
        rec = st.apply("cegar", 5, bqm, sampleset(bqm, [hi]), {}, "c5")
        assert rec["status_after"] == "solved" and rec["cycles_added"] == [], enc
        st.apply("control", 5, model.bqm, sampleset(model.bqm, [bad]), {}, "k5")
        assert st.finished(), enc
        out = st.record({"instance": "6x5_normal_v1"})
        assert out["cegar"]["success"] and out["control"]["success"], enc
        assert out["extra_iterations"] == 4 and out["control"]["iterations_used"] == 4
        # neue Zyklen werden vor max_iter aufgenommen; ohne Loesung -> exhausted /
        # unsolved nach max_iter
        st = make_state(enc, cyclic[0], max_iter=3, term=term)
        bqm = st.bqm("cegar")
        other = cyclic[-1]
        new = {K.cycle_key(c) for c in other["cycles"]} - st.penalized
        rec = st.apply("cegar", 2, bqm, sampleset(bqm, [higher_energy_cyclic(model, other)]),
                       {}, "a2")
        assert bool(rec["cycles_added"]) == bool(new) and rec["status_after"] is None, enc
        st.apply("control", 2, model.bqm, sampleset(model.bqm, [bad]), {}, "b2")
        bqm = st.bqm("cegar")
        rec = st.apply("cegar", 3, bqm, sampleset(bqm, [bad]), {}, "a3")
        assert rec["status_after"] == "exhausted", (enc, rec["status_after"])
        st.apply("control", 3, model.bqm, sampleset(model.bqm, [bad]), {}, "b3")
        assert st.finished(), enc
        out = st.record({})
        assert out["cegar"]["status"] == "exhausted" and out["control"]["status"] == "unsolved"


def test_log_cycle_term():
    """Zyklus-Term "log": dieselben Zyklen wie die Kaskade, ceil(log2 r) - 1 Aux pro
    Zyklus, Referenzloesung bei E_min, ein bestrafter Zyklus-Grundzustand mindestens
    P darueber."""
    import math
    from qubo.cycle_log import log_aux_values
    for enc in ("cell", "edge"):
        _, model, ref, _, cyclic = demo(enc)
        a = make_state(enc, cyclic[0], term="cascade")
        b = make_state(enc, cyclic[0], term="log")
        assert a.penalized == b.penalized, enc
        for var_ids, aux in b.cascades:
            assert len(aux) == math.ceil(math.log2(len(var_ids))) - 1, enc
        bqm = b.bqm("cegar")
        assert bqm.num_variables < a.bqm("cegar").num_variables, enc
        e_min = model.e_min(ref)
        assert abs(bqm.energy(restrict(b.ref_sample(), bqm)) - e_min) <= GS_EPS, enc
        s = dict(state_sample(model, cyclic[0]))
        for var_ids, aux in b.cascades:
            s.update(zip(aux, log_aux_values([s.get(v, 0) for v in var_ids])))
        assert bqm.energy(restrict(s, bqm)) >= e_min + b.P - GS_EPS, enc


def test_all_colors_edge():
    """cycle_colors "all" (nur edge): jede gefundene Schleife zusaetzlich in jeder Farbe,
    in der alle ihre Kanten eine Variable haben; dieselben Schleifen wie ohne; jede
    Variable eines Terms hat dessen Farbe; Referenzloesung bleibt bei E_min."""
    _, model, ref, _, cyclic = demo("edge")
    inv = {vid: (a, b, c) for (a, b, c), vid in model.var_of.items()}
    a = make_state("edge", cyclic[0], term="log")
    b = make_state("edge", cyclic[0], term="log", colors="all")
    assert a.penalized <= b.penalized
    for color, vids in b.penalized:
        assert all(inv[v][2] == color for v in vids)
    geom = lambda pen: {frozenset(inv[v][:2] for v in vids) for _, vids in pen}  # noqa: E731
    assert geom(b.penalized) == geom(a.penalized)
    n_want = 0
    for _, vids in a.penalized:
        edges = [inv[v][:2] for v in vids]
        n_want += sum(all((x, y, k) in model.var_of for x, y in edges)
                      for k in range(model.inst.NUM_COLORS))
    assert len(b.penalized) == n_want, (len(b.penalized), n_want)
    bqm = b.bqm("cegar")
    assert abs(bqm.energy(restrict(b.ref_sample(), bqm)) - model.e_min(ref)) <= GS_EPS
    print(f"    edge 6x5_1: {len(a.penalized)} gefundene Zyklen -> {len(b.penalized)} Terme")
    _, _, _, _, cyc_cell = demo("cell")
    try:
        make_state("cell", cyc_cell[0], colors="all")
        raise AssertionError("cell mit cycle_colors 'all' nicht abgelehnt")
    except ValueError:
        pass


def test_replay_reproduces_state():
    enc = "edge"   # 6x5/v1 edge hat mehrere verschiedene Zyklus-Grundzustaende
    inst, model, ref, valid, cyclic = demo(enc)
    assert len(cyclic) >= 2
    a = make_state(enc, cyclic[0])
    recs = []
    bqm = a.bqm("cegar")
    recs.append(a.apply("cegar", 2, bqm, sampleset(bqm, [higher_energy_cyclic(model, cyclic[1])]),
                        {}, "r1"))
    assert recs[-1]["cycles_added"], "zweiter Zyklus-Zustand bringt keine neuen Zyklen"
    recs.append(a.apply("control", 2, model.bqm,
                        sampleset(model.bqm, [higher_energy_cyclic(model, cyclic[0])]), {}, "r2"))
    recs = [json.loads(json.dumps(r, default=int)) for r in recs]
    b = make_state(enc, cyclic[0])
    for r in recs:
        b.replay(r)
    assert a.Q == b.Q and a.cascades == b.cascades and a.next_aux == b.next_aux
    assert a.status == b.status and a.pending() == b.pending() == [("cegar", 3),
                                                                     ("control", 3)]
    # Luecke in den Records wird erkannt
    c = make_state(enc, cyclic[0])
    try:
        c.replay(recs[1] | {"it": 3})
        raise AssertionError("Luecke nicht erkannt")
    except ValueError:
        pass


def test_reembed_failure_stops_only_cegar():
    enc = "cell"
    _, _, _, _, cyclic = demo(enc)
    st = make_state(enc, cyclic[0])
    st.fail_reembed(2, {"success": False})
    assert st.status["cegar"] == "reembed_failed"
    assert st.pending() == [("control", 2)] and not st.finished()
    out = st.record({})
    assert out["extra_iterations"] == 0 and out["control"]["iterations_used"] == 0
    assert out["control"]["status"] == "unsolved"


def test_sa_beta_range_matches_default():
    """Fester beta_range des Basis-QUBOs = Standardverhalten von SA (bitgleiche
    Reads). Die Kontrolle bleibt dadurch exakt wie im ersten Lauf."""
    from dwave.samplers import SimulatedAnnealingSampler
    import numpy as np
    for enc in ("cell", "edge"):
        _, model, _, _, _ = demo(enc)
        beta = K.sa_beta_range(model.bqm)
        sa = SimulatedAnnealingSampler()
        a = sa.sample(model.bqm, num_reads=10, num_sweeps=500, seed=3)
        b = sa.sample(model.bqm, num_reads=10, num_sweeps=500, seed=3, beta_range=beta)
        assert np.array_equal(a.record.sample, b.record.sample), enc


def test_trigger_on_base_data():
    """Ausloeser auf echten Daten des Hauptlaufs: E_lowest == E_best des
    Basis-Records, Zyklen haben var_ids."""
    base = C.BASE_RUN
    if not (base / "manifest.json").exists():
        print("    (uebersprungen: Hauptlauf nicht lokal)")
        return
    man = {r["id"]: r for r in json.load(open(base / "manifest.json", encoding="utf-8"))["instances"]}
    pf = json.load(open(base / "preflight.json", encoding="utf-8"))
    seen = {"sa_cell": 0, "qa_edge": 0}
    for arm in seen:
        enc = arm.split("_")[1]
        for line in open(base / f"runs_{arm}.jsonl", encoding="utf-8"):
            r = json.loads(line)
            if r["status"] != "no_ground_state" or (arm.startswith("qa") and
                                                    r["annealing_time_us"] != 400):
                continue
            p = pf["instances"][r["instance"]]["encodings"][enc]
            spec = {"instance": man[r["instance"]], "encoding": enc, "arm": arm,
                    "run_index": r["run_index"], "annealing_time_us": r["annealing_time_us"],
                    "E_min": p["E_min"], "bqm_sha256": p["bqm_sha256"],
                    "base_run": str(base),
                    "base_iteration": {"raw_file": r["iterations"][0]["raw_file"],
                                       "E_best": r["iterations"][0]["E_best"]}}
            res = K.trigger_job(spec)
            assert "bug" not in res, res
            assert abs(res["lowest_energy_reads"]["E_lowest"] - r["iterations"][0]["E_best"]) <= GS_EPS
            assert res["triggered"] == bool(res["cycles"])
            for c in res["cycles"]:
                assert c["var_ids"] and isinstance(c["var_ids"][0], int)
            seen[arm] += 1
            if seen[arm] >= 5:
                break
    assert all(seen.values()), seen


TESTS = [test_pending_steps, test_lowest_energy_cycles, test_add_cycles_and_statuses,
         test_log_cycle_term, test_all_colors_edge, test_replay_reproduces_state, test_reembed_failure_stops_only_cegar,
         test_sa_beta_range_matches_default, test_trigger_on_base_data]

if __name__ == "__main__":
    failed = 0
    for t in TESTS:
        try:
            t()
            print(f"OK    {t.__name__}")
        except Exception:
            failed += 1
            print(f"FEHLER {t.__name__}")
            traceback.print_exc()
    print(f"\n{len(TESTS) - failed}/{len(TESTS)} Tests bestanden")
    sys.exit(1 if failed else 0)

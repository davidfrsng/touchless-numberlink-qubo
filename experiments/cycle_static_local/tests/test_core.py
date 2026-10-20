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


def make_state(enc, trigger_state, max_iter=C.CEGAR_MAX_ITER):
    inst, model, ref, _, _ = demo(enc)
    spec = {"instance": {"id": "6x5_normal_v1", "unique_solution": True},
            "E_min": model.e_min(ref), "max_iter": max_iter, "arm": f"sa_{enc}"}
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
    assert P(1, 1, N, N) == [("cegar", 2), ("control", 2)]
    # Kontrolle geloest -> nur noch cegar
    assert P(2, 2, N, "solved") == [("cegar", 3)]
    # cegar fertig, Kontrolle hat aufgeholt -> nichts mehr
    assert P(3, 3, "no_cycle", N) == []
    # Abbruch zwischen cegar und Kontrolle -> Kontrolle holt auf
    assert P(3, 2, N, N) == [("control", 3)]
    assert P(3, 2, "no_cycle", N) == [("control", 3)]
    # Kontrolle schon geloest -> kein Aufholen
    assert P(3, 2, "no_cycle", "solved") == []
    # max_iter erreicht
    assert P(10, 10, N, N) == []
    assert P(9, 9, N, N) == [("cegar", 10), ("control", 10)]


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
    for enc in ("cell", "edge"):
        inst, model, ref, valid, cyclic = demo(enc)
        st = make_state(enc, cyclic[0])
        n0 = len(st.penalized)
        assert n0 == len(cyclic[0]["cycles"]) and st.cascades
        # derselbe Zyklus ein zweites Mal -> kein neuer Term
        assert st.add_cycles(cyclic[0]["cycles"]) == []
        # cegar-BQM hat Aux-Variablen mehr, E_min unveraendert (sonst BugAbort)
        assert st.bqm("cegar").num_variables > model.bqm.num_variables
        assert st.bqm("control") is model.bqm
        # Read mit nur bekannten Zyklen: erst noch eine Iteration, beim zweiten
        # Mal in Folge -> no_new_cycle
        hi = higher_energy_cyclic(model, cyclic[0])
        bqm = st.bqm("cegar")
        rec = st.apply("cegar", 2, bqm, sampleset(bqm, [hi]), {}, "x")
        assert rec["status_after"] is None and st.idle_streak() == 1, enc
        assert st.pending() == [("control", 2)]
        # Kontrolle findet die Loesung -> solved; cegar laeuft allein weiter
        rec = st.apply("control", 2, model.bqm,
                       sampleset(model.bqm, [state_sample(model, valid[0])]), {}, "y")
        assert rec["status_after"] == "solved" and st.pending() == [("cegar", 3)]
        rec = st.apply("cegar", 3, bqm, sampleset(bqm, [hi]), {}, "x3")
        assert rec["status_after"] == "no_new_cycle" and st.finished(), enc
        out = st.record({"instance": "6x5_normal_v1"})
        assert out["cegar"]["status"] == "no_new_cycle" and out["control"]["success"]
        assert out["extra_iterations"] == 2 and out["control"]["iterations_used"] == 1
        # ohne Zyklus in den Reads mit der niedrigsten Energie: zweimal -> no_cycle
        st = make_state(enc, cyclic[0])
        bad = dict(state_sample(model, valid[0]))
        v = next(v for v in sorted(model.bqm.variables)    # Terminals sind fixiert
                 if v < model.n_logical and bad.get(v, 0) == 1)
        bad[v] = 0
        bqm = st.bqm("cegar")
        rec = st.apply("cegar", 2, bqm, sampleset(bqm, [bad]), {}, "z")
        assert rec["status_after"] is None, (enc, rec["status_after"])
        st.apply("control", 2, model.bqm, sampleset(model.bqm, [bad]), {}, "z2")
        rec = st.apply("cegar", 3, bqm, sampleset(bqm, [bad]), {}, "z3")
        assert rec["status_after"] == "no_cycle", (enc, rec["status_after"])
        assert st.pending() == [("control", 3)]
        # ein neuer Zyklus setzt die Zaehlung zurueck
        st = make_state(enc, cyclic[0])
        bqm = st.bqm("cegar")
        st.apply("cegar", 2, bqm, sampleset(bqm, [bad]), {}, "a")
        st.apply("control", 2, model.bqm, sampleset(model.bqm, [bad]), {}, "b")
        if len(cyclic) > 1 and {K.cycle_key(c) for c in cyclic[-1]["cycles"]} - st.penalized:
            bqm = st.bqm("cegar")
            rec = st.apply("cegar", 3, bqm,
                           sampleset(bqm, [higher_energy_cyclic(model, cyclic[-1])]), {}, "c")
            assert rec["cycles_added"] and rec["status_after"] is None
            assert st.idle_streak() == 0, enc
        # letzte Iteration -> exhausted, wenn weiter Zyklen da sind
        st = make_state(enc, cyclic[0], max_iter=2)
        other = cyclic[-1]
        bqm = st.bqm("cegar")
        rec = st.apply("cegar", 2, bqm, sampleset(bqm, [higher_energy_cyclic(model, other)]),
                       {}, "w")
        assert rec["status_after"] == "exhausted", (enc, rec["status_after"])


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


def test_reembed_failure_keeps_lockstep():
    enc = "cell"
    _, _, _, _, cyclic = demo(enc)
    st = make_state(enc, cyclic[0])
    st.fail_reembed(2, {"success": False})
    assert st.status["cegar"] == "reembed_failed" and st.finished()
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
         test_replay_reproduces_state, test_reembed_failure_keeps_lockstep,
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

"""Aequivalenztest: alter Thesis-Code vs. neuer final_experiment-Code.

E1 SA: src/sa/cegar_sa.solve_run_cegar_sa (sa_vs_qa) und final_experiment.runner
   bekommen dasselbe QUBO und denselben Seed (alt: seed+it, also seed=41 -> 42).
   Erwartet: identische Energien aller 31 Reads.
E2 QA: qa.sampling.solve_run_penalty (limitations_edge/sa_vs_qa/cell_vs_edge_qa)
   und final_experiment.runner.qa_run auf einem deterministischen Mock-QPU mit
   identischem Embedding, Chain-Strength und Annealing-Zeit.
   Erwartet: identische Energien aller 250 Reads.
E3 E_min/QUBO: alter build_bqm_fixed + theoretical_min_energy vs. neues Model.

Aufruf: python experiments/final_experiment/tests/equivalence_old_vs_new.py
"""
import sys
from functools import partial
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "src"))
import final_experiment  # noqa: E402,F401
from final_experiment import config as C  # noqa: E402
from final_experiment import runner as R  # noqa: E402
from final_experiment.embed import embed_job, init_worker, hardware_graph_record, make_base_sampler  # noqa: E402
from final_experiment.io import atomic_write_json  # noqa: E402
from final_experiment.model import (load_instance, preprocess, Model,  # noqa: E402
                                    instance_id, board_to_grid, solve_sat_quiet, bqm_sha256)

import dimod  # noqa: E402
from dwave.samplers import SimulatedAnnealingSampler  # noqa: E402
from dwave.system.testing import MockDWaveSampler  # noqa: E402
from dwave.embedding.chain_strength import uniform_torque_compensation  # noqa: E402
from qubo import build_bqm_fixed, theoretical_min_energy  # noqa: E402
from cegar_sa import solve_run_cegar_sa  # noqa: E402
from sampling import solve_run_penalty  # noqa: E402

INSTANCES = ["data/5x5/normal/v1.py", "data/6x6/normal/v4.py", "data/7x7/normal/v1.py"]
TMP = ROOT / "results" / "final_experiment_mock" / "_equivalence_test"


def mock_qpu(seed):
    return MockDWaveSampler(topology_type="zephyr", topology_shape=[12, 4],
                            parameter_warnings=False,
                            substitute_sampler=SimulatedAnnealingSampler(),
                            substitute_kwargs={"num_sweeps": 200, "seed": seed})


def spec_for(rel, enc, arm, e_min, bqm_hash, t=None):
    inst = load_instance(rel)
    ref = solve_sat_quiet(inst)[0]
    rec = {"id": instance_id(rel), "path": rel, "unique_solution": True,
           "reference_solution": board_to_grid(ref, inst)}
    return {"instance": rec, "encoding": enc, "arm": arm, "run_index": 0,
            "annealing_time_us": t, "E_min": e_min, "bqm_sha256": bqm_hash,
            "max_iter": 1, "run_dir": TMP}


def sorted_energies(bqm, ss):
    e = bqm.energies(ss)
    return sorted(float(x) for x, n in zip(e, ss.record.num_occurrences) for _ in range(n))


def main():
    ok_all = True
    hw = hardware_graph_record(make_base_sampler(True), True)
    atomic_write_json(TMP / "hw.json", hw)
    init_worker(str(TMP / "hw.json"))
    edgelist = [tuple(e) for e in hw["edgelist"]]
    for rel in INSTANCES:
        inst = load_instance(rel)
        allowed = preprocess(inst)[0]
        ref = solve_sat_quiet(inst)[0]
        for enc in C.ENCODINGS:
            p = C.PARAMS[enc]
            # E3: QUBO + E_min alt vs. neu
            old_bqm = build_bqm_fixed(inst, encoding=enc, A=p["A"], B=p["B"], M=p["M"],
                                      allowed=allowed)
            m = Model(inst, enc, allowed)
            e3 = (bqm_sha256(old_bqm) == bqm_sha256(m.bqm)
                  and theoretical_min_energy(old_bqm, inst, enc, ref, allowed) == m.e_min(ref))
            e_min = m.e_min(ref)

            # E1: SA alt (seed 41 -> intern 42) vs. neu (Run 0 -> Seed 42)
            old = solve_run_cegar_sa(inst, enc, p["A"], p["B"], p["M"], allowed,
                                     C.SA_NUM_READS, C.SA_NUM_SWEEPS, 41,
                                     C.cycle_penalty(enc), 1)
            old_e = sorted(e for e, n in zip(old["first_iter_energies"],
                                             old["first_iter_occurrences"]) for _ in range(n))
            new_rec = R.sa_job(spec_for(rel, enc, f"sa_{enc}", e_min, bqm_sha256(m.bqm)))
            import gzip, json
            raw = json.load(gzip.open(TMP / new_rec["iterations"][0]["raw_file"], "rt"))
            new_e = sorted_energies(m.bqm, dimod.SampleSet.from_serializable(raw))
            e1 = old_e == new_e

            # E2: QA alt vs. neu auf deterministischem Mock-QPU
            emb_res = embed_job(({"id": instance_id(rel), "path": rel}, enc))
            emb = {int(v): c for v, c in emb_res["embedding"].items()}
            t = 200
            sk = {"num_reads": C.QA_NUM_READS, "annealing_time": t,
                  "chain_strength": partial(uniform_torque_compensation,
                                            prefactor=p["cs_prefactor"])}
            old_q = solve_run_penalty(inst, enc, p["A"], p["B"], p["M"], allowed,
                                      mock_qpu(7), emb, sk, C.cycle_penalty(enc), 1, 0)
            old_qe = sorted(e for e, n in zip(old_q["first_iter_energies"],
                                              old_q["first_iter_occurrences"]) for _ in range(n))
            new_q = R.qa_run(spec_for(rel, enc, f"qa_{enc}", e_min, bqm_sha256(m.bqm), t),
                             mock_qpu(7), emb, emb_res["seed"], edgelist,
                             {"solver_id": "mock", "graph_id": "mock"}, lambda us: None, print)
            raw = json.load(gzip.open(TMP / new_q["iterations"][0]["raw_file"], "rt"))
            new_qe = sorted_energies(m.bqm, dimod.SampleSet.from_serializable(raw))
            e2 = old_qe == new_qe
            ok = e1 and e2 and e3
            ok_all &= ok
            print(f"{instance_id(rel):>14} {enc}:  E1 SA {'gleich' if e1 else 'VERSCHIEDEN'} "
                  f"({len(new_e)} Reads, min {new_e[0]:.0f})  |  E2 QA "
                  f"{'gleich' if e2 else 'VERSCHIEDEN'} ({len(new_qe)} Reads, min {new_qe[0]:.0f})"
                  f"  |  E3 QUBO+E_min {'gleich' if e3 else 'VERSCHIEDEN'}")
    print("\nERGEBNIS:", "alt == neu in allen Faellen" if ok_all else "ABWEICHUNG GEFUNDEN")
    return 0 if ok_all else 1


if __name__ == "__main__":
    sys.exit(main())

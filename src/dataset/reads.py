"""Rohdaten einer (Instanz, Arm) -> reads, reads_samples, sample_variables und
die aus den Reads abgeleiteten Spalten von iterations.

Jede Zeile einer Rohdatei (dimod-SampleSet) ist genau ein Read (SA und QA mit
answer_mode raw: num_occurrences = 1); es wird nichts zusammengefasst. Beim
Lesen wird jede Iteration gegen ihren Record geprueft (Anzahl Reads,
Energie-Statistik, E_best, Reads bei E_min, geloest, Chain-Breaks,
beta_range, Basis-Energien); jede Abweichung ist ein DataError.
"""
import gzip
import json

import dimod
import numpy as np

from final_experiment.model import Model, grid_to_board, load_instance, preprocess
from qubo.violations import ReadChecker

from . import config as C
from .records import DataError

VIOL = ("class", "coverage", "coverage_empty", "coverage_multi", "degree", "n_cycles",
        "cycle_lengths", "disconnected_cells", "correct_cells", "hamming", "edge_degree",
        "edge_cycles")
TOL = 1e-6


def load_sampleset(path):
    with gzip.open(path, "rt", encoding="utf-8") as f:
        return dimod.SampleSet.from_serializable(json.load(f))


def setup(inst_rec, enc):
    inst = load_instance(inst_rec["path"])
    model = Model(inst, enc, preprocess(inst)[0])
    return inst, model, grid_to_board(inst_rec["reference_solution"])


def _close(a, b, what, where):
    if a is None or b is None or abs(float(a) - float(b)) > TOL * max(1.0, abs(float(b))):
        raise DataError(f"{where}: {what} Rohdaten {a!r} != Record {b!r}")


def check_iteration(it, energy, base, occ, cls, cbf, info, e_min, eps):
    """Record der Iteration gegen die Rohdaten."""
    where = f"{it['raw_file']}"
    if int(occ.sum()) != it["num_reads"]:
        raise DataError(f"{where}: {occ.sum()} Reads != num_reads {it['num_reads']}")
    ex = np.repeat(energy, occ)
    for k, v in (("min", ex.min()), ("mean", ex.mean()), ("median", np.median(ex)),
                 ("max", ex.max()), ("std", ex.std())):
        _close(v, it[f"energies_{k}"], f"energies_{k}", where)
    _close(energy.min(), it["E_best"], "E_best", where)
    if energy.min() < e_min - eps or base.min() < e_min - eps:
        raise DataError(f"{where}: Energie unter E_min")
    at_min = energy <= e_min + eps
    if int(occ[at_min].sum()) != it["n_reads_at_E_min"]:
        raise DataError(f"{where}: Reads bei E_min {occ[at_min].sum()} != {it['n_reads_at_E_min']}")
    valid = int(occ[at_min & (cls == "solution")].sum())
    if valid != it["reads_at_E_min_by_class_valid"]:
        raise DataError(f"{where}: Loesungs-Reads bei E_min {valid} != Record "
                        f"{it['reads_at_E_min_by_class_valid']}")
    if (valid > 0) != (it["n_valid_ground_states"] > 0):
        raise DataError(f"{where}: geloest passt nicht")
    if it["branch"] == C.BASE and not np.allclose(energy, base, atol=TOL):
        raise DataError(f"{where}: Basis-Iteration mit Energie != Basis-QUBO")
    chk = it.get("_check") or {}
    if "base_energies_min" in chk:
        _close(base.min(), chk["base_energies_min"], "base_energies.min", where)
        _close(float((base * occ).sum() / occ.sum()), chk["base_energies_mean"],
               "base_energies.mean", where)
    if it["solver"] == "QA":
        if cbf is None:
            raise DataError(f"{where}: QA ohne chain_break_fraction")
        _close(cbf.mean(), it["chain_break_fraction_mean"], "chain_break_fraction_mean", where)
        _close(cbf.max(), it["chain_break_fraction_max"], "chain_break_fraction_max", where)
    elif it.get("beta_range") is not None:
        br = info.get("beta_range")
        if br is None or len(br) != 2 or any(abs(a - b) > 1e-12 for a, b in zip(br, it["beta_range"])):
            raise DataError(f"{where}: beta_range Rohdaten {br} != Record {it['beta_range']}")


def process_group(job):
    """job = {"instance": Manifest-Record, "encoding", "e_min", "eps",
              "iterations": [Iterationszeilen (Schluessel, Record-Werte)]}
    -> {"derived": {iteration_uid: Spalten}, "parts": [(iteration_uid, Spalten-Arrays)]}"""
    inst, model, ref = setup(job["instance"], job["encoding"])
    checker = ReadChecker(inst, job["encoding"], ref, model.var_of)
    bvars = list(model.bqm.variables)
    derived, parts = {}, []
    for it in job["iterations"]:
        ss = load_sampleset(C.RESULTS / it["raw_file"])
        order = [int(v) for v in ss.variables]
        pos = {v: j for j, v in enumerate(order)}
        S = np.asarray(ss.record.sample)
        if S.size and not np.isin(S, (0, 1)).all():
            raise DataError(f"{it['raw_file']}: Sample nicht binaer")
        if any(v not in pos for v in bvars):
            raise DataError(f"{it['raw_file']}: Variable des Basis-QUBOs fehlt im Sample")
        energy = np.asarray(ss.record.energy, dtype=float)
        occ = np.asarray(ss.record.num_occurrences, dtype=np.int64)
        base = np.asarray(model.bqm.energies((S[:, [pos[v] for v in bvars]], bvars)), dtype=float)
        names = ss.record.dtype.names
        cbf = (np.asarray(ss.record.chain_break_fraction, dtype=float)
               if "chain_break_fraction" in names else None)
        res = [checker.check(dict(zip(order, row))) for row in S.tolist()]
        cols = {k: [r[k] for r in res] for k in VIOL}
        cls = np.asarray(cols["class"])
        info = dict(ss.info)
        check_iteration(it, energy, base, occ, cls, cbf, info, job["e_min"], job["eps"])
        b = int(np.argmin(energy))
        d = {"n_rows": len(occ), "n_variables": len(order),
             "base_energy_min": float(base.min()),
             "base_energy_mean": float((base * occ).sum() / occ.sum()),
             "best_energy": float(energy[b]), "best_read": b,
             **{f"best_{k}": res[b][k] for k in VIOL},
             "solved": bool(it["n_valid_ground_states"] > 0)}
        if it["solver"] == "SA":
            d["beta_range"] = [float(x) for x in info["beta_range"]]
            d["beta_schedule_type"] = info.get("beta_schedule_type")
            d["sampler_timing"] = info.get("timing")
        derived[it["iteration_uid"]] = d
        packed = np.packbits(S.astype(np.uint8), axis=1)
        parts.append((it["iteration_uid"], {
            "energy": energy, "base_energy": base, "num_occurrences": occ,
            "chain_break_fraction": cbf, "viol": cols,
            "samples": [row.tobytes() for row in packed], "variables": order}))
    return {"derived": derived, "parts": parts}

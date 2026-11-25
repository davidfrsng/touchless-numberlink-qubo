"""Energy landscape of the CEGAR QUBOs: removed trap vs. more rugged landscape.

Checks the sentence of Sec. 6.5 (not as a result of the paper, as a check):

  "Presumably, each cycle term trades a removed trap for a more rugged energy landscape,
   which pays off for the few short terms of the cell encoding but not for the many long
   terms of the edge encoding."

For every triggered SA cycle run of the joined dataset (CEGAR-C, CEGAR-L, CEGAR-LA), the
QUBOs of the CEGAR branch are rebuilt exactly as in the run (base QUBO + the recorded cycle
terms, `cycle_static_local.core.RunState`, E_min checked) and compared with the base QUBO
of the control:

  A  existing data: reads of the CEGAR vs. control branch per iteration (no new sampling)
  B  trap: the lowest-energy read of iteration 1 with a genuine cycle (the state that
     triggered CEGAR) - is it still a 1-flip local minimum after the first cycle terms, and
     where does a steepest descent from it end?
  C  ruggedness, base QUBO vs. final CEGAR QUBO of the run: (i) funnel - how often a steepest
     descent from the solution with k random logical flips returns to the solution, (ii)
     random-walk autocorrelation length per variable, (iii) steepest descents from random
     states.

Usage (repository root; needs results/dataset):
  python experiments/cegar_landscape/run.py --workers=12                # compute + analyze
  python experiments/cegar_landscape/run.py --phase=analyze --run=<ts>  # analyze again
  python experiments/cegar_landscape/run.py --workers=4 --max_runs=5    # small test
Output: results/cegar_landscape/<timestamp>/ (see README.md).
"""
import argparse
import gzip
import hashlib
import json
import subprocess
import sys
import time
import zlib
from datetime import datetime, timezone
from multiprocessing import Pool
from pathlib import Path

import numpy as np
import pandas as pd
import scipy.sparse as sp
from scipy import stats

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
from cycle_static_local.core import RunState  # noqa: E402
from final_experiment.config import GS_EPS, cycle_penalty  # noqa: E402
from final_experiment.model import (Model, extend_cascades, grid_to_board,  # noqa: E402
                                    load_instance, preprocess, restrict)
from qubo import reconstruct  # noqa: E402
from qubo.cycle_log import log_aux_values  # noqa: E402
from qubo.cycles import find_genuine_cycles  # noqa: E402

DS = ROOT / "results" / "dataset"
OUT_ROOT = ROOT / "results" / "cegar_landscape"
VARIANTS = {"cascade": ("cascade", "found", "CEGAR-C"), "log": ("log", "found", "CEGAR-L"),
            "log_allcolors": ("log", "all", "CEGAR-LA")}
FUNNEL_K = (4, 8, 16)      # random logical flips away from the solution
FUNNEL_N = 200             # descents per k
TRAP_K = (4, 8)            # random logical flips away from the trap state
RANDOM_N = 200             # descents from random states
WALK_STEPS = 4000          # steps per random walk
WALKS = 3
SEED = 0


# ------------------------------------------------------------------ landscape helpers

class Landscape:
    """Binary quadratic energy E(x) = off + h.x + x^T J x (J upper, stored symmetric)."""

    def __init__(self, bqm):
        self.bqm = bqm
        self.vars = list(bqm.variables)
        self.idx = {v: i for i, v in enumerate(self.vars)}
        n = len(self.vars)
        self.h = np.array([bqm.linear[v] for v in self.vars], float)
        rows, cols, vals = [], [], []
        for (u, v), b in bqm.quadratic.items():
            i, j = self.idx[u], self.idx[v]
            rows += [i, j]
            cols += [j, i]
            vals += [b, b]
        self.J = sp.csr_matrix((vals, (rows, cols)), shape=(n, n))
        self.off = bqm.offset

    def vec(self, sample):
        return np.array([sample.get(v, 0) for v in self.vars], dtype=np.int8)

    def energy(self, x):
        x = x.astype(float)
        return float(self.off + self.h @ x + 0.5 * x @ (self.J @ x))

    def energies(self, X):
        X = X.astype(float)
        return self.off + X @ self.h + 0.5 * np.einsum("ij,ij->i", X, (self.J @ X.T).T)

    def flip_deltas(self, x):
        x = x.astype(float)
        return (1 - 2 * x) * (self.h + self.J @ x)

    def is_local_min(self, x):
        return bool(np.all(self.flip_deltas(x) >= -GS_EPS))

    def descend(self, X):
        """Steepest descent (1-flip local minimum) from every row of X."""
        from dwave.samplers import SteepestDescentSolver
        ss = SteepestDescentSolver().sample(self.bqm, initial_states=(np.asarray(X, dtype=np.int8), self.vars))
        order = [self.idx[v] for v in ss.variables]
        out = np.empty_like(np.asarray(X, dtype=np.int8))
        out[:, order] = ss.record.sample
        return out

    def walk_corr_length(self, rng):
        """Autocorrelation length of the energy along random single-flip walks (Weinberger),
        divided by the number of variables (smaller = more rugged)."""
        n = len(self.vars)
        lens = []
        Jc = self.J.tocsc()
        ptr, ind, dat = Jc.indptr, Jc.indices, Jc.data
        for _ in range(WALKS):
            x = rng.integers(0, 2, n).astype(float)
            field = self.h + self.J @ x
            e = self.energy(x)
            es = np.empty(WALK_STEPS)
            for t, i in enumerate(rng.integers(0, n, WALK_STEPS)):
                d = 1 - 2 * x[i]
                e += d * field[i]
                x[i] += d
                a, b = ptr[i], ptr[i + 1]
                field[ind[a:b]] += d * dat[a:b]
                es[t] = e
            r = np.corrcoef(es[:-1], es[1:])[0, 1]
            lens.append(-1 / np.log(r) / n if 0 < r < 1 else np.nan)
        return float(np.nanmean(lens))


def extend(sample, cascades, term):
    """Auxiliary variables of the cycle terms at their optimal values for the given sample."""
    if term == "cascade":
        return extend_cascades(sample, cascades)
    s = dict(sample)
    for var_ids, aux in cascades:
        s.update(zip(aux, log_aux_values([s.get(v, 0) for v in var_ids])))
    return s


def outcome(model, inst, base_ls, x_base, e_min, e_trap):
    """Class of a state on the base QUBO: solution, cycle (genuine cycle) or other."""
    sample = {v: int(b) for v, b in zip(base_ls.vars, x_base)}
    e = base_ls.energy(x_base)
    if e <= e_min + GS_EPS:
        return "solution", e
    board = reconstruct(inst, sample, encoding=model.encoding, allowed=model.allowed)
    cyc = find_genuine_cycles(inst, model.encoding, board=board, sample=sample, var_of=model.var_of)
    return ("cycle" if cyc else "other"), e


# ------------------------------------------------------------------ phase compute

def load_runs(variants, max_runs):
    cr = pd.read_parquet(DS / "cycle_runs.parquet",
                         columns=["run_uid", "cycle_run", "instance", "arm", "cycle_variant", "E_min",
                                  "trigger_triggered", "trigger_cycles", "cegar_success", "control_success",
                                  "cegar_qubo_size_final_variables"])
    cr = cr[cr.trigger_triggered.astype(bool) & cr.cycle_variant.isin(variants)]
    if max_runs:
        cr = cr.groupby(["cycle_variant", "arm"], group_keys=False).head(max_runs)
    it = pd.read_parquet(DS / "iterations.parquet",
                         columns=["iteration_uid", "run_uid", "cycle_run", "branch", "it", "cycles_added"])
    base_uid = it[it.branch == "base"].set_index("run_uid").iteration_uid
    cegar_its = it[it.branch == "cegar"]
    uids = sorted(set(int(base_uid.loc[u]) for u in cr.run_uid))
    reads = pd.read_parquet(DS / "reads.parquet", columns=["iteration_uid", "read", "energy", "n_cycles", "edge_cycles"],
                            filters=[("iteration_uid", "in", uids)])
    samples = pd.read_parquet(DS / "reads_samples.parquet", columns=["iteration_uid", "read", "sample_packed"],
                              filters=[("iteration_uid", "in", uids)]).set_index(["iteration_uid", "read"])
    svars = pd.read_parquet(DS / "sample_variables.parquet", columns=["iteration_uid", "variables"],
                            filters=[("iteration_uid", "in", uids)]).set_index("iteration_uid").variables
    inst = pd.read_parquet(DS / "instances.parquet", columns=["instance", "path", "reference_solution"]).set_index("instance")
    jobs = []
    for r in cr.itertuples():
        u = int(base_uid.loc[r.run_uid])
        rr = reads[reads.iteration_uid == u]
        low = rr[rr.energy <= rr.energy.min() + GS_EPS]
        cyc = low[(low.n_cycles if r.arm.endswith("cell") else low.edge_cycles) > 0].sort_values("read")
        if cyc.empty:
            continue
        rd = int(cyc.read.iloc[0])
        order = [int(v) for v in svars.loc[u]]
        bits = np.unpackbits(np.frombuffer(samples.loc[(u, rd), "sample_packed"], np.uint8))[:len(order)]
        ci = cegar_its[(cegar_its.run_uid == r.run_uid) & (cegar_its.cycle_run == r.cycle_run)].sort_values("it")
        jobs.append(dict(
            variant=r.cycle_variant, arm=r.arm, instance=r.instance, run_uid=int(r.run_uid), cycle_run=r.cycle_run,
            E_min=float(r.E_min), path=inst.loc[r.instance, "path"],
            reference_solution=inst.loc[r.instance, "reference_solution"],
            trigger_cycles=json.loads(r.trigger_cycles),
            later_cycles=[json.loads(c) for c in ci.cycles_added if c and json.loads(c)],
            final_vars=int(r.cegar_qubo_size_final_variables),
            cegar_success=bool(r.cegar_success), control_success=bool(r.control_success),
            trap=dict(zip(order, (int(b) for b in bits)))))
    return jobs


def run_job(j):
    rng = np.random.default_rng([SEED, j["run_uid"], zlib.crc32(j["cycle_run"].encode())])
    term, colors, _ = VARIANTS[j["variant"]]
    enc = j["arm"].split("_")[1]
    inst = load_instance(j["path"])
    model = Model(inst, enc, preprocess(inst)[0])
    ref = grid_to_board(json.loads(j["reference_solution"]) if isinstance(j["reference_solution"], str)
                        else j["reference_solution"])
    spec = {"E_min": j["E_min"], "max_iter": 10, "cycle_term": term, "cycle_colors": colors,
            "instance": {"id": j["instance"], "unique_solution": True}}
    st = RunState(spec, inst, model, ref, {"cycles": j["trigger_cycles"]})
    trig_cascades, bqm_trig = list(st.cascades), st.bqm("cegar")
    for cyc in j["later_cycles"]:
        st.add_cycles(cyc, expand=False)
    bqm_fin = st.bqm("cegar")
    if len(bqm_fin.variables) != j["final_vars"]:
        raise ValueError(f"{j['instance']} {j['cycle_run']}: rebuilt QUBO has {len(bqm_fin.variables)} "
                         f"variables, run had {j['final_vars']}")
    base, trig, fin = Landscape(model.bqm), Landscape(bqm_trig), Landscape(bqm_fin)
    e_min = j["E_min"]
    P = cycle_penalty(enc)

    # B: the trap state
    s_base = restrict(j["trap"], model.bqm)
    x_base = base.vec(s_base)
    s_trig = restrict(extend(s_base, trig_cascades, term), bqm_trig)
    x_trig = trig.vec(s_trig)
    e_trap = base.energy(x_base)
    e_trap_trig = trig.energy(x_trig)
    end_ctrl = base.descend(x_base[None, :])[0]
    end_cegar = trig.descend(x_trig[None, :])[0]
    end_cegar_base = base.vec({v: int(b) for v, b in zip(trig.vars, end_cegar)})
    oc_ctrl, e_ctrl = outcome(model, inst, base, end_ctrl, e_min, e_trap)
    oc_cegar, e_cegar = outcome(model, inst, base, end_cegar_base, e_min, e_trap)
    logical = [i for i, v in enumerate(base.vars) if v < model.n_logical]
    rec = dict(variant=j["variant"], arm=j["arm"], instance=j["instance"], run_uid=j["run_uid"],
               cycle_run=j["cycle_run"], cegar_success=j["cegar_success"], control_success=j["control_success"],
               n_vars_base=len(base.vars), n_vars_trig=len(trig.vars), n_vars_final=len(fin.vars),
               n_terms_trigger=len(trig_cascades), n_terms_final=len(st.cascades),
               trap_E_base=e_trap, trap_lift=e_trap_trig - e_trap, P=P,
               trap_is_local_min_base=base.is_local_min(x_base), trap_is_local_min_cegar=trig.is_local_min(x_trig),
               trap_end_control=oc_ctrl, trap_end_control_E=e_ctrl,
               trap_end_cegar=oc_cegar, trap_end_cegar_E=e_cegar,
               trap_moved_cegar=int(np.abs(end_cegar_base[logical] - x_base[logical]).sum()))

    # B2: basin of the trap - k random logical flips away from the trap, then steepest descent,
    # on the base QUBO and on the QUBO with the trigger terms (same flips for both)
    trap_log = x_base[logical]
    for k in TRAP_K:
        flips = [rng.choice(len(logical), k, replace=False) for _ in range(FUNNEL_N)]
        for name, ls, x0 in (("base", base, x_base), ("cegar", trig, x_trig)):
            X = np.repeat(x0[None, :], FUNNEL_N, axis=0)
            for row, fl in enumerate(flips):
                X[row, [ls.idx[base.vars[logical[f]]] for f in fl]] ^= 1
            Y = ls.descend(X)
            Yb = np.array([base.vec({v: int(b) for v, b in zip(ls.vars, y)}) for y in Y])
            Eb = base.energies(Yb)
            back = np.all(Yb[:, logical] == trap_log, axis=1)
            rec[f"trap_k{k}_return_{name}"] = float(back.mean())
            rec[f"trap_k{k}_lower_{name}"] = float((Eb < e_trap - 1e-6).mean())
            rec[f"trap_k{k}_solution_{name}"] = float((Eb <= e_min + GS_EPS).mean())

    # C (i): funnel from the solution, same logical flips for both QUBOs
    sol_base = base.vec(model.board_sample(ref))
    sol_fin = fin.vec(st.ref_sample())
    assert abs(base.energy(sol_base) - e_min) < 1e-6 and abs(fin.energy(sol_fin) - e_min) < 1e-6
    log_vars = [base.vars[i] for i in logical]
    for k in FUNNEL_K:
        flips = [rng.choice(len(log_vars), k, replace=False) for _ in range(FUNNEL_N)]
        for name, ls, sol in (("base", base, sol_base), ("cegar", fin, sol_fin)):
            X = np.repeat(sol[None, :], FUNNEL_N, axis=0)
            cols = [[ls.idx[log_vars[f]] for f in fl] for fl in flips]
            for row, c in enumerate(cols):
                X[row, c] ^= 1
            E = ls.energies(ls.descend(X))
            rec[f"funnel_k{k}_{name}"] = float((E <= e_min + GS_EPS).mean())

    # C (ii): random-walk autocorrelation length per variable
    rec["corr_len_base"] = base.walk_corr_length(rng)
    rec["corr_len_cegar"] = fin.walk_corr_length(rng)

    # C (iii): descents from random states: base energy of the local minima (ARPD) and distance moved
    for name, ls in (("base", base), ("cegar", fin)):
        X = rng.integers(0, 2, (RANDOM_N, len(ls.vars))).astype(np.int8)
        Y = ls.descend(X)
        Yb = np.array([base.vec({v: int(b) for v, b in zip(ls.vars, y)}) for y in Y])
        arpd = (base.energies(Yb) - e_min) / abs(e_min) * 100
        lg = [ls.idx[v] for v in log_vars]
        rec[f"random_arpd_{name}"] = float(arpd.mean())
        rec[f"random_dist_{name}"] = float(np.abs(Y[:, lg] - X[:, lg]).sum(axis=1).mean())
        rec[f"random_distinct_{name}"] = len({y[lg].tobytes() for y in Y}) / RANDOM_N
    return rec


def phase_compute(out, workers, variants, max_runs):
    jobs = load_runs(variants, max_runs)
    jobs.sort(key=lambda j: -len(j["trap"]))
    print(f"{len(jobs)} triggered runs ({', '.join(variants)})", flush=True)
    t0 = time.time()
    with gzip.open(out / "runs.jsonl.gz", "wt", encoding="utf-8") as f, Pool(workers) as pool:
        for k, rec in enumerate(pool.imap_unordered(run_job, jobs), 1):
            f.write(json.dumps(rec, default=float) + "\n")
            if k % 100 == 0 or k == len(jobs):
                print(f"  {k}/{len(jobs)} runs, {time.time() - t0:.0f} s", flush=True)


# ------------------------------------------------------------------ phase analyze

def existing_data(variants):
    """A: per iteration, CEGAR vs. control on the recorded reads (no new sampling)."""
    it = pd.read_parquet(DS / "iterations.parquet",
                         columns=["run_uid", "cycle_run", "instance", "arm", "branch", "it", "cycle_variant",
                                  "base_energy_mean", "p_gs", "lowest_energy_reads_n_distinct_reads", "cycles_added"])
    cr = pd.read_parquet(DS / "cycle_runs.parquet", columns=["run_uid", "cycle_run", "E_min", "trigger_triggered"])
    it = it.merge(cr, on=["run_uid", "cycle_run"])
    it = it[it.trigger_triggered.astype(bool) & it.cycle_variant.isin(variants) & it.branch.isin(["cegar", "control"])]
    it["arpd_mean_read"] = (it.base_energy_mean - it.E_min) / it.E_min.abs() * 100
    it["new_cycle_terms"] = [len(json.loads(c)) if c else 0 for c in it.cycles_added]
    curves = it.groupby(["cycle_variant", "arm", "branch", "it"])[
        ["arpd_mean_read", "p_gs", "lowest_energy_reads_n_distinct_reads", "new_cycle_terms"]].mean().reset_index()
    rows = []
    last = it[it.it == it.it.max()]
    for (v, arm), g in last.groupby(["cycle_variant", "arm"]):
        p = g.groupby(["instance", "branch"])[["arpd_mean_read", "lowest_energy_reads_n_distinct_reads"]].mean().unstack()
        for m in ("arpd_mean_read", "lowest_energy_reads_n_distinct_reads"):
            c, k = p[(m, "cegar")], p[(m, "control")]
            rows.append(dict(variant=v, arm=arm, metric=m, cegar=c.mean(), control=k.mean(),
                             p_two_sided=stats.wilcoxon(c, k).pvalue if np.any(c - k) else np.nan, instances=len(p)))
    terms = it[it.branch == "cegar"].groupby(["cycle_variant", "arm", "run_uid", "cycle_run"]).new_cycle_terms.sum()
    return curves, pd.DataFrame(rows), terms.groupby(level=[0, 1]).mean().rename("terms_after_trigger")


def per_instance(R, cols):
    return R.groupby(["variant", "arm", "instance"])[cols].mean().reset_index()


def analyze(out, variants):
    R = pd.DataFrame([json.loads(l) for l in gzip.open(out / "runs.jsonl.gz", "rt", encoding="utf-8")])
    curves, A_tests, terms = existing_data(variants)
    curves.to_csv(out / "A_iteration_curves.csv", index=False)
    A_tests.to_csv(out / "A_last_iteration_tests.csv", index=False)

    # B: trap
    B = R.groupby(["variant", "arm"]).agg(
        runs=("run_uid", "size"),
        trap_lift_over_P=("trap_lift", lambda s: float((s / R.loc[s.index, "P"]).mean())),
        trap_local_min_base=("trap_is_local_min_base", "mean"),
        trap_local_min_cegar=("trap_is_local_min_cegar", "mean"),
        ctrl_end_solution=("trap_end_control", lambda s: (s == "solution").mean()),
        ctrl_end_cycle=("trap_end_control", lambda s: (s == "cycle").mean()),
        cegar_end_solution=("trap_end_cegar", lambda s: (s == "solution").mean()),
        cegar_end_cycle=("trap_end_cegar", lambda s: (s == "cycle").mean()),
        cegar_end_other=("trap_end_cegar", lambda s: (s == "other").mean()),
        cegar_end_lower_than_trap=("trap_end_cegar_E", lambda s: float((s < R.loc[s.index, "trap_E_base"] - 1e-6).mean())),
        cegar_moved_vars=("trap_moved_cegar", "mean"))
    B.to_csv(out / "B_trap.csv")
    bcols = [f"trap_k{k}_{m}_{b}" for k in TRAP_K for m in ("return", "lower", "solution") for b in ("base", "cegar")]
    IB = per_instance(R, bcols)
    rows = []
    for (v, arm), g in IB.groupby(["variant", "arm"]):
        row = dict(variant=v, arm=arm, instances=len(g))
        for k in TRAP_K:
            for m in ("return", "lower", "solution"):
                b, c = g[f"trap_k{k}_{m}_base"], g[f"trap_k{k}_{m}_cegar"]
                row[f"k{k}_{m}_base"], row[f"k{k}_{m}_cegar"] = b.mean(), c.mean()
                row[f"k{k}_{m}_p"] = stats.wilcoxon(c, b).pvalue if np.any(c - b) else np.nan
        rows.append(row)
    B2 = pd.DataFrame(rows)
    B2.to_csv(out / "B2_trap_basin.csv", index=False)

    # C: ruggedness, paired per instance (base vs. final CEGAR QUBO)
    ccols = [f"funnel_k{k}_{b}" for k in FUNNEL_K for b in ("base", "cegar")] + \
            ["corr_len_base", "corr_len_cegar", "random_arpd_base", "random_arpd_cegar",
             "random_dist_base", "random_dist_cegar", "random_distinct_base", "random_distinct_cegar",
             "n_vars_base", "n_vars_final", "n_terms_final"]
    I = per_instance(R, ccols)
    rows = []
    for (v, arm), g in I.groupby(["variant", "arm"]):
        row = dict(variant=v, arm=arm, instances=len(g), qubo_growth=(g.n_vars_final / g.n_vars_base).mean(),
                   cycle_terms=g.n_terms_final.mean())
        for m in [f"funnel_k{k}" for k in FUNNEL_K] + ["corr_len", "random_arpd", "random_dist", "random_distinct"]:
            b, c = g[f"{m}_base"], g[f"{m}_cegar"]
            row[f"{m}_base"], row[f"{m}_cegar"] = b.mean(), c.mean()
            row[f"{m}_p"] = stats.wilcoxon(c, b).pvalue if np.any(c - b) else np.nan
        rows.append(row)
    C = pd.DataFrame(rows)
    C.to_csv(out / "C_ruggedness.csv", index=False)
    I.to_csv(out / "C_per_instance.csv", index=False)

    # cell vs. edge: is the ruggedness cost larger for edge? (CEGAR-C and CEGAR-L, per instance)
    cmp_rows = []
    for v in ("cascade", "log"):
        g = I[I.variant == v]
        cell, edge = g[g.arm == "sa_cell"], g[g.arm == "sa_edge"]
        if cell.empty or edge.empty:
            continue
        for m, label in (("funnel_k8", "funnel drop k=8 (base - cegar)"),
                         ("corr_len", "corr. length drop (base - cegar)")):
            dc, de = cell[f"{m}_base"] - cell[f"{m}_cegar"], edge[f"{m}_base"] - edge[f"{m}_cegar"]
            cmp_rows.append(dict(variant=v, metric=label, cell=dc.mean(), edge=de.mean(),
                                 p_edge_greater=stats.mannwhitneyu(de, dc, alternative="greater").pvalue))
    CMP = pd.DataFrame(cmp_rows)
    CMP.to_csv(out / "C_cell_vs_edge.csv", index=False)

    verdict = make_verdict(B, B2, C, CMP)
    plots(curves, B, C, I, out)
    write_report(out, A_tests, terms, B, B2, C, CMP, verdict)


def make_verdict(B, B2, C, CMP):
    """Explicit criteria, fixed before the run (README.md)."""
    rows = []
    for (v, arm), b in B.iterrows():
        c = C[(C.variant == v) & (C.arm == arm)].iloc[0]
        b2 = B2[(B2.variant == v) & (B2.arm == arm)].iloc[0]
        rows.append({
            "variant": v, "arm": arm,
            "V0 trap lifted by at least P in every run": bool(b.trap_lift_over_P >= 1 - 1e-9),
            "V1a trap no longer a 1-flip local minimum in >= 90 % of runs (strict removal)": b.trap_local_min_cegar <= 0.10,
            "V1 trap basin weakened: descents after 8 random flips return to the trap less often (p < 0.01)":
                (b2.k8_return_cegar < b2.k8_return_base) and b2.k8_return_p < 0.01,
            "V2 more rugged: funnel (k=8) lower with the cycle terms (p < 0.01)":
                (c.funnel_k8_cegar < c.funnel_k8_base) and c.funnel_k8_p < 0.01,
            "V2b more rugged: autocorrelation length per variable shorter (p < 0.01)":
                (c.corr_len_cegar < c.corr_len_base) and c.corr_len_p < 0.01})
    V = pd.DataFrame(rows).set_index(["variant", "arm"])
    for _, r in CMP.iterrows():
        V.loc[(r.variant, "sa_edge"), f"V3 {r.metric}: larger for edge than cell (p < 0.05)"] = r.p_edge_greater < 0.05
    return V


def plots(curves, B, C, I, out):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    col = {"sa_cell": "#1f77b4", "sa_edge": "#ff7f0e"}
    # A: ARPD of the mean read over the iterations
    fig, axs = plt.subplots(1, 3, figsize=(15, 4.2), sharey=True)
    for ax, v in zip(axs, VARIANTS):
        for arm in ("sa_cell", "sa_edge"):
            for br, ls in (("cegar", "-"), ("control", "--")):
                d = curves[(curves.cycle_variant == v) & (curves.arm == arm) & (curves.branch == br)]
                if not d.empty:
                    ax.plot(d.it, d.arpd_mean_read, ls, marker="o", ms=3, color=col[arm], label=f"{arm} {br}")
        ax.set_title(VARIANTS[v][2])
        ax.set_xlabel("iteration")
        ax.grid(alpha=0.3)
    axs[0].set_ylabel("ARPD of the mean read on the base QUBO [%]")
    axs[0].legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(out / "1_existing_data_arpd_mean_read.png", dpi=150)
    plt.close(fig)
    # B: where the descent from the trap ends
    fig, ax = plt.subplots(figsize=(10, 4.2))
    labels, bottoms = [], None
    data = []
    for (v, arm), b in B.iterrows():
        for who in ("ctrl", "cegar"):
            labels.append(f"{VARIANTS[v][2]} {arm.split('_')[1]}\n{'control' if who == 'ctrl' else 'CEGAR'}")
            sol, cyc = b[f"{who}_end_solution"], b[f"{who}_end_cycle"]
            data.append((sol, cyc, 1 - sol - cyc))
    data = np.array(data)
    x = np.arange(len(labels))
    ax.bar(x, data[:, 0], color="#2ca02c", label="solution")
    ax.bar(x, data[:, 1], bottom=data[:, 0], color="#d62728", label="genuine cycle")
    ax.bar(x, data[:, 2], bottom=data[:, 0] + data[:, 1], color="#bbbbbb", label="other violation")
    ax.set_xticks(x)
    ax.set_xticklabels(labels, fontsize=7)
    ax.set_ylabel("fraction of runs")
    ax.set_title("Steepest descent from the trap state (iteration 1): base QUBO vs. QUBO with the first cycle terms")
    ax.legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(out / "2_trap_descent.png", dpi=150)
    plt.close(fig)
    # C: funnel return rate vs. k
    fig, axs = plt.subplots(1, 3, figsize=(15, 4.2), sharey=True)
    for ax, v in zip(axs, VARIANTS):
        for arm in ("sa_cell", "sa_edge"):
            c = C[(C.variant == v) & (C.arm == arm)]
            if c.empty:
                continue
            c = c.iloc[0]
            ax.plot(FUNNEL_K, [c[f"funnel_k{k}_base"] for k in FUNNEL_K], "--o", color=col[arm], label=f"{arm} base")
            ax.plot(FUNNEL_K, [c[f"funnel_k{k}_cegar"] for k in FUNNEL_K], "-s", color=col[arm], label=f"{arm} CEGAR")
        ax.set_title(VARIANTS[v][2])
        ax.set_xlabel("random logical flips k away from the solution")
        ax.grid(alpha=0.3)
    axs[0].set_ylabel("descents returning to the solution")
    axs[0].legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(out / "3_funnel.png", dpi=150)
    plt.close(fig)
    # C: per instance correlation length
    fig, ax = plt.subplots(figsize=(6, 5))
    for arm in ("sa_cell", "sa_edge"):
        g = I[(I.variant == "cascade") & (I.arm == arm)]
        ax.scatter(g.corr_len_base, g.corr_len_cegar, s=14, color=col[arm], alpha=0.7, label=f"CEGAR-C {arm}")
    lim = [I[["corr_len_base", "corr_len_cegar"]].min().min(), I[["corr_len_base", "corr_len_cegar"]].max().max()]
    ax.plot(lim, lim, "k--", lw=1)
    ax.set_xlabel("autocorrelation length / n, base QUBO")
    ax.set_ylabel("autocorrelation length / n, final CEGAR QUBO")
    ax.set_title("Below the diagonal = more rugged with the cycle terms")
    ax.legend(fontsize=8)
    ax.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(out / "4_correlation_length.png", dpi=150)
    plt.close(fig)


def md(df):
    try:
        return df.to_markdown(floatfmt=".3g")
    except ImportError:
        return "```\n" + df.to_string(float_format=lambda v: f"{v:.3g}") + "\n```"


def write_report(out, A_tests, terms, B, B2, C, CMP, V):
    lines = ["# Energy landscape of the CEGAR QUBOs", "",
             "> Presumably, each cycle term trades a removed trap for a more rugged energy landscape, which "
             "pays off for the few short terms of the cell encoding but not for the many long terms of the "
             "edge encoding.", "",
             "## Verdict (criteria fixed in README.md before the run)", "", md(V.T), "",
             "## A Existing data (last iteration, per instance, two-sided Wilcoxon)", "", md(A_tests), "",
             "Mean number of cycle terms added after the trigger per run:", "", md(terms.to_frame()), "",
             "## B Trap state (lowest-energy read of iteration 1 with a genuine cycle)", "",
             "`trap_lift_over_P` = energy increase of the trap by the first cycle terms in units of P; "
             "`*_end_*` = class of the 1-flip local minimum reached by steepest descent from the trap "
             "(control: base QUBO; CEGAR: QUBO with the trigger terms).", "", md(B.T), "",
             "### B2 Basin of the trap (k random logical flips from the trap, then steepest descent; "
             "means over instances, paired Wilcoxon)", "",
             "`return` = back in the trap state, `lower` = below the base energy of the trap, `solution` = at E_min.",
             "", md(B2.set_index(["variant", "arm"]).T), "",
             "## C Ruggedness: base QUBO vs. final CEGAR QUBO (means over instances, paired Wilcoxon)", "",
             "`funnel_k*` = fraction of steepest descents from the solution with k random logical flips that "
             "return to the solution; `corr_len` = random-walk autocorrelation length per variable; "
             "`random_*` = descents from random states (ARPD of the local minimum on the base QUBO, logical "
             "variables moved, fraction of distinct minima).", "", md(C.set_index(["variant", "arm"]).T), "",
             "### Cell vs. edge (per instance, Mann-Whitney, one-sided: larger drop for edge)", "", md(CMP), "",
             "## Files", "", *[f"- `{p.name}`" for p in sorted(out.iterdir()) if p.is_file()]]
    (out / "report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines[:60]), flush=True)


def git_info():
    def run(*a):
        try:
            return subprocess.run(["git", *a], cwd=ROOT, capture_output=True, text=True, timeout=30).stdout.strip()
        except Exception:
            return None
    return {"commit": run("rev-parse", "HEAD"),
            "dirty_files": [l for l in (run("status", "--porcelain") or "").splitlines() if "results/" not in l]}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--phase", choices=["all", "compute", "analyze"], default="all")
    ap.add_argument("--run")
    ap.add_argument("--workers", type=int, default=1)
    ap.add_argument("--variants", default=",".join(VARIANTS))
    ap.add_argument("--max_runs", type=int, default=0, help="per variant and arm (test)")
    a = ap.parse_args()
    variants = a.variants.split(",")
    out = OUT_ROOT / (a.run or datetime.now().strftime("%Y-%m-%d_%H-%M-%S"))
    out.mkdir(parents=True, exist_ok=True)
    print(f"Run directory: {out}", flush=True)
    if a.phase in ("all", "compute"):
        (out / "config.json").write_text(json.dumps({
            "created": datetime.now(timezone.utc).isoformat(timespec="seconds"), "code": git_info(),
            "run_py_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
            "dataset_manifest_sha256": hashlib.sha256((DS / "dataset_manifest.json").read_bytes()).hexdigest(),
            "variants": variants, "max_runs": a.max_runs, "funnel_k": FUNNEL_K, "funnel_n": FUNNEL_N,
            "random_n": RANDOM_N, "walk_steps": WALK_STEPS, "walks": WALKS, "seed": SEED}, indent=1), encoding="utf-8")
        phase_compute(out, a.workers, variants, a.max_runs)
    if a.phase in ("all", "analyze"):
        analyze(out, variants)
    return 0


if __name__ == "__main__":
    sys.exit(main())

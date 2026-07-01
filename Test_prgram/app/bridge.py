"""Bridge between the web demo and the existing flowfree-qubo `src/` modules.

Reuses (does NOT reimplement) the project's own tools:
  - preprocessing filters      src/heuristics/preprocessing.py
  - QUBO build / stats         src/qubo/
  - SA + CEGAR                 src/sa/cegar_sa.py
  - QA forward sampling        src/qa/sampling.py
  - SAT solver                 src/sat/sat_solver.py
  - solution verifier          experiments/analyses/solution_verifier
  - reference / ground state   src/qubo/ground_state.py
  - metrics                    src/benchmark_stats.py

The central entry point is `solve_events(...)`, a generator that yields the
whole workflow as a stream of dict events (preprocessing -> qubo -> embedding ->
runs -> verify -> solved) so the frontend can show it live.
"""
import sys
import time
import random
import statistics
from functools import partial
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent      # flowfree-qubo/
SRC = ROOT / "src"
for _p in ("sa", "sat", "qa", "heuristics", "qubo", "instance_creator"):
    sys.path.insert(0, str(SRC / _p))
sys.path.insert(0, str(SRC))
sys.path.insert(0, str(ROOT / "experiments" / "analyses" / "solution_verifier"))

try:
    from dotenv import load_dotenv
    load_dotenv(ROOT / ".env")
except Exception:
    pass

import os  # noqa: E402
from sa_solver_easy import load_instance                       # noqa: E402
from qubo import (build_bqm_fixed, qubo_stats,                 # noqa: E402
                  reference_solution, theoretical_min_energy)
from preprocessing import (endpoint_color_filter,              # noqa: E402
                           manhattan_distance_filter,
                           degree_consistency_filter, filter_stats)
from cegar_sa import solve_run_cegar_sa                        # noqa: E402
from solution_verifier import verify                           # noqa: E402
from benchmark_stats import categorize_violations, tts_99      # noqa: E402

GS_EPS = 0.5
SOLVER_NAME = "Advantage2_system1"
EMBEDDING_SEEDS = [42, 0, 1, 7, 13]

# Hard-coded TUNED defaults per encoding (used when the user changes nothing).
TUNED = {
    "edge": {"A": 1.0, "B": 1.0, "M": 0.0, "cs": 1.6, "anneal_us": 200,
             "qa_reads": 250, "sa_reads": 31, "sa_sweeps": 32000,
             "num_runs": 10, "cycle_max_iter": 5},
    "cell": {"A": 2.0, "B": 1.0, "M": 4.0, "cs": 1.2, "anneal_us": 200,
             "qa_reads": 250, "sa_reads": 31, "sa_sweeps": 32000,
             "num_runs": 10, "cycle_max_iter": 5},
}


# Session token entered through the UI (kept in RAM only, never written to disk).
_SESSION_TOKEN = None


def set_session_token(token):
    """Store a user-entered token for this server process only. Returns True if
    the token is accepted (a connection to the QPU can be opened)."""
    global _SESSION_TOKEN
    token = (token or "").strip()
    if not token:
        _SESSION_TOKEN = None
        return False
    # validate by actually opening a sampler (cheap, no QPU sampling)
    try:
        from dwave.system import DWaveSampler
        DWaveSampler(token=token, solver=SOLVER_NAME)
    except Exception as e:
        raise RuntimeError(f"Token rejected: {e}")
    _SESSION_TOKEN = token
    return True


def get_token():
    """Session token (UI) takes precedence over the .env token."""
    if _SESSION_TOKEN:
        return _SESSION_TOKEN
    t = os.environ.get("DWAVE_API_TOKEN")
    return t if (t and t != "PUT_YOUR_TOKEN_HERE") else None


def has_token():
    return bool(get_token())


def merged_settings(encoding, overrides):
    """Tuned defaults for the encoding, overlaid with any user overrides."""
    s = dict(TUNED[encoding])
    for k, v in (overrides or {}).items():
        if v is not None and k in s:
            s[k] = v
    return s


def _sol_to_list(sol):
    return [{"x": x, "y": y, "color": int(c)} for (x, y), c in sol.items()] \
        if sol else []


def ev(stage, **kw):
    d = {"stage": stage}
    d.update(kw)
    return d


# ----------------------------------------------------------------------------
# Embedding (QA only) - classical, reuses minorminer like the experiments
# ----------------------------------------------------------------------------
def _best_embedding(bqm, base):
    import networkx as nx
    from minorminer import find_embedding
    source = nx.Graph()
    source.add_nodes_from(bqm.variables)
    source.add_edges_from(bqm.quadratic.keys())
    best = None
    for seed in EMBEDDING_SEEDS:
        emb = find_embedding(source, base.edgelist, tries=20,
                             chainlength_patience=10, random_seed=seed)
        if not emb or (set(bqm.variables) - set(emb)):
            continue
        lens = [len(v) for v in emb.values()]
        key = (max(lens), statistics.pstdev(lens) if len(lens) > 1 else 0,
               sum(lens))
        if best is None or key < best[0]:
            best = (key, emb, {"physical_qubits": sum(lens),
                               "max_chain_length": max(lens),
                               "mean_chain_length": sum(lens) / len(lens),
                               "num_chains": len(lens)})
    return (None, None) if best is None else (best[1], best[2])


# ----------------------------------------------------------------------------
# Metrics
# ----------------------------------------------------------------------------
def _wilson(k, n, z=1.96):
    if not n:
        return None
    import math
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return [round(max(0.0, c - h), 3), round(min(1.0, c + h), 3)]


def _metrics(runs, best_energy, theo_min, solver, emb_metrics, qubo_stats=None,
             emb_wall=None):
    """Full grouped metric set. ARPD follows the exact paper formula (Mei et al.,
    arXiv:2206.11040): mean OVER THE RUNS of 100*(E_best,i - E_min)/|E_min|."""
    n = len(runs)
    valid = sum(1 for r in runs if r["valid"])
    sr = valid / n if n else 0.0
    energies = [r["energy"] for r in runs] if runs else []
    mean_wall = statistics.mean(r["wall"] for r in runs) if runs else 0.0
    mean_qpu = (sum(r.get("qpu_us", 0) for r in runs) / 1e6 / n) if n else 0.0
    reads_gs = sum(r.get("reads_gs", 0) for r in runs)
    reads_tot = sum(r.get("reads_tot", 0) for r in runs)
    p_gs_read = (reads_gs / reads_tot) if reads_tot else None
    # run-level p_gs: share of runs that reached the ground state
    gs_runs = (sum(1 for r in runs if theo_min is not None
                   and r["energy"] <= theo_min + GS_EPS)) if theo_min is not None else 0
    p_gs_run = gs_runs / n if n else None
    gap = (best_energy - theo_min) if (theo_min is not None and energies) else None
    # ARPD - exact paper formula (mean over runs of run-best deviation)
    arpd = (statistics.mean(100.0 * (e - theo_min) / abs(theo_min)
                            for e in energies)
            if (theo_min not in (None, 0) and energies) else None)
    approx = (best_energy / theo_min) if theo_min not in (None, 0) else None
    # read-mean residual (normalized)
    resid = None
    # aggregate violation categories
    cats = {"coverage": 0, "endpoint": 0, "degree": 0, "cycle": 0}
    for r in runs:
        for k in cats:
            cats[k] += r.get("cats", {}).get(k, 0)
    cats = {k: round(v / n, 2) for k, v in cats.items()} if n else cats

    m = {
        # --- Result ---
        "success_rate": round(sr, 3),
        "success_rate_ci95": _wilson(valid, n),
        "valid_runs": valid, "total_runs": n,
        "p_gs_run_level": round(p_gs_run, 3) if p_gs_run is not None else None,
        "p_gs_read_level": round(p_gs_read, 4) if p_gs_read is not None else None,
        "tts_99_wall_seconds": tts_99(mean_wall, sr),
        "mean_cegar_iterations": round(
            statistics.mean(r.get("cegar", 0) or 0 for r in runs), 2) if runs else None,
        # --- Energy ---
        "best_energy": None if best_energy == float("inf") else best_energy,
        "mean_energy": round(statistics.mean(energies), 2) if energies else None,
        "median_energy": round(statistics.median(energies), 2) if energies else None,
        "std_energy": round(statistics.pstdev(energies), 2) if len(energies) > 1 else 0.0,
        "theoretical_min_energy": theo_min,
        "energy_gap_to_min": gap,
        "approximation_ratio_best": round(approx, 3) if approx is not None else None,
        "arpd_percent": round(arpd, 2) if arpd is not None else None,
        # --- Violations (mean per run) ---
        "mean_violations": round(statistics.mean(r["n_viol"] for r in runs), 2)
        if runs else None,
        "violations_by_category": cats,
        # --- Timing ---
        "mean_wall_seconds": round(mean_wall, 3),
    }
    if qubo_stats:
        m["qubo_variables"] = qubo_stats.get("variables")
        m["qubo_quadratic"] = qubo_stats.get("quadratic")
        m["qubo_aux"] = qubo_stats.get("aux")
        m["qubo_density_percent"] = qubo_stats.get("density")
    if solver == "qa" and emb_metrics:
        m["tts_99_qpu_seconds"] = tts_99(mean_qpu, sr)
        m["physical_qubits"] = emb_metrics["physical_qubits"]
        m["max_chain_length"] = emb_metrics["max_chain_length"]
        m["mean_chain_length"] = round(emb_metrics["mean_chain_length"], 2)
        m["mean_chain_break_percent"] = round(
            statistics.mean(r.get("cbf", 0) for r in runs) * 100, 2)
        m["total_qpu_seconds"] = round(
            sum(r.get("qpu_us", 0) for r in runs) / 1e6, 3)
        m["mean_qpu_seconds"] = round(mean_qpu, 4)
        if emb_wall is not None:
            m["embedding_search_seconds"] = round(emb_wall, 2)
    return m


# ----------------------------------------------------------------------------
# Main workflow generator
# ----------------------------------------------------------------------------
def solve_events(inst_path, solver, encoding="edge", use_filter=True,
                 overrides=None, cycle_mode="penalty", seed=None):
    """Yield the whole solve workflow as dict events.

    cycle_mode="penalty" (default) runs the full CEGAR loop; "none" disables
    cycle handling by sampling only once (cycle_max_iter=1), so cycles are
    accepted and never repaired - matches --cycles=none in the CLI solvers.

    seed: optional base seed for reproducibility. If None (default), a random
    base seed is drawn, so each solve is non-deterministic (shows the stochastic
    nature of SA/QA). Run r uses base_seed + r."""
    s = merged_settings(encoding, overrides)
    A, B, M = s["A"], s["B"], s["M"]
    num_runs = int(s["num_runs"])
    eff_iter = 1 if cycle_mode == "none" else int(s["cycle_max_iter"])
    base_seed = int(seed) if seed is not None else random.randrange(2**31)
    inst = load_instance(str(inst_path))
    size = f"{inst.WIDTH}x{inst.HEIGHT}"
    yield ev("start", solver=solver, encoding=encoding, filter=use_filter,
             size=size, num_colors=inst.NUM_COLORS, settings=s,
             cycle_mode=cycle_mode,
             seed=(int(seed) if seed is not None else None),
             base_seed=base_seed)

    # 1) preprocessing
    allowed = None
    if use_filter:
        allowed = endpoint_color_filter(inst)
        allowed = manhattan_distance_filter(inst, allowed)
        allowed = degree_consistency_filter(inst, allowed)
        fs = filter_stats(inst, allowed)
        yield ev("preprocessing", used=True,
                 vars_before=fs["n_variables_before"],
                 vars_after=fs["n_variables_after"],
                 reduction=round(100 * (1 - fs["n_variables_after"] /
                                        max(fs["n_variables_before"], 1))))
    else:
        yield ev("preprocessing", used=False)

    # SAT path: single classical solve, no QUBO
    if solver == "sat":
        from sat_solver import solve_sat
        t0 = time.time()
        out = solve_sat(inst, allowed)
        sol = out[0] if isinstance(out, tuple) else out
        wall = time.time() - t0
        if not sol:
            yield ev("error", reason="The SAT solver found no solution "
                     "(instance is infeasible).")
            return
        viol = verify(inst, sol)
        yield ev("solved", solver="sat", solution=_sol_to_list(sol),
                 metrics={"valid": len(viol) == 0, "wall_seconds": round(wall, 3),
                          "solver": "SAT (Glucose3 + CEGAR)"})
        return

    # 2) QUBO
    qs = qubo_stats(inst, encoding=encoding, A=A, B=B, M=M, allowed=allowed)
    bqm = build_bqm_fixed(inst, encoding=encoding, A=A, B=B, M=M, allowed=allowed)
    qstats_dict = {"variables": len(bqm.variables), "quadratic": len(bqm.quadratic),
                   "aux": qs["num_aux_variables"],
                   "density": round(qs["qubo_density"] * 100, 1)}
    yield ev("qubo", encoding=encoding, **qstats_dict)

    # 2b) classical ground-state reference (SAT) -> theoretical minimum energy
    ref = reference_solution(inst)
    theo = None
    if ref is not None:
        try:
            theo = theoretical_min_energy(bqm, inst, encoding, ref, allowed)
        except Exception:
            theo = None
    yield ev("reference", found=ref is not None,
             theoretical_min_energy=theo,
             note=("ground-state reference via SAT (Glucose3); the energy a valid "
                   "solution reaches" if ref is not None else
                   "no valid reference (instance may be infeasible)"))

    # 3) embedding (QA only)
    base = emb = emb_metrics = sample_kwargs = None
    emb_wall = None
    if solver == "qa":
        if not has_token():
            yield ev("error", reason="No D-Wave token available for a live QA "
                     "run on this configuration.")
            return
        from dwave.system import DWaveSampler
        from dwave.embedding.chain_strength import uniform_torque_compensation
        from qa.sampling import solve_run_penalty_resilient  # noqa
        base = DWaveSampler(token=get_token(), solver=SOLVER_NAME)
        yield ev("embedding_search")
        _t_emb = time.time()
        emb, emb_metrics = _best_embedding(bqm, base)
        emb_wall = time.time() - _t_emb
        if emb is None:
            yield ev("error", reason="This instance is too large to embed on "
                     "the QPU (no valid embedding found). Use SA or SAT instead.")
            return
        sample_kwargs = {"num_reads": int(s["qa_reads"]),
                         "annealing_time": int(s["anneal_us"]),
                         "chain_strength": partial(uniform_torque_compensation,
                                                   prefactor=float(s["cs"]))}
        yield ev("embedding", physical_qubits=emb_metrics["physical_qubits"],
                 max_chain_length=emb_metrics["max_chain_length"],
                 mean_chain_length=round(emb_metrics["mean_chain_length"], 2))

    # 4) runs
    runs, best_energy, best_sol, best_viol = [], float("inf"), None, []
    best_disp_key = None
    best_raw = None  # raw sample of the displayed run (for edge active edges)
    for r in range(num_runs):
        t0 = time.time()
        if solver == "sa":
            res = solve_run_cegar_sa(inst, encoding, A, B, M, allowed,
                                     int(s["sa_reads"]), int(s["sa_sweeps"]),
                                     base_seed + r, A, eff_iter)
        else:
            from qa.sampling import solve_run_penalty_resilient
            res = solve_run_penalty_resilient(
                inst, encoding, A, B, M, allowed, base, emb, sample_kwargs,
                A, eff_iter, base_seed + r)
        wall = time.time() - t0
        sol = res["solution"]
        viol = verify(inst, sol)
        valid = len(viol) == 0
        cats = categorize_violations(viol)
        fe = res.get("first_iter_energies")
        fo = res.get("first_iter_occurrences")
        reads_tot = sum(fo) if fe else 0
        reads_gs = (sum(n for e, n in zip(fe, fo) if e <= (theo or -1e9) + GS_EPS)
                    if (fe and theo is not None) else 0)
        runs.append({"energy": res["energy"], "valid": valid, "wall": wall,
                     "n_viol": len(viol), "cbf": res.get("cbf_mean", 0),
                     "qpu_us": res.get("qpu_us", 0),
                     "reads_tot": reads_tot, "reads_gs": reads_gs,
                     "cats": cats, "cegar": res.get("cycle_iterations")})
        if res["energy"] < best_energy:
            best_energy = res["energy"]
        # Displayed solution: prefer a VALID run (lowest energy among the valid
        # ones); only if no run is valid show the lowest-energy invalid one. On
        # degenerate encodings (edge) several runs tie on energy but differ in
        # validity, so picking purely by energy could display an invalid sample
        # while the verdict says "solved".
        disp_key = (0 if valid else 1, res["energy"])
        if best_disp_key is None or disp_key < best_disp_key:
            best_disp_key, best_sol, best_viol = disp_key, sol, viol
            best_raw = res.get("sample")
        yield ev("run", index=r + 1, total=num_runs,
                 energy=round(res["energy"], 1), valid=valid,
                 cegar_iter=res.get("cycle_iterations"),
                 violations=cats,
                 qpu_seconds=round(res.get("qpu_us", 0) / 1e6, 3))

    # 5) verify (explicit step) + optional QPU budget
    n_valid = sum(1 for r in runs if r["valid"])
    yield ev("verify", valid_runs=n_valid, total_runs=num_runs,
             note="every run checked against the Flow-Free rules (coverage, "
                  "endpoints, degree, no disconnected cycles)")
    if solver == "qa":
        yield ev("qpu_budget",
                 total_qpu_seconds=round(sum(r.get("qpu_us", 0) for r in runs) / 1e6, 3),
                 mean_qpu_seconds=round(
                     statistics.mean(r.get("qpu_us", 0) for r in runs) / 1e6, 4)
                 if runs else 0.0)

    metrics = _metrics(runs, best_energy, theo, solver, emb_metrics,
                       qubo_stats=qstats_dict, emb_wall=emb_wall)
    # For the edge encoding, send the ACTIVE edge variables of the displayed
    # sample so the frontend draws only real connections. Two same-color cells
    # without an active edge then stay visually disconnected (honest picture of
    # the relaxation). Cell encoding has no edge variables -> edges=None.
    edges = None
    if encoding == "edge" and best_raw is not None:
        from qubo.qubo_edge import enumerate_edge_vars
        var_of = enumerate_edge_vars(inst, allowed)
        W = inst.WIDTH
        edges = [{"x1": a % W, "y1": a // W, "x2": b % W, "y2": b // W,
                  "color": c}
                 for (a, b, c), vid in var_of.items()
                 if best_raw.get(vid, 0) == 1]
    # "solved" reflects the DISPLAYED solution: true only if the shown best
    # solution is itself valid (consistent with the picture). valid_runs is
    # still reported separately in the metrics.
    yield ev("solved", solver=solver, solution=_sol_to_list(best_sol),
             solved=len(best_viol) == 0, metrics=metrics, edges=edges)

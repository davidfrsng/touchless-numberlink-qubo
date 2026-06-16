"""limitations_edge - Wo ist die Wand? Embeddbarkeit + QA-Loesbarkeit (edge).

Drei Phasen, alles fuer das EDGE-Encoding, getuntes Modell:

  PHASE 1 - Embeddbarkeits-Frontier (alle Instanzen, 0 QPU):
    Jede data/<WxH>/normal/v*.py wird (edge-Preprocessing -> edge-QUBO) mit dem
    BESTEN aus 5 Seeds auf die ECHTE QPU-Topologie (Advantage2/Zephyr) einzubetten
    versucht (find_embedding, hartes Timeout/Seed). Pro Instanz: embeddbar ja/nein,
    max_chain, phys. Qubits, mean/std-chain, BQM-Groesse, Gitter, Farben, theo_min.

  PHASE 2 - QA auf alle EMBEDDBAREN (QPU):
    Genau die QA-Pipeline wie cell_vs_edge_qa (forward QA, CEGAR, getuntes
    edge-Modell, 10 Runs), das in Phase 1 gefundene Embedding wird wiederverwendet.
    Volles Metrik-Set + Wilson-CI (Erfolg, p_gs run-level) + Bootstrap-CI
    (TTS_99, mittlere Energie/Wall/QPU, p_gs read-level) + ALLE Roh-Run-Daten
    (inkl. read-level Energieverteilung).

  PHASE 3 - Future Work: Konnektivitaet (Multi-Topologie-Re-Embedding, 0 QPU):
    Eine ueber die Groesse gespreizte Instanz-Auswahl wird OFFLINE auf Host-Graphen
    STEIGENDER Konnektivitaet eingebettet (Chimera Grad~6 -> Pegasus ~15 ->
    Zephyr ~20). max_chain + Embeddbarkeit je Host -> zeigt, dass nicht die
    Qubit-ZAHL, sondern die KONNEKTIVITAET die loesbare Instanzgroesse begrenzt.
    Analytischer Anker (vollvernetzt, Grad=N-1 -> max_chain=1) in der Auswertung.

Auswertung (src/limitations_edge/analyze.py) bestimmt die 4 Rekord-Instanzen
(groesstes Gitter / groesste max_chain / meiste Qubits noch GELOEST + groesste
embeddbare) und jeweils den "geht-nicht-mehr"-Nachbarn. Plots: visualize.py.

Aufruf:
  python run.py [--num_runs=N] [--no-filter] [--emb_timeout=30] [--emb_seeds=42,0,1,7,13]
                [--multitopo_max=24] [--no-multitopo]
                [--resume=<run_dir>] [--no-analyze] [--no-visualize]
                [--A=.. --B=.. --M=.. --cs_prefactor=.. --num_reads=..]
"""
import sys
import os
import json
import math
import time
import glob
import random
import statistics
import subprocess
from functools import partial
from datetime import datetime, date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent.parent
SRC = ROOT / "src"
sys.path.insert(0, str(SRC / "sa"))
sys.path.insert(0, str(SRC / "sat"))
sys.path.insert(0, str(SRC / "qa"))
sys.path.insert(0, str(SRC / "heuristics"))
sys.path.insert(0, str(SRC))
sys.path.insert(0, str(ROOT / "experiments" / "analyses" / "solution_verifier"))

from dotenv import load_dotenv  # noqa: E402
load_dotenv(ROOT / ".env")

import networkx as nx  # noqa: E402
import dwave_networkx as dnx  # noqa: E402
from dwave.system import DWaveSampler  # noqa: E402
from dwave.embedding.chain_strength import (  # noqa: E402
    uniform_torque_compensation)
from minorminer import find_embedding  # noqa: E402

from sa_solver_easy import load_instance  # noqa: E402
from qubo import (  # noqa: E402
    qubo_stats, build_bqm_fixed, theoretical_min_energy, reference_solution)
from solution_verifier import verify  # noqa: E402
from sat_solver import solve_sat  # noqa: E402
from visualize import draw_instance  # noqa: E402
from analyze import analyze_runs  # noqa: E402
from benchmark_stats import categorize_violations, tts_99  # noqa: E402
from preprocessing import (  # noqa: E402
    endpoint_color_filter, manhattan_distance_filter,
    degree_consistency_filter, filter_stats)
from sampling import (  # noqa: E402
    solve_run_penalty_resilient as solve_run_penalty, build_schedule)
from experiment_utils import (  # noqa: E402
    parse_cli, lib_version, latest_best_penalty)
import qpu_budget  # noqa: E402

ENCODING = "edge"
SOLVER_NAME = "Advantage2_system1"
GS_EPS = 0.5
N_BOOT = 2000
EMBEDDING_SEEDS = [42, 0, 1, 7, 13]


# ----------------------------------------------------------------------------
# Instanz-Discovery + Preprocessing
# ----------------------------------------------------------------------------
def discover_instances():
    """Alle data/<WxH>/normal/v*.py, nach (Flaeche, Version) sortiert."""
    items = []
    for p in sorted((ROOT / "data").glob("*/normal/v*.py")):
        size = p.parent.parent.name
        try:
            w, h = (int(t) for t in size.split("x"))
        except ValueError:
            continue
        vnum = int("".join(c for c in p.stem if c.isdigit()) or 0)
        rel = str(p.relative_to(ROOT)).replace("\\", "/")
        items.append((w * h, w, h, vnum, f"{size}_{p.stem}", rel, str(p)))
    items.sort(key=lambda t: (t[0], t[3]))
    return items


def sat_feasible(inst):
    """Echte SAT-Loesbarkeit. solve_sat gibt None bei infeasible; reference_solution
    NICHT (faellt still auf eine ungueltige SA-Konfig zurueck) -> infeasible
    Instanzen waeren sonst faelschlich 'embeddbar aber QA chancenlos'."""
    try:
        sol, _, _ = solve_sat(inst)
        return sol is not None
    except Exception:
        return False


def prep(inst, use_filter):
    allowed = fstats = None
    if use_filter:
        allowed = endpoint_color_filter(inst)
        allowed = manhattan_distance_filter(inst, allowed)
        allowed = degree_consistency_filter(inst, allowed)
        fstats = filter_stats(inst, allowed)
    return allowed, fstats


# ----------------------------------------------------------------------------
# Embedding (mit hartem Timeout pro Seed - sonst blockiert minorminer 1000s)
# ----------------------------------------------------------------------------
def chain_metrics(emb):
    lens = sorted(len(v) for v in emb.values())
    q, n = sum(lens), len(lens)
    hist = {}
    for L in lens:
        hist[L] = hist.get(L, 0) + 1
    return {
        "physical_qubits": q, "logical_variables": n, "num_chains": n,
        "max_chain_length": max(lens), "min_chain_length": min(lens),
        "mean_chain_length": q / n, "median_chain_length": statistics.median(lens),
        "std_chain_length": statistics.pstdev(lens) if n > 1 else 0.0,
        "qubit_overhead_ratio": q / n, "qubit_efficiency": n / q,
        "chain_length_histogram": {str(k): v for k, v in sorted(hist.items())},
    }


def embed_best(bqm, edgelist, seeds, timeout, tries=20):
    """Bestes Embedding (min max_chain, Tie std, Qubits) ueber die Seeds, hartes
    Timeout/Seed. Gibt (emb, metrics, seed, wall) oder (None, None, None, wall)."""
    src = nx.Graph()
    src.add_nodes_from(bqm.variables)
    src.add_edges_from(bqm.quadratic.keys())
    best = None
    t0 = time.time()
    for seed in seeds:
        emb = find_embedding(src, edgelist, tries=tries, chainlength_patience=10,
                             timeout=timeout, random_seed=seed)
        if not emb or (set(bqm.variables) - set(emb)):
            continue
        m = chain_metrics(emb)
        key = (m["max_chain_length"], m["std_chain_length"], m["physical_qubits"])
        if best is None or key < best[0]:
            best = (key, emb, m, seed)
    wall = time.time() - t0
    if best is None:
        return None, None, None, wall
    return best[1], best[2], best[3], wall


# ----------------------------------------------------------------------------
# Statistik: Wilson + Bootstrap
# ----------------------------------------------------------------------------
def wilson_ci(k, n, z=1.96):
    if n == 0:
        return [None, None]
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return [max(0.0, c - h), min(1.0, c + h)]


def boot_ci(vals, statfn=None, n_boot=N_BOOT, seed=0):
    """Bootstrap-95%-CI eines Statistik-Werts ueber vals (Default: Mittelwert)."""
    vals = [v for v in vals if v is not None and math.isfinite(v)]
    if len(vals) < 2:
        return [None, None]
    statfn = statfn or (lambda s: sum(s) / len(s))
    rng = random.Random(seed)
    stats = sorted(statfn([rng.choice(vals) for _ in vals]) for _ in range(n_boot))
    return [stats[int(0.025 * n_boot)], stats[int(0.975 * n_boot) - 1]]


def boot_tts_ci(walls, valids, n_boot=N_BOOT, seed=1):
    """Bootstrap-CI fuer TTS_99 (resampelt gepaart wall+valid ueber die Runs).
    inf-Resamples (Erfolg 0) werden gezaehlt; CI-Grenzen None falls inf."""
    n = len(walls)
    if n < 2:
        return [None, None]
    rng = random.Random(seed)
    idx = list(range(n))
    out = []
    for _ in range(n_boot):
        s = [rng.choice(idx) for _ in range(n)]
        mw = statistics.mean(walls[i] for i in s)
        sr = sum(valids[i] for i in s) / n
        t = tts_99(mw, sr)
        out.append(t if t is not None else math.inf)
    out.sort()
    lo, hi = out[int(0.025 * n_boot)], out[int(0.975 * n_boot) - 1]
    return [lo if math.isfinite(lo) else None,
            hi if math.isfinite(hi) else None]


def approx_ratio(e, theo):
    return None if (theo is None or theo == 0) else e / theo


# ----------------------------------------------------------------------------
# Config (getuntes edge-Modell)
# ----------------------------------------------------------------------------
FALLBACK = {"cs_prefactor": 1.6, "anneal": {"mode": "standard",
            "annealing_time_us": 20}, "num_reads": 1000, "cycle_max_iter": 5}


def load_tuned_config():
    cfg = dict(FALLBACK)
    cfg["anneal"] = dict(FALLBACK["anneal"])
    pattern = str(ROOT / "results" / f"qa_tuning_{ENCODING}" / "_generalization"
                  / "*" / "summary.json")
    for sp in reversed(sorted(glob.glob(pattern))):
        try:
            bc = json.loads(Path(sp).read_text(encoding="utf-8"))["best_config"]
        except Exception:
            continue
        cfg["A"], cfg["B"], cfg["M"] = float(bc["A"]), float(bc["B"]), float(bc["M"])
        cfg["cs_prefactor"] = float(bc["cs_prefactor"])
        cfg["num_reads"] = int(bc.get("num_reads") or cfg["num_reads"])
        cfg["cycle_max_iter"] = int(bc.get("cycle_max_iter_final")
                                    or cfg["cycle_max_iter"])
        if bc.get("anneal_mode") == "pause":
            cfg["anneal"] = {"mode": "pause",
                             "anneal_s": float(bc.get("anneal_s") or 0.4),
                             "pause_us": int(bc.get("pause_us") or 200)}
        else:
            cfg["anneal"] = {"mode": "standard",
                             "annealing_time_us": int(bc.get("annealing_time_us") or 20)}
        return cfg, f"qa_tuning_{ENCODING} summary ({Path(sp).parent.name})"
    best, src = latest_best_penalty(ROOT, ENCODING)
    if best is not None:
        cfg["A"], cfg["B"], cfg["M"] = (float(best["A"]), float(best["B"]),
                                        float(best.get("M", 0.0)))
        return cfg, f"penalty_tuning_{ENCODING} ({Path(src).parent.name}) + Defaults"
    print(f"[X] keine Penalty (qa_tuning/penalty_tuning_{ENCODING} fehlt).")
    sys.exit(1)


def sample_kwargs_of(cfg):
    sk = {"num_reads": cfg["num_reads"],
          "chain_strength": partial(uniform_torque_compensation,
                                    prefactor=cfg["cs_prefactor"])}
    if cfg["anneal"].get("mode") == "pause":
        sk["anneal_schedule"] = build_schedule(False, cfg["anneal"]["anneal_s"],
                                               cfg["anneal"]["pause_us"])
    else:
        sk["annealing_time"] = cfg["anneal"]["annealing_time_us"]
    return sk


# ----------------------------------------------------------------------------
# PHASE 2: QA auf einer embeddbaren Instanz (volles Metrik-Set + CIs)
# ----------------------------------------------------------------------------
def run_qa(inst, allowed, theo_min, cfg, base, emb, qpu_solver, num_runs, run_dir):
    A, B, M = cfg["A"], cfg["B"], cfg["M"]
    sk = sample_kwargs_of(cfg)
    runs = []
    reads_gs = reads_tot = 0
    e_weighted = 0.0
    best_energy = float("inf")
    best_solution, best_violations = None, []
    for r in range(num_runs):
        t0 = time.time()
        res = solve_run_penalty(inst, ENCODING, A, B, M, allowed, base, emb, sk,
                                A, cfg["cycle_max_iter"], EMBEDDING_SEEDS[0] + r)
        wall = time.time() - t0
        sol = res["solution"]
        viol = verify(inst, sol)
        cats = categorize_violations(viol)
        fe, fo = res.get("first_iter_energies"), res.get("first_iter_occurrences")
        rt = sum(fo) if fo else 0
        rg = (sum(n for e, n in zip(fe, fo) if e <= theo_min + GS_EPS)
              if (fe and theo_min is not None) else 0)
        runs.append({
            "run_index": r + 1, "energy": res["energy"], "wall_seconds": wall,
            "qpu_access_us": res["qpu_us"],
            "chain_break_fraction_best": res["cbf_best"],
            "chain_break_fraction_mean": res["cbf_mean"],
            "chain_break_fraction_max": res["cbf_max"],
            "num_reads_effective": res["num_reads_effective"],
            "valid": len(viol) == 0, "n_violations": len(viol),
            "violation_categories": cats,
            "cycle_iterations": res.get("cycle_iterations"),
            "approximation_ratio": approx_ratio(res["energy"], theo_min),
            "p_gs_read": (rg / rt) if rt else None,
            "read_energies": list(fe) if fe else [],
            "read_occurrences": list(fo) if fo else [],
        })
        if fe and theo_min is not None:
            reads_tot += rt
            reads_gs += rg
            e_weighted += sum(e * n for e, n in zip(fe, fo))
        if res["energy"] < best_energy:
            best_energy, best_solution, best_violations = res["energy"], sol, viol
        qpu_budget.update(ROOT, res["qpu_us"], qpu_solver, run_dir,
                          num_calls=res.get("cycle_iterations") or 1)
        mark = "OK" if len(viol) == 0 else f"{len(viol)}V"
        print(f"      Run {r+1:>2}/{num_runs} E={res['energy']:>8.0f} "
              f"qpu={res['qpu_us']/1000:>5.0f}ms cbf={res['cbf_max']*100:>4.1f}% "
              f"cyc={res.get('cycle_iterations')} [{mark}]", flush=True)

    n = num_runs
    valid_runs = sum(1 for r in runs if r["valid"])
    succ = valid_runs / n
    walls = [r["wall_seconds"] for r in runs]
    qpus = [r["qpu_access_us"] / 1e6 for r in runs]
    energies = [r["energy"] for r in runs]
    valids = [1 if r["valid"] else 0 for r in runs]
    gs_runs = sum(1 for r in runs if theo_min is not None
                  and r["energy"] <= theo_min + GS_EPS)
    p_gs_read = reads_gs / reads_tot if reads_tot else None
    per_run_pgs = [r["p_gs_read"] for r in runs if r["p_gs_read"] is not None]
    resid = ((e_weighted / reads_tot - theo_min) / abs(theo_min)
             if (reads_tot and theo_min not in (None, 0)) else None)
    mean_wall, mean_qpu = statistics.mean(walls), statistics.mean(qpus)
    analysis = analyze_runs(runs, best_energy)
    agg = {
        "best_energy": best_energy, "mean_energy": statistics.mean(energies),
        "median_energy": statistics.median(energies),
        "std_energy": statistics.pstdev(energies) if n > 1 else 0.0,
        "theoretical_min_energy": theo_min,
        "energy_gap_to_min": (best_energy - theo_min if theo_min is not None else None),
        "approximation_ratio_best": approx_ratio(best_energy, theo_min),
        "valid_runs": valid_runs, "total_runs": n, "success_rate": succ,
        "success_rate_ci95_wilson": wilson_ci(valid_runs, n),
        "ground_state_probability_run_level": gs_runs / n,
        "ground_state_probability_run_level_ci95_wilson": wilson_ci(gs_runs, n),
        "ground_state_probability_read_level": p_gs_read,
        "ground_state_probability_read_level_ci95_boot": boot_ci(per_run_pgs),
        "residual_energy_normalized": resid,
        "tts_99_to_solution_wall_seconds": tts_99(mean_wall, succ),
        "tts_99_to_solution_qpu_seconds": tts_99(mean_qpu, succ),
        "tts_99_wall_ci95_boot": boot_tts_ci(walls, valids),
        "tts_99_qpu_ci95_boot": boot_tts_ci(qpus, valids),
        "mean_wall_seconds": mean_wall, "mean_qpu_seconds": mean_qpu,
        "mean_wall_ci95_boot": boot_ci(walls),
        "mean_qpu_ci95_boot": boot_ci(qpus),
        "mean_energy_ci95_boot": boot_ci(energies),
        "total_qpu_us": sum(r["qpu_access_us"] for r in runs),
        "mean_chain_break_fraction_max":
            analysis["chain_quality"]["mean_chain_break_fraction_max"],
        "max_chain_break_fraction_seen":
            analysis["chain_quality"]["max_chain_break_fraction_seen"],
    }
    return {"aggregate": agg, "analysis": analysis, "per_run": runs,
            "best_solution": ({f"{x},{y}": int(c)
                               for (x, y), c in best_solution.items()}
                              if best_solution else None),
            "best_violations": best_violations,
            "_draw": (inst, best_solution, best_energy, valid_runs, n)}


# ----------------------------------------------------------------------------
# PHASE 3: Multi-Topologie-Re-Embedding (Future Work, 0 QPU)
# ----------------------------------------------------------------------------
def build_hosts():
    """Host-Graphen steigender Konnektivitaet bei ~GLEICHER Qubit-Zahl (~4300-
    4800), damit allein der GRAD variiert (nicht die Qubit-Zahl) - sonst waere die
    Embeddbarkeits-Decke durch die Groesse confounded. degree = max. Knotengrad.
      Chimera m=24 ~4608 (Grad 6) | Pegasus m=14 ~4264 (Grad 15) |
      Zephyr m=12 ~4800 (Grad 20)."""
    raw = [("Chimera", dnx.chimera_graph(24)),
           ("Pegasus", dnx.pegasus_graph(14)),
           ("Zephyr", dnx.zephyr_graph(12))]
    hosts = []
    for name, g in raw:
        deg = max(dict(g.degree()).values())
        hosts.append({"name": name, "degree": deg, "n_qubits": g.number_of_nodes(),
                      "edgelist": list(g.edges())})
    return hosts


def multitopo_spread(rows, k):
    """k Instanzen gleichmaessig ueber bqm_vars verteilt (beide Enden inkl.)."""
    have = [r for r in rows if r["bqm_vars"]]
    have.sort(key=lambda r: r["bqm_vars"])
    if k <= 1:
        return have[:1]
    if len(have) <= k:
        return have
    idx = [round(i * (len(have) - 1) / (k - 1)) for i in range(k)]
    return [have[i] for i in sorted(set(idx))]


def run_multitopo(rows, hosts, seeds, timeout, cfg, use_filter, k):
    sel = multitopo_spread(rows, k)
    print(f"\n[Phase 3] Multi-Topologie-Re-Embedding: {len(sel)} Instanzen x "
          f"{len(hosts)} Hosts (0 QPU)")
    A, B, M = cfg["A"], cfg["B"], cfg["M"]
    out = []
    for r in sel:
        inst = load_instance(str(ROOT / r["path"]))
        allowed, _ = prep(inst, use_filter)
        bqm = build_bqm_fixed(inst, encoding=ENCODING, A=A, B=B, M=M, allowed=allowed)
        rec = {"instance": r["instance"], "size": r["size"],
               "bqm_vars": len(bqm.variables), "per_host": {}}
        for host in hosts:
            emb, m, seed, wall = embed_best(bqm, host["edgelist"], seeds, timeout)
            rec["per_host"][host["name"]] = {
                "degree": host["degree"], "embeddable": emb is not None,
                "max_chain": m["max_chain_length"] if emb else None,
                "phys_qubits": m["physical_qubits"] if emb else None,
                "mean_chain": round(m["mean_chain_length"], 2) if emb else None,
            }
        # analytischer Anker: vollvernetzter Host (Grad = bqm_vars-1) -> max_chain 1
        rec["per_host"]["FullyConnected"] = {
            "degree": max(rec["bqm_vars"] - 1, 1), "embeddable": True,
            "max_chain": 1, "phys_qubits": rec["bqm_vars"], "mean_chain": 1.0,
            "analytic": True}
        chains = {h: rec["per_host"][h]["max_chain"] for h in rec["per_host"]}
        print(f"  {r['instance']:<12} bqm={rec['bqm_vars']:>3}  max_chain je Host: "
              + " ".join(f"{h}={chains[h]}" for h in chains), flush=True)
        out.append(rec)
    hosts_meta = [{"name": h["name"], "degree": h["degree"],
                   "n_qubits": h["n_qubits"]} for h in hosts]
    hosts_meta.append({"name": "FullyConnected", "degree": "N-1",
                       "n_qubits": "N", "analytic": True})
    return {"hosts": hosts_meta, "instances": out}


# ----------------------------------------------------------------------------
# Persistenz
# ----------------------------------------------------------------------------
def write_summary(run_dir, meta, results, multitopo):
    summary = {"metadata": meta, "results": results, "multitopo": multitopo}
    (run_dir / "summary.json").write_text(json.dumps(summary, indent=2),
                                          encoding="utf-8")


def write_analysis(run_dir, results):
    analysis = {n: blk.get("qa", {}).get("analysis") for n, blk in results.items()
                if blk.get("qa")}
    (run_dir / "analysis.json").write_text(json.dumps(analysis, indent=2),
                                           encoding="utf-8")


# ----------------------------------------------------------------------------
def main():
    use_filter, overrides, positional = parse_cli(sys.argv[1:])
    num_runs = int(overrides.pop("num_runs", 10))
    emb_timeout = float(overrides.pop("emb_timeout", 30.0))
    emb_seeds = [int(s) for s in
                 overrides.pop("emb_seeds", "42,0,1,7,13").split(",")]
    multitopo_max = int(overrides.pop("multitopo_max", 24))
    max_instances = int(overrides.pop("max_instances", 0))  # 0 = alle
    do_multitopo = "--no-multitopo" not in positional
    do_analyze = "--no-analyze" not in positional
    do_visualize = "--no-visualize" not in positional
    resume_dir = overrides.pop("resume", None)

    cfg, src = load_tuned_config()
    for k in ("A", "B", "M", "cs_prefactor", "num_reads"):
        if k in overrides:
            cfg[k] = (int(overrides[k]) if k == "num_reads" else float(overrides[k]))
    cfg["source"] = src

    token = os.environ.get("DWAVE_API_TOKEN")
    if not token or token == "PUT_YOUR_TOKEN_HERE":
        print("[X] DWAVE_API_TOKEN nicht gefunden.")
        sys.exit(1)

    done = {}
    if resume_dir:
        run_dir = Path(resume_dir)
        sp = run_dir / "summary.json"
        if sp.exists():
            done = json.loads(sp.read_text(encoding="utf-8")).get("results", {})
            print(f"[resume] {len(done)} Instanzen aus {run_dir.name} geladen")
    else:
        run_dir = (ROOT / "results" / "limitations_edge" /
                   datetime.now().strftime("%Y-%m-%d_%H-%M-%S"))
    run_dir.mkdir(parents=True, exist_ok=True)

    instances = discover_instances()
    if max_instances > 0:
        instances = instances[:max_instances]
    print("=" * 76)
    print("limitations_edge - Embeddbarkeit + QA-Loesbarkeit (edge) + Future Work")
    print("=" * 76)
    print(f"Output:    {run_dir}")
    print(f"Instanzen: {len(instances)} (alle data/<WxH>/normal/v*.py)")
    print(f"QA-Modell: A={cfg['A']:.0f}/B={cfg['B']:.0f}/M={cfg['M']:.0f} "
          f"cs={cfg['cs_prefactor']} anneal={cfg['anneal']} reads={cfg['num_reads']}"
          f"  <- {cfg['source']}")
    print(f"Embedding: ECHTE QPU-Topologie, Seeds {emb_seeds}, "
          f"timeout={emb_timeout}s/Seed.  Runs/Instanz={num_runs}, Filter={use_filter}")

    print(f"\nVerbinde zu DWaveSampler ({SOLVER_NAME})...")
    base = DWaveSampler(token=token, solver=SOLVER_NAME)
    qpu_solver = base.solver.name
    topology = base.properties.get("topology", {}).get("type", "?")
    edgelist = base.edgelist
    print(f"  Solver: {qpu_solver} ({topology}, {len(base.nodelist)} Qubits)")

    results = dict(done)
    draws = []
    meta = {
        "experiment_name": "limitations_edge", "date": str(date.today()),
        "timestamp": datetime.now().isoformat(timespec="seconds"),
        "encoding": ENCODING, "solver": "QuantumAnnealing (forward, CEGAR)",
        "qpu_solver": qpu_solver, "qpu_topology": topology,
        "library_version": lib_version("dwave-system"),
        "source_module": "experiments/analyses/limitations_edge/run.py",
        "num_runs": num_runs, "filter_used": use_filter,
        "embedding_seeds": emb_seeds, "embed_timeout_s": emb_timeout,
        "config": {"A": cfg["A"], "B": cfg["B"], "M": cfg["M"],
                   "cs_prefactor": cfg["cs_prefactor"], "anneal": cfg["anneal"],
                   "num_reads": cfg["num_reads"],
                   "cycle_max_iter": cfg["cycle_max_iter"],
                   "param_source": cfg["source"]},
        "phases": "1: embed-all (0 QPU)  2: QA auf embeddbare (QPU)  "
                  "3: multi-topology re-embedding (0 QPU)",
    }

    rows_for_multitopo = []
    for i, (area, w, h, vnum, name, rel, path) in enumerate(instances):
        if name in results:
            print(f"\n[{i+1}/{len(instances)}] {name} [resume -> skip]")
            blk = results[name]
            rows_for_multitopo.append({"instance": name, "path": rel,
                                       "size": f"{w}x{h}",
                                       "bqm_vars": blk.get("bqm_vars")})
            continue
        inst = load_instance(path)
        print(f"\n[{i+1}/{len(instances)}] {name} ({w}x{h}, {inst.NUM_COLORS} Farben)")
        allowed, fstats = prep(inst, use_filter)
        bqm = build_bqm_fixed(inst, encoding=ENCODING, A=cfg["A"], B=cfg["B"],
                              M=cfg["M"], allowed=allowed)
        qstats = qubo_stats(inst, encoding=ENCODING, A=cfg["A"], B=cfg["B"],
                            M=cfg["M"], allowed=allowed)
        sat_ok = sat_feasible(inst)
        ref = reference_solution(inst) if sat_ok else None
        theo_min = (theoretical_min_energy(bqm, inst, ENCODING, ref, allowed)
                    if ref is not None else None)

        # Phase 1: Embedding-Versuch auf der echten Topologie
        emb, emb_m, emb_seed, emb_wall = embed_best(bqm, edgelist, emb_seeds,
                                                    emb_timeout)
        embeddable = emb is not None
        print(f"    Embedding: {'OK seed=%d' % emb_seed if embeddable else 'KEINS'} "
              f"qubits={emb_m['physical_qubits'] if embeddable else '-'} "
              f"max_chain={emb_m['max_chain_length'] if embeddable else '-'} "
              f"({emb_wall:.1f}s, bqm_vars={len(bqm.variables)})")

        blk = {
            "instance": {"name": name, "grid_width": w, "grid_height": h,
                         "size": f"{w}x{h}", "num_cells": w * h, "area": area,
                         "num_colors": inst.NUM_COLORS, "source": rel,
                         "sat_reference_found": sat_ok},
            "bqm_vars": len(bqm.variables), "bqm_quad": len(bqm.quadratic),
            "qubo": {
                "num_logical_variables": qstats.get("num_logical_variables"),
                "num_aux_variables": qstats["num_aux_variables"],
                "num_total_variables": qstats["num_total_variables"],
                "num_quadratic_terms": qstats["num_quadratic_terms"],
                "qubo_density": qstats["qubo_density"],
                "num_variables_after_fixing": len(bqm.variables),
                "num_quadratic_after_fixing": len(bqm.quadratic)},
            "preprocessing": {
                "filter_used": use_filter,
                "n_variables_before": fstats["n_variables_before"] if fstats else None,
                "n_variables_after": fstats["n_variables_after"] if fstats else None,
                "reduction_factor": fstats["reduction_factor"] if fstats else 1.0},
            "theo_min": theo_min,
            "embeddable": embeddable,
            "embedding": ({**emb_m, "chosen_seed": emb_seed,
                           "find_embedding_wall_seconds": emb_wall,
                           "candidate_seeds": emb_seeds} if embeddable else
                          {"find_embedding_wall_seconds": emb_wall,
                           "candidate_seeds": emb_seeds}),
            "qa": None,
        }

        # Phase 2: QA nur auf embeddbaren UND SAT-loesbaren (infeasible Instanzen
        # sind kein fairer QA-Limit-Punkt - sie HABEN keine Loesung).
        blk["sat_solvable"] = sat_ok
        if embeddable and sat_ok:
            qa = run_qa(inst, allowed, theo_min, cfg, base, emb, qpu_solver,
                        num_runs, run_dir)
            draw = qa.pop("_draw", None)
            if draw and draw[1] is not None:
                draws.append((name, *draw))
            blk["qa"] = qa
            a = qa["aggregate"]
            print(f"    => success={a['success_rate']:.2f} "
                  f"TTS99(qpu)={a['tts_99_to_solution_qpu_seconds']} "
                  f"p_gs_read={a['ground_state_probability_read_level']}")
        elif embeddable and not sat_ok:
            print("    => SAT-infeasible -> kein QA (kein fairer Loesbarkeits-Punkt)")
        else:
            print("    => nicht embeddbar -> kein QA (jenseits der Wand)")

        results[name] = blk
        rows_for_multitopo.append({"instance": name, "path": rel,
                                   "size": f"{w}x{h}", "bqm_vars": len(bqm.variables)})
        write_summary(run_dir, meta, results, None)

    # Phase 3
    multitopo = None
    if do_multitopo:
        hosts = build_hosts()
        multitopo = run_multitopo(rows_for_multitopo, hosts, emb_seeds,
                                  emb_timeout, cfg, use_filter, multitopo_max)
    write_summary(run_dir, meta, results, multitopo)
    write_analysis(run_dir, results)

    for name, inst, sol, e, valid, total in draws:
        try:
            draw_instance(inst=inst, solution=sol, show=False,
                          out_path=str(run_dir / f"sol_{name}.png"),
                          title=f"{name}  E={e:.0f} ({valid}/{total} OK)")
        except Exception as ex:
            print(f"  [!] Zeichnen {name} fehlgeschlagen: {ex}")

    print(f"\n  {qpu_budget.format_summary(qpu_budget.load(ROOT))}")
    print(f"\nSummary: {run_dir / 'summary.json'}")
    if do_analyze:
        _run_script(SRC / "limitations_edge" / "analyze.py", run_dir)
    if do_visualize:
        _run_script(SRC / "limitations_edge" / "visualize.py", run_dir)


def _run_script(script, run_dir):
    try:
        subprocess.run([sys.executable, "-u", str(script), str(run_dir)],
                       check=False)
    except Exception as e:
        print(f"  [!] {script.name} fehlgeschlagen: {e}")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n[Abbruch] Teil-Ergebnisse in summary.json (via --resume "
              "fortsetzbar).")
        sys.exit(130)

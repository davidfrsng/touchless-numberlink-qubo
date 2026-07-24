"""QA-Solver-Experiment (konsolidiert): EINE run.py fuer alle Groessen.

Profil-basierte Konfiguration: anhand inst.WIDTH wird automatisch ein
Parameter-Profil aus PROFILES ausgewaehlt. Per --KEY=VALUE Overrides
laesst sich jedes Feld spontan veraendern ohne Code-Aenderung.

Aufruf:
  python run.py <instance_path|WxH> [num_reads=...] [--no-filter]
                [--qubo=cell|edge] (Default: edge)
                [--A=X] [--B=Y] [--M=Z] [--num_runs=N]
                [--annealing_time_us=T] [--cs_prefactor=P]
                [--use_uniform_torque=true|false]
                [--cycles=none|penalty|classical] (Default: penalty)
                [--cycle_max_iter=N] [--cycle_penalty=X]
                [--num_spin_reversal_transforms=N] (Gauge-Averaging, 0=aus)
                [--pause=true] (Mid-Anneal-Pause) ODER
                [--reverse=true] (Reverse Annealing, SA-geseedet)
                [--anneal_s=0.4] [--pause_us=100] (fuer pause/reverse)
                [--run_spacing_s=0] (Pause zwischen Runs gegen Drift)
                [--embedding_seeds=42,0,1,7,13] (Kandidaten der Embedding-Suche)
                [--emb_tries=20] (find_embedding-Restarts pro Seed)

  Kurzform "WxH" (z.B. "6x6") expandiert zu
  data/WxH/normal/<DEFAULT_INSTANCE_VERSION[WxH]>.py.

  Zyklus-Behandlung (cell + edge):
    penalty   - CEGAR auf der QPU (Default): sample -> find_cycles ->
                add_cycle_penalty ins QUBO -> neu sampeln, bis zyklenfrei
                oder cycle_max_iter erreicht. No-Good pro einzelnem Zyklus
                (cell: Zell-Variablen, edge: aktive Kanten-Variablen).
    classical - QA-Sample fuer Statistik; bei Zyklen wird die finale Loesung
                klassisch mit solve_sat (SAT-CEGAR, garantiert zyklenfrei)
                berechnet.

Outputs (in results/qa_solver/<size>/<timestamp>/):
  - qa_<instance>.png
  - summary.json
  - analysis.json
"""
import sys
import os
import json
import time
import statistics
from datetime import datetime, date
from functools import partial
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
SRC = ROOT / "src"
sys.path.insert(0, str(SRC / "sa"))
sys.path.insert(0, str(SRC / "sat"))
sys.path.insert(0, str(SRC / "qa"))
sys.path.insert(0, str(SRC / "heuristics"))
sys.path.insert(0, str(SRC))
sys.path.insert(0, str(ROOT / "experiments" / "solution_verifier"))

from dotenv import load_dotenv  # noqa: E402
load_dotenv(ROOT / ".env")

import networkx as nx  # noqa: E402
from dwave.system import DWaveSampler  # noqa: E402
from dwave.embedding.chain_strength import (  # noqa: E402
    uniform_torque_compensation)
from minorminer import find_embedding  # noqa: E402

from sa_solver_easy import load_instance  # noqa: E402
from sa_solver import find_cycles  # noqa: E402
from qubo import (  # noqa: E402
    qubo_stats, build_bqm_fixed, theoretical_min_energy, reference_solution,
    DEFAULT_ENCODING, ENCODINGS)
from solution_verifier import verify  # noqa: E402
from visualize import draw_instance  # noqa: E402
from analyze import analyze_runs  # noqa: E402
from preprocessing import (  # noqa: E402
    endpoint_color_filter, manhattan_distance_filter,
    degree_consistency_filter, filter_stats)
import qpu_budget  # noqa: E402
from sampling import (  # noqa: E402
    run_sample, make_sampler, solve_run_penalty, build_schedule)
from benchmark_stats import categorize_violations  # noqa: E402
from experiment_utils import (  # noqa: E402
    parse_cli, coerce, lib_version, resolve_instance_arg)


SOLVER_NAME = "Advantage2_system1"
# Embedding wird KLASSISCH (0 QPU) ueber mehrere Seeds gesucht; gewaehlt wird das
# mit kleinstem emb_score = max_chain + EMBED_STD_WEIGHT*std (max_chain ist laut
# Doku der #1-Hebel fuer die Erfolgsrate, std bevorzugt einheitlichere Chains).
# Identisch zur Tuning-Pipeline (qa_tuning) -> Solver nutzt dieselbe
# Embedding-Qualitaet wie das Tuning.
# Beides per CLI ueberschreibbar: --embedding_seeds=42,0,1,7,13 --emb_tries=20.
# EMBEDDING_SEEDS = [42, 0, 1, 7, 13] sonst , aber für die 5x6 isntanz:
EMBEDDING_SEEDS = [14]
EMBED_STD_WEIGHT = 0.5
EMBED_TRIES = 20

# Kurzform "WxH" als Instanz-Argument -> data/WxH/normal/<version>.py
DEFAULT_INSTANCE_VERSION = {
    "4x4": "v1",
    "5x5": "v1",
    "6x6": "v4",
    "7x7": "v1",
}


# Getunte, instanz-UNABHAENGIGE Default-Konfiguration pro Encoding - Ergebnis
# der Tuning-Pipeline qa_tuning_<encoding> (ueber Train/Test generalisiert).
# Gilt fuer ALLE Instanzgroessen: eine Instanz wird mit nur einem Command unter
# den besten Parametern geloest. Getunt: Penalties A/B/M, cs_prefactor,
# num_reads und der Anneal-Schedule (Pause-and-Quench: anneal_mode/anneal_s/
# pause_us). Edge hat keine Rosenberg-Aux (M=0). Jedes Feld bleibt per
# --KEY=VALUE ueberschreibbar.
# PROFILES (pro Groesse) bewusst leer -> alles nutzt DEFAULT_PROFILE; bei Bedarf
# koennen hier spaeter groessenspezifische Overrides ergaenzt werden.
PROFILES = {"cell": {}, "edge": {}}

DEFAULT_PROFILE = {
    "cell": {
        "num_runs": 10,
        "num_reads": 285,
        "A": 2.0, "B": 1.0, "M": 4.0,
        "annealing_time_us": 20,        # nur Fallback bei --pause=false
        "use_uniform_torque": True,
        "cs_prefactor": 1.2,
        "anneal_mode": "pause",
        "anneal_s": 0.3,
        "pause_us": 100,
    },
    "edge": {
        "num_runs": 10,
        "num_reads": 250,
        "A": 1.0, "B": 1.0, "M": 0.0,
        "annealing_time_us": 20,        # nur Fallback bei --pause=false
        "use_uniform_torque": True,
        "cs_prefactor": 1.6,
        "anneal_mode": "pause",
        "anneal_s": 0.4,
        "pause_us": 200,
    },
}


def main():
    use_filter, overrides, positional = parse_cli(sys.argv[1:])
    if not positional:
        print("Aufruf: python run.py <instance_path> [num_reads=...] "
              "[--no-filter] [--KEY=VALUE ...]")
        sys.exit(1)

    inst_arg = resolve_instance_arg(positional[0], DEFAULT_INSTANCE_VERSION, ROOT)
    instance_version = Path(inst_arg).stem

    encoding = overrides.pop("qubo", DEFAULT_ENCODING)
    if encoding not in ENCODINGS:
        print(f"[X] Unbekanntes --qubo={encoding} (erlaubt: {ENCODINGS})")
        sys.exit(1)

    # Default: QPU-CEGAR (penalty) fuer BEIDE Encodings - der Annealer
    # behandelt Zyklen dynamisch. Per --cycles=classical stattdessen
    # klassischer SAT-Repair, --cycles=none schaltet Zyklus-Handling ab.
    cycle_mode = overrides.pop("cycles", "penalty")
    if cycle_mode not in ("none", "penalty", "classical"):
        print(f"[X] Unbekanntes --cycles={cycle_mode} "
              f"(erlaubt: none, penalty, classical)")
        sys.exit(1)
    cycle_max_iter = int(overrides.pop("cycle_max_iter", 5))
    _cp = overrides.pop("cycle_penalty", None)
    cycle_penalty = float(_cp) if _cp is not None else None
    # Spin-Reversal-Transforms (Gauge-Averaging): mittelt analoge Bias-Fehler
    # innerhalb derselben reads aus, kostet kein extra QPU. 0 = aus.
    num_srt = int(overrides.pop("num_spin_reversal_transforms", 0))
    # Anneal-Schedule: standard | pause (Mid-Anneal-Pause) | reverse (Reverse
    # Annealing, klassisch per SA geseedet). Default-Modus + anneal_s/pause_us
    # kommen aus dem (getunten) Profil; --reverse/--pause/--anneal_s/--pause_us
    # ueberschreiben sie (None = nicht gesetzt -> Profil-Default).
    reverse_flag = overrides.pop("reverse", None)
    pause_flag = overrides.pop("pause", None)
    anneal_s_flag = overrides.pop("anneal_s", None)
    pause_us_flag = overrides.pop("pause_us", None)
    # Pause zwischen aufeinanderfolgenden Runs (Sekunden). Gegen thermische
    # Drift / serielle Korrelation: ohne Pause heizen aufeinanderfolgende
    # QPU-Calls die Hardware leicht auf und Bias/Coupler driften, sodass
    # fruehe Runs von "frischer" Kalibrierung profitieren. 0 = aus.
    run_spacing_s = float(overrides.pop("run_spacing_s", 0.0))
    # Embedding-Suche (0 QPU): Kandidaten-Seeds und die find_embedding-Restarts
    # pro Seed. Mehr Seeds = mehr Chancen auf eine kuerzere max_chain, kostet
    # nur CPU. Default aus den Modulkonstanten.
    _seeds = overrides.pop("embedding_seeds", None)
    if _seeds is not None:
        embedding_seeds = [int(s) for s in _seeds.split(",") if s.strip()]
        if not embedding_seeds:
            print("[X] --embedding_seeds ist leer (erwartet z.B. 42,0,1,7,13)")
            sys.exit(1)
    else:
        embedding_seeds = list(EMBEDDING_SEEDS)
    emb_tries = int(overrides.pop("emb_tries", EMBED_TRIES))

    token = os.environ.get("DWAVE_API_TOKEN")
    if not token or token == "PUT_YOUR_TOKEN_HERE":
        print("[X] DWAVE_API_TOKEN nicht gefunden.")
        sys.exit(1)

    inst = load_instance(inst_arg)
    size = f"{inst.WIDTH}x{inst.HEIGHT}"

    enc_profiles = PROFILES[encoding]
    if size in enc_profiles:
        profile = dict(enc_profiles[size])
        profile_source = f"{encoding}/{size}"
    else:
        profile = dict(DEFAULT_PROFILE[encoding])
        profile_source = f"{encoding} (getunt, instanzunabhaengig)"

    if len(positional) > 1:
        profile["num_reads"] = int(positional[1])

    unknown = []
    for k, v in overrides.items():
        if k in profile:
            profile[k] = coerce(profile[k], v)
        else:
            unknown.append(k)
    for k in unknown:
        print(f"[!] Unbekannter Override-Key --{k} (ignoriert)")

    A = profile["A"]
    B = profile["B"]
    M = profile["M"]
    NUM_RUNS = profile["num_runs"]
    NUM_READS = profile["num_reads"]
    ANNEALING_TIME_US = profile["annealing_time_us"]
    USE_UNIFORM_TORQUE = profile["use_uniform_torque"]
    CS_PREFACTOR = profile["cs_prefactor"]
    CYCLE_PENALTY = cycle_penalty if cycle_penalty is not None else A
    # Anneal-Modus + Schedule-Parameter aus Profil; CLI-Flags haben Vorrang.
    ANNEAL_MODE = profile.get("anneal_mode", "standard")
    reverse_mode = (reverse_flag.lower() in ("true", "1", "yes")
                    if reverse_flag is not None else False)
    if pause_flag is not None:
        pause_mode = pause_flag.lower() in ("true", "1", "yes")
    else:
        pause_mode = (ANNEAL_MODE == "pause") and not reverse_mode
    anneal_s = (float(anneal_s_flag) if anneal_s_flag is not None
                else profile.get("anneal_s", 0.4))
    pause_us = (int(pause_us_flag) if pause_us_flag is not None
                else profile.get("pause_us", 100))

    RESULTS_DIR = ROOT / "results" / "qa_solver" / size / instance_version / encoding
    RUN_DIR = RESULTS_DIR / datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
    RUN_DIR.mkdir(parents=True, exist_ok=True)

    print(f"Instanz: {inst_arg} ({size}, {inst.NUM_COLORS} Farben)")
    print(f"Output:  {RUN_DIR}")
    print(f"Profil:  {profile_source}")
    if overrides:
        print(f"Overrides: "
              f"{ {k: v for k, v in overrides.items() if k not in unknown} }")
    print(f"Encoding: {encoding}")
    print(f"Penalty: A={A}, B={B}, M={M}")
    if cycle_mode != "none":
        extra = (f", penalty={CYCLE_PENALTY}"
                 if cycle_mode == "penalty" else "")
        print(f"Cycles:  {cycle_mode} (max_iter={cycle_max_iter}{extra})")
    print(f"QA:      solver={SOLVER_NAME}, "
          f"num_reads={NUM_READS}, num_runs={NUM_RUNS}, "
          f"anneal={ANNEALING_TIME_US}us")
    if USE_UNIFORM_TORQUE:
        print(f"Chain:   uniform_torque_compensation"
              f"(prefactor={CS_PREFACTOR})")
    else:
        print("Chain:   auto (D-Wave Default)")
    if run_spacing_s > 0:
        print(f"Spacing: {run_spacing_s}s Pause zwischen Runs (Anti-Drift)")

    if use_filter:
        allowed = endpoint_color_filter(inst)
        allowed = manhattan_distance_filter(inst, allowed)
        allowed = degree_consistency_filter(inst, allowed)
        fstats = filter_stats(inst, allowed)
        print(f"Filter:  endpoint+manhattan+degree_consistency "
              f"({fstats['n_variables_before']} -> "
              f"{fstats['n_variables_after']} Vars, "
              f"Suchraum {fstats['search_space_before']:.2e} -> "
              f"{fstats['search_space_after']:.2e})")
    else:
        allowed = None
        fstats = None
        print("Filter:  deaktiviert (--no-filter)")

    qstats = qubo_stats(inst, encoding=encoding, A=A, B=B, M=M,
                        allowed=allowed)
    bqm = build_bqm_fixed(inst, encoding=encoding, A=A, B=B, M=M,
                          allowed=allowed)
    print(f"QUBO:    {len(bqm.variables)} Variablen, "
          f"{len(bqm.quadratic)} quadratische Terme")

    # Theoretisches Energie-Minimum (QUBO-Grundzustand): Energie einer
    # gueltigen Loesung. QA kann bestenfalls diesen Wert erreichen. QPU-frei.
    theo_min = None
    ref_sol = reference_solution(inst)
    if ref_sol is not None:
        try:
            theo_min = theoretical_min_energy(
                bqm, inst, encoding, ref_sol, allowed)
            print(f"Ziel-E:  {theo_min:.0f}  "
                  f"(QUBO-Grundzustand, gueltige Loesung; klassische Referenz)")
        except Exception as e:
            print(f"  [!] Theoretisches Minimum nicht berechenbar ({e})")
    else:
        print("Ziel-E:  n/a (keine klassische Referenzloesung verfuegbar)")

    print(f"\nVerbinde zu DWaveSampler ({SOLVER_NAME})...")
    base = DWaveSampler(token=token, solver=SOLVER_NAME)
    qpu_solver_name = base.solver.name
    topology = base.properties.get("topology", {}).get("type", "?")
    print(f"  Solver: {qpu_solver_name}  (topology: {topology})")

    print(f"  Suche bestes Embedding ueber Seeds {embedding_seeds} "
          f"(tries={emb_tries}, "
          f"min max_chain + {EMBED_STD_WEIGHT}*std, 0 QPU)...")
    source = nx.Graph()
    source.add_nodes_from(bqm.variables)
    source.add_edges_from(bqm.quadratic.keys())
    t_emb = time.time()
    embedding, embedding_seed, best_key = None, None, None
    for seed in embedding_seeds:
        emb = find_embedding(source, base.edgelist, tries=emb_tries,
                             chainlength_patience=10, random_seed=seed)
        if not emb or (set(bqm.variables) - set(emb)):
            continue
        lens = [len(v) for v in emb.values()]
        std = statistics.pstdev(lens) if len(lens) > 1 else 0.0
        key = (max(lens) + EMBED_STD_WEIGHT * std, sum(lens))
        if best_key is None or key < best_key:
            best_key, embedding, embedding_seed = key, emb, seed
    emb_wall = time.time() - t_emb
    if embedding is None:
        print("[X] Kein gueltiges Embedding ueber alle Seeds gefunden.")
        sys.exit(1)
    chain_lengths = [len(v) for v in embedding.values()]
    emb_qubits = sum(chain_lengths)
    emb_chains = len(chain_lengths)
    emb_max_chain = max(chain_lengths)
    emb_mean_chain = emb_qubits / emb_chains
    print(f"  Embedding: seed={embedding_seed}, {emb_qubits} phys. Qubits, "
          f"{emb_chains} Chains, max={emb_max_chain}, "
          f"mean={emb_mean_chain:.2f}  ({emb_wall*1000:.0f} ms)")

    sample_kwargs = {"num_reads": NUM_READS}
    if reverse_mode:
        from sa_solver_easy import solve as _sa_solve
        print("Anneal:  reverse - klassischer SA-Seed...")
        seed_sol, _, _ = _sa_solve(inst, num_reads=1000, num_sweeps=2000,
                                   A=A, B=B, M=M, allowed=allowed,
                                   encoding=encoding)
        sample_kwargs["_reverse"] = build_schedule(True, anneal_s, pause_us)
        sample_kwargs["_seed_sol"] = seed_sol
        print(f"Anneal:  reverse (s={anneal_s}, pause={pause_us}us, SA-Seed)")
    elif pause_mode:
        sample_kwargs["anneal_schedule"] = build_schedule(
            False, anneal_s, pause_us)
        print(f"Anneal:  pause (s={anneal_s}, pause={pause_us}us)")
    else:
        sample_kwargs["annealing_time"] = ANNEALING_TIME_US
    if USE_UNIFORM_TORQUE:
        sample_kwargs["chain_strength"] = partial(
            uniform_torque_compensation, prefactor=CS_PREFACTOR)
    if num_srt > 0 and not reverse_mode:
        # reads auf die Gauges aufteilen -> Gesamt-QPU bleibt konstant
        sample_kwargs["num_reads"] = max(1, NUM_READS // num_srt)
        sample_kwargs["num_spin_reversal_transforms"] = num_srt
        print(f"Gauge:   {num_srt} Spin-Reversal-Transforms "
              f"({sample_kwargs['num_reads']} reads/Gauge)")

    sampler = make_sampler(base, embedding, sample_kwargs)

    runs = []
    best_energy = float("inf")
    best_solution = None
    best_violations = []
    best_sample = None
    t_start = time.time()

    for r in range(NUM_RUNS):
        if run_spacing_s > 0 and r > 0:
            time.sleep(run_spacing_s)  # Drift/Korrelation zwischen Runs daempfen
        t0 = time.time()
        if cycle_mode == "penalty":
            res = solve_run_penalty(
                inst, encoding, A, B, M, allowed, base, embedding,
                sample_kwargs, CYCLE_PENALTY, cycle_max_iter, embedding_seed)
        else:
            res = run_sample(sampler, bqm, inst, encoding, allowed,
                             sample_kwargs)
        wall = time.time() - t0

        solution = res["solution"]
        energy = res["energy"]
        qpu_us = res["qpu_us"]
        cycle_iters = res.get("cycle_iterations")
        repaired = False

        if cycle_mode == "classical" and find_cycles(inst, solution):
            try:
                from sat_solver import solve_sat
                sat_sol, _, sat_iters = solve_sat(inst)
            except ImportError:
                print("  [!] python-sat nicht installiert - kein SAT-Repair")
                sat_sol = None
            if sat_sol:
                solution = sat_sol
                repaired = True
                cycle_iters = sat_iters

        violations = verify(inst, solution)
        cats = categorize_violations(violations)
        valid = len(violations) == 0
        star = " ★" if energy < best_energy else "  "
        if valid:
            marker = "OK"
        else:
            marker = (f"{len(violations)}V: "
                      f"cov={cats['coverage']} ep={cats['endpoint']} "
                      f"deg={cats['degree']} cyc={cats['cycle']}")
        extra = f"  cyc_iter={cycle_iters}" if cycle_iters is not None else ""
        if repaired:
            extra += " [SAT-repariert]"
        print(f"  Run {r+1:>3}/{NUM_RUNS}  E={energy:>8.0f}{star}  "
              f"qpu={qpu_us/1000:>6.0f}ms  cbf={res['cbf_max']*100:>4.1f}%  "
              f"[{marker}]{extra}")

        runs.append({
            "run_index": r + 1,
            "energy": energy,
            "wall_seconds": wall,
            "qpu_access_us": qpu_us,
            "chain_break_fraction_best": res["cbf_best"],
            "chain_break_fraction_mean": res["cbf_mean"],
            "chain_break_fraction_max": res["cbf_max"],
            "num_reads_effective": res["num_reads_effective"],
            "valid": valid,
            "n_violations": len(violations),
            "violation_categories": cats,
            "cycle_iterations": cycle_iters,
            "repaired_by_sat": repaired,
        })

        if energy < best_energy:
            best_energy = energy
            best_solution = solution
            best_violations = violations
            best_sample = None if repaired else res.get("sample")

        qpu_budget.update(
            ROOT, qpu_us, qpu_solver_name,
            RUN_DIR, num_calls=res.get("cycle_iterations") or 1)

    total_wall = time.time() - t_start
    valid_runs = sum(1 for r in runs if r["valid"])
    total_qpu_us = sum(r["qpu_access_us"] for r in runs)
    mean_energy = statistics.mean(r["energy"] for r in runs)
    status = ("OK" if not best_violations
              else f"X {len(best_violations)} Verstoesse")

    print()
    print(f"  Beste Energie:  {best_energy:.2f}  "
          f"(Mittel {mean_energy:.2f})")
    if theo_min is not None:
        print(f"  Ziel-Energie:   {theo_min:.2f}  "
              f"(Gap {best_energy - theo_min:+.2f})")
    print(f"  Erfolgsrate:    {valid_runs}/{NUM_RUNS} "
          f"= {valid_runs/NUM_RUNS*100:.1f}%")
    print(f"  QPU gesamt:     {total_qpu_us/1000:.2f} ms")
    print(f"  Wall gesamt:    {total_wall:.2f} s")

    budget_state = qpu_budget.load(ROOT)
    print(f"  {qpu_budget.format_summary(budget_state)}")

    safe = Path(inst_arg).stem
    out = RUN_DIR / f"qa_{safe}.png"
    # Edge-Encoding: nur die aktiven Kanten zeichnen (ehrliche Struktur);
    # Cell-Encoding: edges=None -> alle gleichfarbigen Nachbarn verbinden.
    draw_edges = None
    if encoding == "edge" and best_sample is not None:
        from qubo.qubo_edge import active_edges_for_plot
        draw_edges = active_edges_for_plot(inst, best_sample, allowed)
    draw_instance(
        inst=inst,
        solution=best_solution,
        title=(f"QA auf {inst_arg} - best E={best_energy:.0f}  "
               f"({valid_runs}/{NUM_RUNS} OK)  [{status}]"),
        out_path=str(out),
        show=False,
        edges=draw_edges,
    )

    if cycle_mode == "penalty":
        techniques = ["FixedEmbeddingComposite (warm-restart)",
                      "add_cycle_penalty (CEGAR-QPU)"]
    else:
        techniques = ["FixedEmbeddingComposite"]
        if cycle_mode == "classical":
            techniques.append("SAT-CEGAR-Repair (solve_sat)")
    if USE_UNIFORM_TORQUE:
        techniques.append("uniform_torque_compensation")
    if use_filter:
        techniques.append("preprocessing_filter")

    summary = {
        "metadata": {
            "experiment_name": f"qa_{safe}",
            "date": str(date.today()),
            "timestamp": datetime.now().isoformat(timespec="seconds"),
            "solver": "QuantumAnnealing",
            "library": "dwave-system",
            "library_version": lib_version("dwave-system"),
            "encoding": encoding,
            "qpu_solver": qpu_solver_name,
            "qpu_topology": topology,
            "source_module": "experiments/qa_solver/run.py",
            "profile_size": size,
            "profile_source": profile_source,
            "overrides_applied": {
                k: overrides[k] for k in overrides if k not in unknown},
            "techniques": techniques,
        },
        "instance": {
            "name": safe,
            "grid_width": inst.WIDTH,
            "grid_height": inst.HEIGHT,
            "num_colors": inst.NUM_COLORS,
            "num_cells": inst.WIDTH * inst.HEIGHT,
            "num_endpoints": qstats["num_endpoints"],
            "num_free_cells": qstats["num_free_cells"],
            "source": str(inst_arg),
        },
        "qubo": {
            "num_logical_variables": qstats["num_logical_variables"],
            "num_logical_variables_used":
                qstats.get("num_logical_variables_used"),
            "num_aux_variables": qstats["num_aux_variables"],
            "num_total_variables": qstats["num_total_variables"],
            "num_quadratic_terms": qstats["num_quadratic_terms"],
            "num_linear_terms": qstats["num_linear_terms"],
            "qubo_density": qstats["qubo_density"],
            "num_variables_after_fixing": len(bqm.variables),
            "num_quadratic_after_fixing": len(bqm.quadratic),
        },
        "preprocessing": {
            "filter_used": use_filter,
            "filter_type": (
                "endpoint+manhattan+degree_consistency"
                if use_filter else None),
            "n_variables_before":
                fstats["n_variables_before"] if fstats else None,
            "n_variables_after":
                fstats["n_variables_after"] if fstats else None,
            "reduction_factor":
                fstats["reduction_factor"] if fstats else 1.0,
            "search_space_before":
                fstats["search_space_before"] if fstats else None,
            "search_space_after":
                fstats["search_space_after"] if fstats else None,
        },
        "hyperparameters": {
            "A": A, "B": B, "M": M,
            "num_reads": NUM_READS,
            "num_runs": NUM_RUNS,
            "annealing_time_us": ANNEALING_TIME_US,
            "anneal_mode": ("reverse" if reverse_mode
                            else "pause" if pause_mode else "standard"),
            "anneal_s": (anneal_s if (reverse_mode or pause_mode) else None),
            "pause_us": (pause_us if (reverse_mode or pause_mode) else None),
            "run_spacing_s": run_spacing_s,
            "use_uniform_torque": USE_UNIFORM_TORQUE,
            "cs_prefactor": CS_PREFACTOR if USE_UNIFORM_TORQUE else None,
            "num_spin_reversal_transforms": num_srt,
            "solver_requested": SOLVER_NAME,
            "solver_used": qpu_solver_name,
            "embedding_seed": embedding_seed,
            "embedding_seed_candidates": embedding_seeds,
            "embedding_tries": emb_tries,
            "cycle_mode": cycle_mode,
            "cycle_max_iter": (cycle_max_iter if cycle_mode != "none"
                               else None),
            "cycle_penalty": (CYCLE_PENALTY if cycle_mode == "penalty"
                              else None),
        },
        "embedding": {
            "chosen_seed": embedding_seed,
            "candidate_seeds": embedding_seeds,
            "tries_per_seed": emb_tries,
            "qubits": emb_qubits,
            "chains": emb_chains,
            "max_chain_length": emb_max_chain,
            "mean_chain_length": emb_mean_chain,
            "find_embedding_wall_seconds": emb_wall,
            "reused_across_runs": cycle_mode != "penalty",
        },
        "aggregate": {
            "best_energy": best_energy,
            "mean_energy": mean_energy,
            "theoretical_min_energy": theo_min,
            "energy_gap_to_min": (best_energy - theo_min
                                  if theo_min is not None else None),
            "valid_runs": valid_runs,
            "total_runs": NUM_RUNS,
            "success_rate": valid_runs / NUM_RUNS,
            "total_qpu_us": total_qpu_us,
            "total_wall_seconds": total_wall,
            "mean_qpu_us": total_qpu_us / NUM_RUNS,
            "mean_wall_seconds": total_wall / NUM_RUNS,
        },
        "per_run": runs,
        "best_solution": {
            f"{x},{y}": int(c) for (x, y), c in best_solution.items()
        },
        "best_violations": best_violations,
    }
    (RUN_DIR / "summary.json").write_text(
        json.dumps(summary, indent=2), encoding="utf-8")

    analysis = analyze_runs(runs, best_energy)
    (RUN_DIR / "analysis.json").write_text(
        json.dumps(analysis, indent=2), encoding="utf-8")

    print(f"\nGespeichert: {out}")
    print(f"Summary:     {RUN_DIR / 'summary.json'}")
    print(f"Analysis:    {RUN_DIR / 'analysis.json'}")


if __name__ == "__main__":
    main()

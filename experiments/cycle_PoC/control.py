"""Zyklus-PoC, Kontrollmessung: Basis-QUBO vs. QUBO mit Zyklus-Term.

Frage: Beseitigt der Zyklus-Term die Zyklen wirklich, oder wirkt eine
CEGAR-Iteration nur wie ein weiterer Sample-Aufruf? Deshalb bekommen beide
QUBOs gleich viele Reads (verschiedene Seeds bzw. QPU-Aufrufe, abwechselnd).

Verbotene Zyklen = alle echten Zyklen aller Zyklus-Grundzustaende der Instanz
(SAT-Aufzaehlung), also der Endzustand einer konvergierten CEGAR-Schleife.

Gezaehlt (pro QUBO, per num_occurrences; nur Zaehler, keine Statistik):
  M0  Reads, die einen der VERBOTENEN Zyklen enthalten (beliebige Energie)
      -> Hauptmetrik; zusaetzlich Reads mit irgendeinem echten Zyklus und mit
      Zyklus-Meldung des Verifiers (zaehlt Bruchstuecke mit, nur zur Info)
  M1  Reads mit gueltiger Loesung
  M2  gueltige Reads unter den Reads bei E_min (dazu: zyklisch, relaxiert)

Aufruf:
  python control.py [instance_path] [--qubo=cell|edge] [--solver=sa|qa]
                    [--reads=N] [--batch=N] [--annealing_time_us=T] [--mock-qpu]
  Default: data/6x5/normal/v1.py, cell, SA 2000 Reads in Batches zu 100
           (QA: 10000 Reads in Aufrufen zu 1000, 400 us).
Output (results/cycle_PoC/<size>/<instance>/control_<enc>_<solver>[_mock]/<ts>/):
  - summary.json
"""
import os
import sys
import time
from datetime import datetime, date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "src"))
import final_experiment  # noqa: E402,F401  (setzt die Modulpfade)
from final_experiment import config as C  # noqa: E402
from final_experiment.model import (load_instance, preprocess, Model,  # noqa: E402
                                    to_bqm, solve_sat_quiet)
from qubo import add_cycle_penalty  # noqa: E402
from ground_states import enumerate_ground_states  # noqa: E402
from experiment_utils import parse_cli, lib_version  # noqa: E402
from dwave.samplers import SimulatedAnnealingSampler  # noqa: E402

from run import evaluate_sampleset, embed_best, chain_lengths  # noqa: E402

DEFAULT_INSTANCE = "data/6x5/normal/v1.py"
DEFAULTS = {"sa": {"reads": 2000, "batch": C.SA_NUM_READS},
            "qa": {"reads": 10000, "batch": C.QA_NUM_READS}}
SEED_BASE = {"base": 5000, "term": 6000}      # SA-Seeds pro Batch: Basis + b


def forbidden_cycles(inst, encoding, allowed):
    """Alle verschiedenen echten Zyklen aller Zyklus-Grundzustaende."""
    census = enumerate_ground_states(inst, encoding, allowed, cap=C.CENSUS_CAP)
    cycles = {}
    for st in census["states"]:
        for c in st["cycles"]:
            cycles.setdefault((c["color"], frozenset(c["var_ids"])), c)
    return list(cycles.values()), census["counts"]


def main():
    _, overrides, positional = parse_cli(sys.argv[1:])
    mock = "--mock-qpu" in positional
    positional = [a for a in positional if not a.startswith("--")]
    rel = positional[0] if positional else DEFAULT_INSTANCE
    encoding = overrides.get("qubo", "cell")
    solver = overrides.get("solver", "sa")
    reads = int(overrides.get("reads", DEFAULTS[solver]["reads"]))
    batch = int(overrides.get("batch", DEFAULTS[solver]["batch"]))
    t_anneal = int(overrides.get("annealing_time_us", 400))
    n_batches = -(-reads // batch)

    inst = load_instance(rel)
    allowed = preprocess(inst)[0]
    ref = solve_sat_quiet(inst)[0]
    model = Model(inst, encoding, allowed)
    e_min = model.e_min(ref)
    cycles, census = forbidden_cycles(inst, encoding, allowed)
    if not cycles:
        sys.exit(f"[X] {rel} hat im {encoding}-Encoding keinen Zyklus-Grundzustand")

    # QUBO mit allen Zyklus-Termen (P = A, M_ros = 2P)
    Q, next_aux = dict(model.Q), list(model.next_aux)
    for c in cycles:
        add_cycle_penalty(Q, c["var_ids"], next_aux, C.cycle_penalty(encoding))
    bqms = {"base": model.bqm, "term": to_bqm(Q, inst, encoding)}
    targets = {(c["color"], frozenset(c["var_ids"])) for c in cycles}

    tag = f"control_{encoding}_{solver}{'_mock' if mock and solver == 'qa' else ''}"
    run_dir = (ROOT / "results" / "cycle_PoC" / f"{inst.WIDTH}x{inst.HEIGHT}" /
               Path(rel).stem / tag / datetime.now().strftime("%Y-%m-%d_%H-%M-%S"))
    run_dir.mkdir(parents=True, exist_ok=True)
    print(f"Instanz {rel}, {encoding}/{solver.upper()}, E_min={e_min}, "
          f"{len(cycles)} verbotene Zyklen (r={[c['r'] for c in cycles]})")
    print(f"Je QUBO {reads} Reads in {n_batches} Batches zu {batch} -> {run_dir}")

    # QA: Sampler, je QUBO ein Embedding (das Term-QUBO hat Kaskaden-Aux)
    base = qpu_solver = None
    embeddings = {}
    if solver == "qa":
        from final_experiment import budget
        from final_experiment.embed import make_base_sampler, reembed_warm
        from dwave.embedding.chain_strength import uniform_torque_compensation
        from sampling import make_sampler
        token = os.environ.get("DWAVE_API_TOKEN")
        if not mock:
            budget.check_valid()
            if not token:
                sys.exit("[X] DWAVE_API_TOKEN ist nicht gesetzt.")
        base = make_base_sampler(mock, token)
        qpu_solver = "MockDWaveSampler" if mock else base.solver.name
        emb, seed = embed_best(bqms["base"], base.edgelist)
        if emb is None:
            sys.exit("[X] Kein Embedding gefunden")
        embeddings["base"] = (emb, seed)
        emb_t, _ = reembed_warm(bqms["term"], emb, base.edgelist, seed)
        if emb_t is None:
            sys.exit("[X] Kein Embedding fuer das Term-QUBO gefunden")
        embeddings["term"] = (emb_t, seed)
        for k, (e, _) in embeddings.items():
            print(f"  Embedding {k}: {chain_lengths(e)}")

    batches = {"base": [], "term": []}
    t_start = time.time()
    for b in range(n_batches):
        n = min(batch, reads - b * batch)
        for kind in ("base", "term"):          # abwechselnd gegen Drift
            bqm = bqms[kind]
            t0 = time.time()
            rec = {"batch": b, "num_reads_requested": n}
            if solver == "sa":
                seed = SEED_BASE[kind] + b
                ss = SimulatedAnnealingSampler().sample(
                    bqm, num_reads=n, num_sweeps=C.SA_NUM_SWEEPS, seed=seed)
                rec["seed"] = seed
            else:
                emb = embeddings[kind][0]
                cs = float(uniform_torque_compensation(
                    bqm.spin, prefactor=C.PARAMS[encoding]["cs_prefactor"]))
                ss = make_sampler(base, emb, {}).sample(
                    bqm, num_reads=n, annealing_time=t_anneal, chain_strength=cs,
                    auto_scale=True, answer_mode="raw")
                ss.resolve()
                timing = dict(ss.info.get("timing", {}))
                qpu_us = int(timing.get("qpu_access_time", 0))
                if not mock:
                    budget.update(qpu_us, qpu_solver, run_dir, note="cycle_PoC control")
                rec.update({"chain_strength": cs, "qpu_access_us": qpu_us,
                            "timing": timing, "problem_id": ss.info.get("problem_id")})
            ev = evaluate_sampleset(inst, encoding, bqm, ss, e_min, allowed,
                                    model.var_of, model.n_logical, targets)
            ev.pop("_cycles")
            ev.pop("_best_board")
            ev.pop("ground_state_reads")
            rec.update(ev)
            rec["wall_seconds"] = time.time() - t0
            batches[kind].append(rec)
        print(f"  Batch {b + 1}/{n_batches}: " + "  |  ".join(
            f"{k}: verbotener Zyklus {batches[k][-1]['reads_with_forbidden_cycle']}, "
            f"gueltig {batches[k][-1]['reads_valid']}" for k in ("base", "term")))

    totals = {}
    for kind, recs in batches.items():
        tot = {"num_reads": sum(r["num_reads"] for r in recs)}
        for f in ("reads_with_forbidden_cycle", "reads_valid",
                  "reads_with_genuine_cycle", "reads_with_cycle_violation",
                  "n_reads_at_E_min"):
            tot[f] = sum(r[f] for r in recs)
        for cls in ("valid", "cyclic", "relaxed"):
            tot[f"reads_at_E_min_{cls}"] = sum(r["reads_at_E_min"][cls] for r in recs)
        totals[kind] = tot
    print("\nGesamt (ohne Term = base, mit Term = term):")
    for kind, tot in totals.items():
        print(f"  {kind}: {tot}")

    summary = {
        "metadata": {
            "experiment_name": f"cycle_PoC_control_{Path(rel).stem}_{encoding}_{solver}",
            "date": str(date.today()),
            "timestamp": datetime.now().isoformat(timespec="seconds"),
            "source_module": "experiments/cycle_PoC/control.py",
            "solver": "SimulatedAnnealing" if solver == "sa" else "QuantumAnnealing",
            "qpu_solver": qpu_solver, "mock_qpu": mock,
            "library_versions": {p: lib_version(p) for p in (
                "dimod", "dwave-samplers", "dwave-system", "minorminer", "python-sat")},
        },
        "instance": rel, "encoding": encoding, "E_min": e_min,
        "ground_state_census": census,
        "forbidden_cycles": [{"color": c["color"], "r": c["r"], "cells": c["cells"]}
                             for c in cycles],
        "hyperparameters": {**C.PARAMS[encoding], "P": C.cycle_penalty(encoding),
                            "M_ros": 2 * C.cycle_penalty(encoding),
                            "reads_per_qubo": reads, "batch": batch,
                            "sa_num_sweeps": C.SA_NUM_SWEEPS if solver == "sa" else None,
                            "annealing_time_us": t_anneal if solver == "qa" else None,
                            "sa_seed_base": SEED_BASE if solver == "sa" else None},
        "qubo_size": {k: {"variables": v.num_variables,
                          "quadratic_terms": v.num_interactions} for k, v in bqms.items()},
        "embeddings": {k: {**chain_lengths(e), "seed": s}
                       for k, (e, s) in embeddings.items()},
        "totals": totals,
        "batches": batches,
        "total_wall_seconds": time.time() - t_start,
    }
    import json
    (run_dir / "summary.json").write_text(json.dumps(summary, indent=2, default=float),
                                          encoding="utf-8")
    print(f"\nSummary: {run_dir / 'summary.json'}")


if __name__ == "__main__":
    main()

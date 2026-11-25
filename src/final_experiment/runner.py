"""Run-Semantik (Abschnitt 7) fuer SA und QA: korrigierte CEGAR-Schleife.

Ein Run = ein unabhaengiger Loeseversuch fuer (Instanz, Arm):
  fuer it = 1 .. 5:
      ein Sample-Aufruf (QA 1000 Reads, SA 100 Reads; config.QA_NUM_READS / SA_NUM_READS)
      Energien ALLER Reads auf dem logischen BQM; Reads per num_occurrences
      G = verschiedene Reads mit E <= E_min + eps
      G leer                      -> no_ground_state (kein Retry)
      ein Read in G gueltig       -> solved
      echte Zyklen in G gefunden  -> je Zyklus ein H_cycle-Term, naechste Iteration
      sonst                       -> ground_state_invalid_no_cycle
  -> cegar_exhausted
BUG-Abbrueche: E < E_min - eps; Cell-Read bei E_min mit Nicht-Zyklus-Verletzung;
Edge-Read bei E_min mit Coverage/Endpunkt-Verletzung; gueltiges Board != Referenz
(Loesung ist eindeutig); E_min aendert sich durch einen Zyklus-Term; BQM-Hash
weicht vom Preflight ab.
"""
import os
import socket
import time
import traceback

import numpy as np
from dwave.samplers import SimulatedAnnealingSampler

from qubo import add_cycle_penalty, reconstruct
from qubo.cycles import find_genuine_cycles
from benchmark_stats import categorize_violations
from solution_verifier import verify

from .config import (ROOT, PARAMS, GS_EPS, CEGAR_MAX_ITER, SA_NUM_READS,
                     SA_NUM_SWEEPS, QA_NUM_READS, QA_RETRIES,
                     QA_BACKOFF_S, cycle_penalty, sa_seed)
from .io import BugAbort, now_iso, write_gz_json, atomic_write_json, sha256_text, dumps
from .model import (load_instance, preprocess, Model, to_bqm, restrict,
                    bqm_size, bqm_sha256, board_to_grid, grid_to_board)

MAX_GS_LISTED = 50


def _grid(board, inst):
    return board_to_grid(board, inst)


def evaluate(inst, encoding, bqm, ss, e_min, allowed, var_of, n_logical, ref,
             unique):
    """Wertet einen SampleSet aus (alle Reads). -> (ev, zyklen, best_board,
    best_viol, stage_timings)"""
    tm = {"decode_s": 0.0, "verify_s": 0.0, "find_cycles_s": 0.0}
    order = list(ss.variables)
    samples = ss.record.sample
    energies = np.asarray(bqm.energies((samples, order)), dtype=float)
    occ = np.asarray(ss.record.num_occurrences, dtype=int)
    n_reads = int(occ.sum())
    if (energies < e_min - GS_EPS).any():
        i = int(energies.argmin())
        raise BugAbort("Read mit Energie unter E_min", {
            "energy": float(energies[i]), "E_min": e_min,
            "sample": dict(zip(map(int, order), map(int, samples[i])))})
    logical_idx = [j for j, v in enumerate(order) if v < n_logical]
    distinct = {}
    for i in np.where(energies <= e_min + GS_EPS)[0]:
        key = samples[i, logical_idx].tobytes()
        if key in distinct:
            distinct[key]["occ"] += int(occ[i])
        else:
            distinct[key] = {"occ": int(occ[i]), "row": int(i)}

    by_class = {"valid": 0, "cyclic": 0, "relaxed": 0}
    states = {"valid": 0, "cyclic": 0, "relaxed": 0}
    relax_reads, cycles, gs_list = 0, {}, []
    for d in distinct.values():
        sample = dict(zip(order, (int(b) for b in samples[d["row"]])))
        t0 = time.perf_counter()
        board = reconstruct(inst, sample, encoding=encoding, allowed=allowed)
        t1 = time.perf_counter()
        viol = verify(inst, board)
        cats = categorize_violations(viol)
        t2 = time.perf_counter()
        tm["decode_s"] += t1 - t0
        tm["verify_s"] += t2 - t1
        cyc = []
        dump = {"encoding": encoding, "violations": viol, "board": _grid(board, inst),
                "sample": {int(k): v for k, v in sample.items()}}
        if not viol:
            cls = "valid"
            if unique and any(board.get(p) != c for p, c in ref.items()):
                raise BugAbort("Gueltiges Board != eindeutige Referenzloesung", dump)
        else:
            t3 = time.perf_counter()
            cyc = find_genuine_cycles(inst, encoding, board=board, sample=sample,
                                      var_of=var_of)
            tm["find_cycles_s"] += time.perf_counter() - t3
            if encoding == "cell":
                if cats["coverage"] or cats["endpoint"] or cats["degree"] \
                        or cats["other"] or not cyc:
                    raise BugAbort("Cell-Read bei E_min mit Nicht-Zyklus-Verletzung",
                                   dump)
            else:
                if cats["coverage"] or cats["endpoint"] or cats["other"] \
                        or (not cyc and not cats["degree"]):
                    raise BugAbort("Edge-Read bei E_min mit Coverage-/Endpunkt-"
                                   "Verletzung", dump)
            cls = "cyclic" if cyc else "relaxed"
        if cats["degree"]:
            relax_reads += d["occ"]
        by_class[cls] += d["occ"]
        states[cls] += 1
        for c in cyc:
            cycles.setdefault((c["color"], frozenset(c["var_ids"])), c)
        if len(gs_list) < MAX_GS_LISTED:
            gs_list.append({"occurrences": d["occ"], "class": cls,
                            "violation_categories": cats,
                            "cycles": [{"color": c["color"], "r": c["r"],
                                        "cells": c["cells"]} for c in cyc]})

    bi = int(energies.argmin())
    best_sample = dict(zip(order, (int(b) for b in samples[bi])))
    best_board = reconstruct(inst, best_sample, encoding=encoding, allowed=allowed)
    best_viol = verify(inst, best_board)
    expanded = np.repeat(energies, occ)
    n_gs = sum(d["occ"] for d in distinct.values())
    ev = {
        "num_reads": n_reads,
        "energies": {"min": float(expanded.min()), "mean": float(expanded.mean()),
                     "median": float(np.median(expanded)),
                     "max": float(expanded.max()), "std": float(expanded.std())},
        "E_best": float(energies.min()),
        "n_reads_at_E_min": n_gs,
        "p_gs": n_gs / n_reads if n_reads else 0.0,
        "n_distinct_ground_states": len(distinct),
        "n_valid_ground_states": states["valid"],
        "n_cyclic_ground_states": states["cyclic"],
        "n_relaxed_ground_states": states["relaxed"],
        "reads_at_E_min_by_class": by_class,
        "relaxation_violation_at_ground_state": relax_reads,
        "best_read_valid": not best_viol,
        "best_read_violations": categorize_violations(best_viol),
        "ground_state_reads": gs_list,
    }
    return ev, list(cycles.values()), best_board, best_viol, tm


def cegar_run(spec, inst, model, ref, sample_fn):
    """Gemeinsame CEGAR-Schleife fuer SA und QA."""
    enc = model.encoding
    rec_inst = spec["instance"]
    e_min = spec["E_min"]
    P = cycle_penalty(enc)
    Q, next_aux, cascades = dict(model.Q), list(model.next_aux), []
    iterations, status, gs_reached = [], "cegar_exhausted", False
    best_board, best_viol = None, None
    run_dir = spec["run_dir"]
    for it in range(1, spec["max_iter"] + 1):
        tb = time.perf_counter()
        bqm = model.bqm if it == 1 else to_bqm(Q, inst, enc)
        build_s = time.perf_counter() - tb
        if it == 1 and bqm_sha256(bqm) != spec["bqm_sha256"]:
            raise BugAbort("BQM weicht vom Preflight-BQM ab",
                           {"instance": rec_inst["id"], "encoding": enc})
        size_before = bqm_size(bqm, model.n_logical)
        ts = time.perf_counter()
        ss, extra = sample_fn(bqm, it)
        sample_s = time.perf_counter() - ts
        ev, cycles, best_board, best_viol, tm = evaluate(
            inst, enc, bqm, ss, e_min, model.allowed, model.var_of,
            model.n_logical, ref, rec_inst.get("unique_solution", False))
        raw_rel = (f"raw/{spec['arm']}/{rec_inst['id']}/{_tag(spec)}"
                   f"run{spec['run_index']}_it{it}.json.gz")
        write_gz_json(run_dir / raw_rel, ss.to_serializable())
        itrec = {"it": it, **extra, **ev, "qubo_size_before": size_before,
                 "stage_timings": {"build_s": build_s, "sample_s": sample_s,
                                   "unembed_s": None, **tm},
                 "raw_file": raw_rel, "cycles_found": []}
        gs_reached = gs_reached or ev["n_reads_at_E_min"] > 0
        iterations.append(itrec)
        if ev["n_valid_ground_states"] > 0:
            status = "solved"
            break
        if ev["n_reads_at_E_min"] == 0:
            status = "no_ground_state"
            break
        if not cycles:
            status = "ground_state_invalid_no_cycle"
            break
        for c in cycles:
            a0 = next_aux[0]
            add_cycle_penalty(Q, c["var_ids"], next_aux, P)
            aux_ids = list(range(a0, next_aux[0]))
            cascades.append((c["var_ids"], aux_ids))
            itrec["cycles_found"].append({"color": c["color"], "r": c["r"],
                                          "cells": c["cells"], "edges": c["edges"],
                                          "aux_added": len(aux_ids)})
        new_bqm = to_bqm(Q, inst, enc)
        e_ref = new_bqm.energy(restrict(model.board_sample(ref, cascades), new_bqm))
        if abs(e_ref - e_min) > GS_EPS:
            raise BugAbort("E_min aendert sich durch einen Zyklus-Term",
                           {"E_ref": e_ref, "E_min": e_min})
        itrec["qubo_size_after"] = bqm_size(new_bqm, model.n_logical)
    return {"status": status, "success": status == "solved",
            "ground_state_reached": gs_reached, "iterations": iterations,
            "cegar_iterations_used": len(iterations),
            "cycle_terms_added": sum(len(i["cycles_found"]) for i in iterations),
            "best_board": _grid(best_board, inst) if best_board else None,
            "best_board_violations": best_viol}


def _tag(spec):
    """Praefix der Rohdatei: QA mit Annealing-Zeit, SA ohne."""
    t = spec.get("annealing_time_us")
    return f"T{t}_" if t is not None else ""


def _header(spec, solver):
    rec = spec["instance"]
    return {"instance": rec["id"], "arm": spec["arm"], "solver": solver,
            "encoding": spec["encoding"], "run_index": spec["run_index"],
            "annealing_time_us": spec.get("annealing_time_us"),
            "seed": sa_seed(spec["run_index"], 1) if solver == "SA" else None,
            "E_min": spec["E_min"], "eps": GS_EPS,
            "host": socket.gethostname(),
            "slurm_job_id": os.environ.get("SLURM_JOB_ID"),
            "timestamp_start": now_iso()}


def _error_record(head, exc):
    return {**head, "status": "error", "success": False,
            "ground_state_reached": False, "iterations": [],
            "error": {"type": type(exc).__name__, "message": str(exc),
                      "traceback": traceback.format_exc()},
            "timestamp_end": now_iso()}


def _setup(spec):
    rec = spec["instance"]
    inst = load_instance(rec["path"])
    allowed = preprocess(inst)[0]
    model = Model(inst, spec["encoding"], allowed)
    ref = grid_to_board(rec["reference_solution"])
    return inst, model, ref


def sa_job(spec):
    """Worker: ein SA-Run. -> Record oder {"bug": ...}."""
    head = _header(spec, "SA")
    try:
        inst, model, ref = _setup(spec)
        sampler = SimulatedAnnealingSampler()

        def sample_fn(bqm, it):
            seed = sa_seed(spec["run_index"], it)
            t0, c0 = time.perf_counter(), time.process_time()
            ss = sampler.sample(bqm, num_reads=SA_NUM_READS,
                                num_sweeps=SA_NUM_SWEEPS, seed=seed)
            return ss, {"seed": seed, "num_reads_requested": SA_NUM_READS,
                        "num_sweeps": SA_NUM_SWEEPS,
                        "cpu_time_s": time.process_time() - c0,
                        "wall_time_s": time.perf_counter() - t0}

        res = cegar_run(spec, inst, model, ref, sample_fn)
        return {**head, **res, "error": None, "timestamp_end": now_iso()}
    except BugAbort as e:
        return {"bug": {"message": str(e), "dump": e.dump, "record": head}}
    except Exception as e:
        return _error_record(head, e)


def _with_retries(fn, log):
    """4 Versuche mit exponentiellem Backoff gegen Netzwerk-/Cloud-Fehler."""
    import requests.exceptions as rex
    from dwave.cloud import exceptions as dex
    transient = (rex.ConnectionError, rex.Timeout, rex.ChunkedEncodingError,
                 ConnectionError, TimeoutError, dex.RequestTimeout,
                 dex.PollingTimeout, dex.SolverOfflineError)
    for attempt in range(1, QA_RETRIES + 1):
        try:
            return fn(), attempt
        except transient as e:
            if attempt == QA_RETRIES:
                raise
            wait = QA_BACKOFF_S * 2 ** (attempt - 1)
            log(f"      [!] D-Wave-Fehler {type(e).__name__}: Retry "
                f"{attempt}/{QA_RETRIES - 1} in {wait:.0f} s")
            time.sleep(wait)


def qa_run(spec, base, embedding, emb_seed, edgelist, sinfo, on_call, log):
    """Ein QA-Run (Hauptprozess, sequentiell). on_call(qpu_us) bucht die
    QPU-Zeit (Tracker + Fortschritt)."""
    from dwave.embedding.chain_strength import uniform_torque_compensation
    from sampling import make_sampler
    from .embed import reembed_warm, chain_stats

    head = _header(spec, "QA")
    try:
        inst, model, ref = _setup(spec)
        state = {"emb": embedding}
        cs_pref = PARAMS[spec["encoding"]]["cs_prefactor"]

        def sample_fn(bqm, it):
            extra = {}
            if it > 1:
                emb, meta = reembed_warm(bqm, state["emb"], edgelist, emb_seed)
                if emb is None:
                    raise RuntimeError("CEGAR-Re-Embedding fehlgeschlagen")
                state["emb"] = emb
                extra["reembedding"] = {k: v for k, v in meta.items()
                                        if k != "chain_lengths"}
                atomic_write_json(
                    spec["run_dir"] / "raw" / spec["arm"] / spec["instance"]["id"]
                    / f"{_tag(spec)}run{spec['run_index']}_it{it}_embedding.json",
                    {str(v): c for v, c in emb.items()})
            # Wie im Thesis-Tuning: FixedEmbeddingComposite wertet die
            # Chain-Strength-Funktion auf der SPIN-Form des BQM aus (embed_bqm
            # mit smear_vartype=SPIN). Auf der BINARY-Form waere der Wert 4x
            # zu gross (J = Q/4).
            cs = float(uniform_torque_compensation(bqm.spin, prefactor=cs_pref))
            sampler = make_sampler(base, state["emb"], {})
            t0 = time.perf_counter()

            def call():
                ss = sampler.sample(bqm, num_reads=QA_NUM_READS,
                                    annealing_time=spec["annealing_time_us"],
                                    chain_strength=cs, auto_scale=True,
                                    answer_mode="raw", chain_break_fraction=True)
                ss.resolve()
                return ss

            ss, attempts = _with_retries(call, log)
            wall = time.perf_counter() - t0
            timing = dict(ss.info.get("timing", {}))
            qpu_us = int(timing.get("qpu_access_time", 0))
            try:
                on_call(qpu_us)
            except Exception as e:
                # Das QPU-Ergebnis ist bezahlt und darf nicht verloren gehen; die
                # QPU-Zeit steht ohnehin im Record (timing) und laesst sich
                # nachbuchen.
                log(f"      [!] QPU-Zeit nicht verbucht ({type(e).__name__}: {e})")
                extra["budget_booking_failed"] = True
            st = chain_stats(state["emb"])
            names = ss.record.dtype.names
            cbf = (ss.record.chain_break_fraction if "chain_break_fraction" in names
                   else np.zeros(len(ss.record)))
            extra.update({
                "num_reads_requested": QA_NUM_READS,
                "annealing_time_us": spec["annealing_time_us"],
                "chain_strength": cs, "chain_strength_prefactor": cs_pref,
                "chain_break_fraction_mean": float(np.mean(cbf)),
                "chain_break_fraction_max": float(np.max(cbf)),
                "embedding_sha256": sha256_text(dumps(sorted(
                    (int(v), sorted(map(int, c))) for v, c in state["emb"].items()))),
                "embedding_max_chain": st["max_chain_length"],
                "embedding_physical_qubits": st["physical_qubits"],
                "timing": timing, "qpu_access_time_us": qpu_us,
                "wall_time_s": wall, "network_overhead_s": wall - qpu_us / 1e6,
                "solver_id": sinfo["solver_id"], "graph_id": sinfo["graph_id"],
                "solver_properties_sha256": sinfo.get("properties_sha256"),
                "problem_id": ss.info.get("problem_id"), "attempts": attempts})
            return ss, extra

        res = cegar_run(spec, inst, model, ref, sample_fn)
        return {**head, **res, "error": None, "timestamp_end": now_iso()}
    except BugAbort:
        raise
    except Exception as e:
        return _error_record(head, e)

"""Records der Experimente -> Tabellenzeilen.

Jedes Feld eines Records wird entweder in eine Spalte des Schemas geflattet
(verschachtelte Dicts mit '_' verbunden) oder steht ausdruecklich in DROPPED
(mit Grund). Alles andere ist ein UnknownField und bricht den Build ab.
"""
import json
import math
from collections import defaultdict
from pathlib import Path

import numpy as np

from final_experiment.analyze import aggregate_cell, tts99
from final_experiment.io import dumps, sha256_text
from final_experiment.model import load_instance

from . import config as C
from .schema import TABLES, columns

# Felder, die als JSON-Text gespeichert werden (nicht weiter geflattet)
JSON_KEYS = {"best_board", "best_board_violations", "error", "ground_state_reads",
             "cycles_found", "cycles_added", "events", "cycles", "chain_length_histogram",
             "color_hex", "validation_problems", "duplicates_other_categories",
             "uniqueness_witness_cell", "reference_solution"}

# Felder, die bewusst nicht als eigene Spalte gespeichert werden
DROPPED = {
    "iterations": "eigene Tabelle iterations",
    "cegar": "Spalten cegar_* in cycle_runs, Iterationen in iterations",
    "control": "Spalten control_* in cycle_runs, Iterationen in iterations",
    "trigger": "Spalten trigger_* in cycle_runs",
    "trigger_instance": "gleich instance (geprueft)",
    "trigger_arm": "gleich arm (geprueft)",
    "trigger_run_index": "gleich run_index (geprueft)",
    "trigger_annealing_time_us": "gleich annealing_time_us (geprueft)",
    "base_energies_min": "gleich base_energy_min aus den Rohdaten (geprueft)",
    "base_energies_mean": "gleich base_energy_mean aus den Rohdaten (geprueft)",
}


class UnknownField(Exception):
    pass


class DataError(Exception):
    """Daten widersprechen sich (Record vs. Record oder Record vs. Rohdaten)."""


def flatten(d, prefix=""):
    out = {}
    for k, v in d.items():
        name = f"{prefix}{k}"
        if isinstance(v, dict) and k not in JSON_KEYS:
            out.update(flatten(v, name + "_"))
        else:
            out[name] = v
    return out


def take(table, flat, extra=None, rename=None):
    """Zeile aus geflatteten Feldern; unbekannte Felder -> UnknownField."""
    cols = set(columns(table))
    row = dict(extra or {})
    unknown = []
    for k, v in flat.items():
        k = (rename or {}).get(k, k)
        if k in DROPPED:
            continue
        if k not in cols:
            unknown.append(k)
            continue
        if k in row and row[k] != v and not (_nan(row[k]) and _nan(v)):
            raise DataError(f"{table}.{k}: Record {v!r} != {row[k]!r}")
        row[k] = v
    if unknown:
        raise UnknownField(f"{table}: Felder ohne Spalte im Schema: {sorted(unknown)}")
    return row


def _nan(v):
    return isinstance(v, float) and math.isnan(v)


def jl(path):
    return [json.loads(line) for line in open(path, encoding="utf-8") if line.strip()]


def emb_sha(emb):
    """Wie final_experiment.runner / cycle_static_local.core."""
    return sha256_text(dumps(sorted((int(v), sorted(map(int, c))) for v, c in emb.items())))


ARM_ORDER = {a: i for i, a in enumerate(C.ARMS)}
BRANCH_ORDER = {C.BASE: 0, "cegar": 1, "control": 2}


def run_sort_key(inst, arm, t, r):
    return (inst, ARM_ORDER[arm], -1 if t is None else t, r)


# ---------------------------------------------------------------- Quellen

class Sources:
    """Alle Records des Hauptlaufs und der Zyklus-Laeufe."""

    def __init__(self, cycle_runs=None, instances=None):
        self.base_dir = C.RESULTS / C.BASE_RUN
        self.cfg = json.loads((self.base_dir / "config.json").read_text(encoding="utf-8"))
        man = json.loads((self.base_dir / "manifest.json").read_text(encoding="utf-8"))
        self.manifest = man
        self.preflight = json.loads((self.base_dir / "preflight.json").read_text(encoding="utf-8"))
        keep = set(instances) if instances else None
        self.instances = [r for r in man["instances"] if keep is None or r["id"] in keep]
        if keep and len(self.instances) != len(keep):
            raise DataError(f"unbekannte Instanzen: {sorted(keep - {r['id'] for r in self.instances})}")
        ids = {r["id"] for r in self.instances}
        self.base_runs = {}
        for arm in self.cfg["arms"]:
            for rec in jl(self.base_dir / f"runs_{arm}.jsonl"):
                if rec["instance"] in ids:
                    k = (rec["instance"], arm, rec.get("annealing_time_us"), rec["run_index"])
                    if k in self.base_runs:
                        raise DataError(f"doppelter Basis-Run {k}")
                    self.base_runs[k] = rec
        self.cycle = {}
        seen = set()
        for cr in (cycle_runs or list(C.CYCLE_RUNS)):
            d = C.RESULTS / C.cycle_dir(cr) / cr
            cfg = json.loads((d / "config.json").read_text(encoding="utf-8"))
            if Path(cfg["base_run"]).name != Path(C.BASE_RUN).name:
                raise DataError(f"{cr}: Basislauf {cfg['base_run']} ist nicht {C.BASE_RUN}")
            if not set(C.cycle_arms(cr)) <= set(cfg["arms"]):
                raise DataError(f"{cr}: Arme {C.cycle_arms(cr)} fehlen im Lauf")
            temp = "base" if str(cfg.get("sa_beta_range", "")).startswith("fest") else "auto"
            rule = "fixed" if str(cfg.get("iteration_rule", "")).startswith("fixed") else "with_cegar"
            variant = C.variant_of(cfg)
            if variant not in C.VARIANTS:
                raise DataError(f"{cr}: unbekannte Variante {variant}")
            for arm in C.cycle_arms(cr):
                if (variant, arm) in seen:
                    raise DataError(f"{cr}: Variante {variant}, Arm {arm} doppelt")
                seen.add((variant, arm))
            recs = {}
            for arm in C.cycle_arms(cr):
                for rec in jl(d / f"runs_{arm}.jsonl"):
                    if rec["instance"] in ids:
                        k = (rec["instance"], arm, rec.get("annealing_time_us"), rec["run_index"])
                        if k in recs:
                            raise DataError(f"{cr}: doppelter Run {k}")
                        recs[k] = rec
            self.cycle[cr] = {"dir": d, "cfg": cfg, "sa_temperature": temp,
                              "iteration_rule": rule, "variant": variant,
                              "primary": variant == C.PAPER_VARIANT, "runs": recs}

    def rel(self, run_dir, path):
        """Pfad relativ zu results/ (fuer raw_file, embedding_file)."""
        return f"{Path(run_dir).relative_to(C.RESULTS).as_posix()}/{path}" if path else None


# ---------------------------------------------------------------- Zeilen

def instance_rows(src):
    rows = []
    for rec in src.instances:
        flat = flatten({k: v for k, v in rec.items() if k not in ("id", "qubo", "embedding")})
        path = C.RESULTS.parent / rec["path"]
        text = path.read_text(encoding="utf-8").replace("\r\n", "\n")
        if sha256_text(text) != rec["sha256"]:
            raise DataError(f"{rec['id']}: Instanzdatei weicht vom Manifest ab")
        inst = load_instance(rec["path"])
        endpoints = {str(c): [list(p) for p in pts] for c, pts in sorted(inst.ENDPOINTS.items())}
        rows.append(take("instances", flat, extra={
            "instance": rec["id"], "endpoints": endpoints, "instance_source": text}))
    return rows


def _emb_file(src, inst, enc):
    p = src.base_dir / "embeddings" / f"{inst}__{enc}.json"
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None


def instance_arm_rows(src, models):
    """models[(inst, enc)] -> (inst_mod, Model, ref). Aggregate wie analyze.py."""
    rows = []
    params, cpen = src.cfg["params"], src.cfg["cycle_penalty_P"]
    groups = defaultdict(list)
    for (inst, arm, t, r), rec in src.base_runs.items():
        groups[(inst, arm, t)].append(rec)
    for (inst, arm, t), recs in sorted(groups.items(), key=lambda kv: run_sort_key(*kv[0], 0)):
        solver, enc = arm.split("_")
        man = next(r for r in src.instances if r["id"] == inst)
        pre = src.preflight["instances"][inst]["encodings"][enc]
        _, model, ref = models[(inst, enc)]
        sol = model.board_sample(ref)
        sv = sorted(int(v) for v in model.bqm.variables)
        bits = np.array([sol.get(v, 0) for v in sv], dtype=np.uint8)
        if abs(model.bqm.energy({v: sol.get(v, 0) for v in model.bqm.variables})
               - pre["E_min"]) > src.cfg["gs_eps"]:
            raise DataError(f"{inst}/{enc}: Loesung hat nicht E_min")
        row = {
            "instance": inst, "arm": arm, "annealing_time_us": t,
            "solver": solver.upper(), "encoding": enc,
            "A": params[enc]["A"], "B": params[enc]["B"], "M": params[enc]["M"],
            "cs_prefactor": params[enc]["cs_prefactor"] if solver == "qa" else None,
            "cycle_penalty_P": cpen[enc], "E_min": pre["E_min"],
            "qubo_variable_reduction_pct": man["qubo"][enc]["variable_reduction_pct"],
            "bqm_sha256": pre["bqm_sha256"],
            "preflight_check3_reference_energy": pre["check3_reference_energy"],
            "preflight_check5_round_trip": pre["check5_round_trip"],
            "n_logical": model.n_logical,
            "solution_variables": sv, "solution_packed": np.packbits(bits).tobytes(),
        }
        for k, v in pre["check4_census"].items():
            row[f"census_{k}"] = v
        for stage, pre_k in (("before_preprocessing", "qubo_before"),
                             ("after_preprocessing", "qubo_after")):
            for k, v in man["qubo"][enc][stage].items():
                row[f"{pre_k}_{k}"] = v
        for k, v in pre["size"].items():
            if row[f"qubo_after_{k}"] != v:
                raise DataError(f"{inst}/{enc}: QUBO-Groesse Manifest != Preflight ({k})")
        if solver == "qa":
            ef = _emb_file(src, inst, enc)
            row["embeddable"] = bool(ef and ef["embeddable"])
            if row["embeddable"] != man["embedding"][enc]["embeddable"]:
                raise DataError(f"{inst}/{enc}: embeddable Manifest != Embedding-Datei")
            if row["embeddable"]:
                st = ef["stats"]
                row.update({"embedding_seed": ef["seed"], "embedding_sha256": emb_sha(ef["embedding"]),
                            "embedding_physical_qubits": st["physical_qubits"],
                            "embedding_max_chain_length": st["max_chain_length"],
                            "embedding_mean_chain_length": st["mean_chain_length"],
                            "embedding_median_chain_length": st["median_chain_length"],
                            "embedding_std_chain_length": st["std_chain_length"]})
        a = aggregate_cell(recs, solver.upper())
        row.update({"n_runs": a["n_runs"], "n_solved": a["n_solved"], "success_rate": a["success"],
                    "p_gs": a["p_gs"], "t_read_s": a["t_read"], "tts99_s": a["tts_qpu"],
                    "tts99_wall_s": a["tts_wall"], "arpd_best_pct": a["arpd"],
                    "chain_break_fraction_mean": a["cbf"],
                    "qpu_access_time_us_total": a["qpu_us"] if solver == "qa" else None})
        rows.append(take("instance_arm", {}, extra=row))
    return rows


def run_rows(src):
    rows, uid = [], {}
    for k in sorted(src.base_runs, key=lambda k: run_sort_key(*k)):
        rec = src.base_runs[k]
        uid[k] = len(rows)
        flat = flatten(rec)
        rows.append(take("runs", flat, extra={"run_uid": uid[k],
                                              "n_iterations": len(rec["iterations"])}))
    return rows, uid


def _iteration_row(src, flat, key, run_uid, cycle_run, run_dir, solver, enc, primary, temp,
                   rule=None, variant=None):
    inst, arm, t, r = key
    raw = flat.pop("raw_file", None)
    emb = flat.pop("embedding_file", None)
    check = {k: flat.pop(k) for k in ("base_energies_min", "base_energies_mean") if k in flat}
    extra = {"run_uid": run_uid, "instance": inst, "arm": arm, "annealing_time_us": t,
             "run_index": r, "cycle_run": cycle_run, "solver": solver, "encoding": enc,
             "primary": primary, "sa_temperature": temp if solver == "SA" else None,
             "iteration_rule": rule, "cycle_variant": variant,
             "raw_file": src.rel(run_dir, raw), "embedding_file": src.rel(run_dir, emb)}
    row = take("iterations", flat, extra=extra,
               rename={k: k.replace("qubo_size_before_", "qubo_size_")
                       for k in flat if k.startswith("qubo_size_before_")})
    row["_check"] = check     # Record-Werte, gegen die Rohdaten geprueft (keine Spalte)
    return row


def iteration_rows(src, run_uid):
    """Iterationen des Hauptlaufs (branch base, it 1) und aller Zyklus-Laeufe."""
    rows = []
    for k, rec in src.base_runs.items():
        solver, enc = rec["solver"], rec["encoding"]
        for it in rec["iterations"]:
            flat = flatten(it)
            if flat.get("annealing_time_us", k[2]) != k[2]:
                raise DataError(f"{k}: annealing_time_us Iteration != Run")
            flat["branch"] = C.BASE
            rows.append(_iteration_row(src, flat, k, run_uid[k], C.BASE, src.base_dir,
                                       solver, enc, True, "base"))
    for cr, c in src.cycle.items():
        for k, rec in c["runs"].items():
            for b in C.BRANCHES:
                for it in (rec.get(b) or {}).get("iterations", []):
                    flat = flatten(it)
                    if flat["branch"] != b:
                        raise DataError(f"{cr} {k}: Iteration im falschen Zweig")
                    rows.append(_iteration_row(src, flat, k, run_uid[k], cr, c["dir"],
                                               rec["solver"], rec["encoding"],
                                               c["primary"], c["sa_temperature"],
                                               c["iteration_rule"], c["variant"]))
    corder = {C.BASE: -1, **{cr: i for i, cr in enumerate(C.CYCLE_RUNS)}}
    rows.sort(key=lambda r: (run_sort_key(r["instance"], r["arm"], r["annealing_time_us"],
                                          r["run_index"]),
                             corder[r["cycle_run"]], BRANCH_ORDER[r["branch"]], r["it"]))
    for i, r in enumerate(rows):
        r["iteration_uid"] = i
    keys = [(r["run_uid"], r["cycle_run"], r["branch"], r["it"]) for r in rows]
    if len(set(keys)) != len(keys):
        raise DataError("doppelte Iterationsschluessel")
    return rows


def cycle_run_rows(src, run_uid):
    rows = []
    for cr, c in src.cycle.items():
        for k in sorted(c["runs"], key=lambda k: run_sort_key(*k)):
            rec = c["runs"][k]
            base = src.base_runs.get(k)
            if base is None or base["status"] != rec["base_status"]:
                raise DataError(f"{cr} {k}: kein passender gescheiterter Basis-Run")
            flat = flatten({x: v for x, v in rec.items() if x not in ("trigger", "cegar", "control")})
            trig = rec.get("trigger")
            if trig:
                for x in ("instance", "arm", "run_index", "annealing_time_us"):
                    if trig.get(x) != rec.get(x):
                        raise DataError(f"{cr} {k}: trigger.{x} != Run")
                flat.update(flatten(trig, "trigger_"))
            for b in C.BRANCHES:
                if rec.get(b):
                    flat.update(flatten({x: v for x, v in rec[b].items() if x != "iterations"},
                                        f"{b}_"))
            rows.append(take("cycle_runs", flat, extra={
                "run_uid": run_uid[k], "cycle_run": cr, "primary": c["primary"],
                "sa_temperature": c["sa_temperature"] if rec["solver"] == "SA" else None,
                "iteration_rule": c["iteration_rule"], "cycle_variant": c["variant"]}))
    return rows


def fill_base_lowest(iterations, cycle_rows):
    """Basis-Iteration: lowest_energy_reads_* aus dem Ausloeser (in allen
    Zyklus-Laeufen identisch, geprueft)."""
    trig = {}
    for row in cycle_rows:
        vals = {x: row[f"trigger_{x}"] for x in columns("iterations")
                if x.startswith("lowest_energy_reads_") and f"trigger_{x}" in row}
        if not vals or row.get("trigger_triggered") is None:
            continue
        old = trig.setdefault(row["run_uid"], vals)
        if old != vals:
            raise DataError(f"run_uid {row['run_uid']}: Ausloeser unterscheidet sich zwischen Laeufen")
    for it in iterations:
        if it["branch"] == C.BASE and it["run_uid"] in trig:
            it.update(trig[it["run_uid"]])


def finish_cycle_runs(cycle_rows, iterations):
    """Abgeleitete Spalten je Zweig aus den Iterationen (nach den Rohdaten)."""
    by = defaultdict(list)
    base_it = {}
    for it in iterations:
        if it["branch"] == C.BASE:
            base_it[it["run_uid"]] = it
        else:
            by[(it["run_uid"], it["cycle_run"], it["branch"])].append(it)
    for row in cycle_rows:
        if row["status"] != "done":
            continue
        e1 = base_it[row["run_uid"]]["base_energy_min"]
        if abs(e1 - row["trigger_lowest_energy_reads_E_lowest"]) > 1e-6:
            raise DataError(f"run_uid {row['run_uid']}: E_lowest des Ausloesers != Rohdaten")
        for b in C.BRANCHES:
            its = sorted(by[(row["run_uid"], row["cycle_run"], b)], key=lambda x: x["it"])
            if len(its) != row[f"{b}_iterations_used"]:
                raise DataError(f"run_uid {row['run_uid']} {b}: iterations_used passt nicht")
            solved = [x["it"] for x in its if x["solved"]]
            if bool(solved) != bool(row[f"{b}_success"]):
                raise DataError(f"run_uid {row['run_uid']} {b}: success passt nicht")
            qa = row["solver"] == "QA"
            row[f"{b}_solved_it"] = solved[0] if solved else None
            row[f"{b}_qpu_access_time_us_total"] = (sum(x["qpu_access_time_us"] for x in its)
                                                    if qa else None)
            row[f"{b}_cpu_time_s_total"] = None if qa else sum(x["cpu_time_s"] for x in its)
            # bis einschliesslich der eigenen ersten Loesung (ungeloest: alle Iterationen)
            upto = [x for x in its if not solved or x["it"] <= solved[0]]
            row[f"{b}_qpu_access_time_us_to_solve"] = (sum(x["qpu_access_time_us"] for x in upto)
                                                       if qa else None)
            row[f"{b}_cpu_time_s_to_solve"] = None if qa else sum(x["cpu_time_s"] for x in upto)
            walls = [x.get("wall_time_s") for x in its]
            row[f"{b}_wall_time_s_total"] = None if None in walls else sum(walls)
            row[f"{b}_best_base_energy"] = min([e1] + [x["base_energy_min"] for x in its])
            row[f"{b}_mean_base_energy"] = (float(np.mean([x["base_energy_mean"] for x in its]))
                                            if its else None)


def cycle_instance_arm_rows(cycle_rows, e_min):
    """Definitionen wie in der Auswertung von cycle_static_local:
    ARPD = (E - E_min)/|E_min|*100, Mittel ueber die ausgeloesten Runs;
    TTS99 = t_run * ln(0.01)/ln(1 - success)."""
    groups = defaultdict(list)
    for row in cycle_rows:
        groups[(row["instance"], row["arm"], row["annealing_time_us"], row["cycle_run"])].append(row)
    out = []
    corder = {cr: i for i, cr in enumerate(C.CYCLE_RUNS)}
    for (inst, arm, t, cr), rows in sorted(groups.items(), key=lambda kv: (
            run_sort_key(*kv[0][:3], 0), corder[kv[0][3]])):
        trig = [r for r in rows if r["status"] == "done"]
        em = e_min[(inst, arm.split("_")[1])]
        arpd = lambda e: (e - em) / abs(em) * 100  # noqa: E731
        c_ok = [bool(r["cegar_success"]) for r in trig]
        k_ok = [bool(r["control_success"]) for r in trig]
        row = {"instance": inst, "arm": arm, "annealing_time_us": t, "cycle_run": cr,
               "solver": rows[0]["solver"], "encoding": rows[0]["encoding"],
               "sa_temperature": rows[0]["sa_temperature"], "primary": rows[0]["primary"],
               "iteration_rule": rows[0]["iteration_rule"], "cycle_variant": rows[0]["cycle_variant"],
               "n_base_failed": len(rows), "n_no_trigger": len(rows) - len(trig),
               "n_triggered": len(trig), "n_cegar_solved": sum(c_ok), "n_control_solved": sum(k_ok),
               "n_both_solved": sum(a and b for a, b in zip(c_ok, k_ok)),
               "n_only_cegar": sum(a and not b for a, b in zip(c_ok, k_ok)),
               "n_only_control": sum(b and not a for a, b in zip(c_ok, k_ok)),
               "n_neither": sum(not a and not b for a, b in zip(c_ok, k_ok))}
        for s in ("no_cycle", "no_new_cycle", "exhausted", "reembed_failed"):
            row[f"n_cegar_{s}"] = sum(r["cegar_status"] == s for r in trig)
        if trig:
            row["mean_extra_iterations"] = float(np.mean([r["extra_iterations"] for r in trig]))
            row["mean_cycle_terms"] = float(np.mean([r["cegar_cycle_terms_total"] for r in trig]))
            for b, ok in (("cegar", c_ok), ("control", k_ok)):
                s = sum(ok) / len(ok)
                row[f"success_{b}"] = s
                row[f"arpd_best_{b}_pct"] = float(np.mean([arpd(r[f"{b}_best_base_energy"])
                                                           for r in trig]))
                means = [arpd(r[f"{b}_mean_base_energy"]) for r in trig
                         if r[f"{b}_mean_base_energy"] is not None]
                row[f"arpd_mean_{b}_pct"] = float(np.mean(means)) if means else None
                qa = row["solver"] == "QA"
                t_run = float(np.mean([(r[f"{b}_qpu_access_time_us_to_solve"] / 1e6) if qa
                                       else r[f"{b}_cpu_time_s_to_solve"] for r in trig]))
                row[f"t_run_{b}_s"] = t_run
                row[f"tts99_{b}_s"] = tts99(t_run, s)
        out.append(take("cycle_instance_arm", {}, extra=row))
    return out


def embedding_rows(src, iterations):
    rows, uses = {}, defaultdict(int)
    for it in iterations:
        if it.get("embedding_sha256"):
            uses[it["embedding_sha256"]] += 1
    for rec in src.instances:
        for enc in ("cell", "edge"):
            ef = _emb_file(src, rec["id"], enc)
            if not ef or not ef["embeddable"]:
                continue
            sha = emb_sha(ef["embedding"])
            rows[sha] = {"embedding_sha256": sha, "instance": rec["id"], "encoding": enc,
                         "origin": "base", "seed": ef["seed"],
                         "n_logical_variables": len(ef["embedding"]),
                         "physical_qubits": ef["stats"]["physical_qubits"],
                         "max_chain_length": ef["stats"]["max_chain_length"],
                         "chains": ef["embedding"], "per_seed": ef["per_seed"]}
    for it in iterations:
        f = it.get("embedding_file")
        if not f:
            continue
        emb = json.loads((C.RESULTS / f).read_text(encoding="utf-8"))
        sha = emb_sha(emb)
        if sha != it["embedding_sha256"]:
            raise DataError(f"{f}: Hash des Embeddings != Record")
        if sha not in rows:
            chains = [len(c) for c in emb.values()]
            rows[sha] = {"embedding_sha256": sha, "instance": it["instance"],
                         "encoding": it["encoding"], "origin": "reembedding", "first_file": f,
                         "n_logical_variables": len(emb), "physical_qubits": sum(chains),
                         "max_chain_length": max(chains), "chains": emb}
    for it in iterations:
        sha = it.get("embedding_sha256")
        if sha and sha not in rows:
            raise DataError(f"Embedding {sha[:12]} von iteration_uid {it['iteration_uid']} fehlt")
    out = []
    for sha in sorted(rows, key=lambda s: (rows[s]["instance"], rows[s]["encoding"],
                                           rows[s]["origin"] != "base", s)):
        r = rows[sha]
        r["n_uses"] = uses[sha]
        out.append(take("embeddings", {}, extra=r))
    return out


def run_best_from_iterations(runs, iterations):
    best = {it["run_uid"]: it for it in iterations if it["branch"] == C.BASE}
    cols = [c for c in columns("runs") if c.startswith("best_")
            and c not in ("best_board", "best_board_violations")]
    for r in runs:
        it = best.get(r["run_uid"])
        if it:
            for c in cols:
                r[c] = it[c]


assert set(DROPPED).isdisjoint({c for t in TABLES.values() for c, _, _ in t})

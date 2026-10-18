"""final_experiment - EIN Lauf fuer RQ1-RQ3: {cell, edge} x {SA, QA}.

Spezifikation (verbindlich): experiments/final_experiment/README.md.

Phasen (--phase, kommagetrennt oder "all"):
  env        Umgebung, Paketversionen, Git-Stand, Token/Solver pruefen
  dataset    Manifest bauen, validieren, Eindeutigkeit, Features, Duplikate
  preflight  harte Korrektheits-Gates (inkl. SAT-Grundzustands-Census)
  embed      Hardware-Graph holen, alle Embeddings parallel berechnen + cachen
  estimate   QPU-Budget-Schaetzung (Dry Run), Abbruch bei 1.5 x > Rest
  sa         Arme sa_cell, sa_edge (parallel, 1 Thread pro Prozess)
  qa         Arme qa_cell, qa_edge (sequentiell, stratifizierte Reihenfolge)
  finalize   alle Records zu summary.json zusammenfuehren (keine Statistik)

Aufruf:
  python experiments/final_experiment/run.py --smoke --phase=all
  python experiments/final_experiment/run.py --smoke --mock-qpu --phase=all
  python experiments/final_experiment/run.py --phase=all --workers=12
  python experiments/final_experiment/run.py --resume=<run_dir|timestamp> --phase=qa
Optionen: --arms=sa_cell,sa_edge,qa_cell,qa_edge  --num_runs=N  --workers=N
          --budget_s=S (verfuegbares QPU-Budget dieses Laufs; sonst Tracker)
          --instances=data/..,data/.. (nur mit --smoke oder --mock-qpu)

Token: nur aus der Umgebungsvariable DWAVE_API_TOKEN (nie geloggt).
Exit-Codes: 0 ok, 2 BUG-Abbruch, 3 Datenfehler, 4 Budget-Abbruch, 130 Strg+C.
"""
import os

for _v in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS"):
    os.environ[_v] = "1"

import argparse  # noqa: E402
import multiprocessing as mp  # noqa: E402
import platform  # noqa: E402
import socket  # noqa: E402
import subprocess  # noqa: E402
import sys  # noqa: E402
import time  # noqa: E402
import traceback  # noqa: E402
from datetime import datetime  # noqa: E402
from importlib.metadata import version, PackageNotFoundError  # noqa: E402
from pathlib import Path  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "src"))

import final_experiment  # noqa: E402,F401  (setzt die Modulpfade)
from final_experiment import config as C  # noqa: E402
from final_experiment import dataset as D  # noqa: E402
from final_experiment import preflight as PF  # noqa: E402
from final_experiment import embed as E  # noqa: E402
from final_experiment import estimate as ES  # noqa: E402
from final_experiment import runner as R  # noqa: E402
from final_experiment.io import (BugAbort, Log, Progress, now_iso,  # noqa: E402
                                 atomic_write_json, read_json, append_jsonl,
                                 read_jsonl, sha256_file, sha256_text, dumps,
                                 write_gz_json)
from final_experiment import budget  # noqa: E402

PHASES = ["env", "dataset", "preflight", "embed", "estimate", "sa", "qa",
          "finalize"]


class DataAbort(Exception):
    """Datenfehler (z.B. Duplikat im Benchmark, geaenderte Instanzdatei)."""


# ---------------------------------------------------------------------------
# Kontext
# ---------------------------------------------------------------------------
class Ctx:
    def __init__(self, args):
        self.args = args
        self.mock = args.mock_qpu
        self.smoke = args.smoke
        self.mode = "mock" if self.mock else ("smoke" if self.smoke else "main")
        if args.instances and not (self.smoke or self.mock):
            sys.exit("[X] --instances nur zusammen mit --smoke oder --mock-qpu")
        base = C.RESULTS_DIRS[self.mode]
        if args.resume:
            p = Path(args.resume)
            self.run_dir = p if p.is_absolute() or p.exists() else base / args.resume
            if not self.run_dir.exists():
                sys.exit(f"[X] Resume-Verzeichnis fehlt: {self.run_dir}")
        else:
            self.run_dir = base / datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
        self.run_dir = self.run_dir.resolve()
        self.run_dir.mkdir(parents=True, exist_ok=True)
        self.log = Log(self.run_dir)
        self.progress = Progress(self.run_dir, self.mode)
        self.arms = [a.strip() for a in args.arms.split(",") if a.strip()]
        if set(self.arms) - set(C.ARMS):
            sys.exit(f"[X] Unbekannte Arme: {set(self.arms) - set(C.ARMS)}")
        default_runs = C.SMOKE_NUM_RUNS if (self.smoke or self.mock) else C.NUM_RUNS
        self.num_runs = args.num_runs or default_runs
        self.workers = args.workers or int(os.environ.get(
            "SLURM_CPUS_PER_TASK", max(1, (os.cpu_count() or 2) - 1)))
        self.token = os.environ.get("DWAVE_API_TOKEN")
        self.config = self._config()

    def qa_arms(self):
        return [a for a in self.arms if a.startswith("qa_")]

    def sa_arms(self):
        return [a for a in self.arms if a.startswith("sa_")]

    def _config(self):
        path = self.run_dir / "config.json"
        new = {
            "created": now_iso(), "mode": self.mode, "smoke": self.smoke,
            "mock_qpu": self.mock, "num_runs": self.num_runs, "arms": self.arms,
            "instances_override": self.args.instances,
            "solver": C.SOLVER_NAME, "params": C.PARAMS,
            "cycle_penalty_P": {e: C.cycle_penalty(e) for e in C.ENCODINGS},
            "M_ros": "2P (fest in qubo.add_cycle_penalty)",
            "annealing_times_us": C.ANNEALING_TIMES_US,
            "qa_num_reads": C.QA_NUM_READS, "sa_num_reads": C.SA_NUM_READS,
            "sa_num_sweeps": C.SA_NUM_SWEEPS, "cegar_max_iter": C.CEGAR_MAX_ITER,
            "gs_eps": C.GS_EPS,
            "seeds": {"sa": "42 + r + 1000(i - 1)",
                      "sa_iteration1_by_run": [C.sa_seed(r, 1)
                                               for r in range(self.num_runs)],
                      "embedding": C.EMBED_SEEDS,
                      "cegar_reembedding": "Seed des gewaehlten Basis-Embeddings",
                      "qa": "nicht seedbar (QPU stochastisch)"},
            "embedding": {"seeds": C.EMBED_SEEDS, "tries": C.EMBED_TRIES,
                          "chainlength_patience": C.EMBED_PATIENCE,
                          "timeout_s": C.EMBED_TIMEOUT_S,
                          "selection": "max chain -> std chain -> qubits"},
            "qa_settings": {"auto_scale": True, "answer_mode": "raw",
                            "chain_strength": "uniform_torque_compensation(bqm, prefactor)",
                            "chain_break_method": "majority_vote",
                            "spin_reversal_transforms": 0,
                            "anneal": "forward, Standard-Schedule",
                            "sampler": "FixedEmbeddingComposite (make_sampler)",
                            "unembed_timing": "in sample_s enthalten"},
            "sa_settings": {"sampler": "dwave.samplers.SimulatedAnnealingSampler",
                            "beta_schedule": "Standard (aus dem BQM)"},
            "budget_safety_factor": C.BUDGET_SAFETY,
            "l_strata": [[lo, hi if hi != float("inf") else None]
                         for lo, hi in C.L_STRATA],
            "exclude": C.EXCLUDE, "excluded_categories": C.EXCLUDED_CATEGORIES,
            "census_cap": C.CENSUS_CAP, "qa_order": None,
        }
        old = read_json(path)
        if old:
            fixed = ("mode", "num_runs", "arms", "params", "annealing_times_us",
                     "qa_num_reads", "sa_num_reads", "sa_num_sweeps",
                     "cegar_max_iter", "gs_eps", "instances_override")
            diff = [k for k in fixed if old.get(k) != read_json_roundtrip(new[k])]
            if diff:
                sys.exit(f"[X] Resume mit anderer Konfiguration ({diff}); "
                         f"neuen Lauf starten statt --resume.")
            return old
        atomic_write_json(path, new)
        return new

    def save_config(self):
        atomic_write_json(self.run_dir / "config.json", self.config)

    def pool(self, initializer=None, initargs=()):
        return mp.get_context("spawn").Pool(processes=self.workers,
                                            initializer=initializer,
                                            initargs=initargs)

    def manifest(self):
        m = read_json(self.run_dir / "manifest.json")
        if not m:
            raise DataAbort("manifest.json fehlt - erst Phase dataset ausfuehren")
        return m

    def preflight(self):
        p = read_json(self.run_dir / "preflight.json")
        if not p:
            raise DataAbort("preflight.json fehlt - erst Phase preflight ausfuehren")
        return p


def read_json_roundtrip(v):
    """Vergleich mit gespeicherter JSON-Konfiguration (Tupel -> Listen)."""
    import json
    return json.loads(json.dumps(v))


# ---------------------------------------------------------------------------
# Hilfen
# ---------------------------------------------------------------------------
def git_info():
    def g(*a):
        try:
            return subprocess.run(["git", *a], cwd=ROOT, capture_output=True,
                                  text=True, timeout=30).stdout.strip()
        except Exception:
            return ""
    status = g("status", "--porcelain")
    return {"commit": g("rev-parse", "HEAD"),
            "branch": g("rev-parse", "--abbrev-ref", "HEAD"),
            "dirty": bool(status), "dirty_files": status.splitlines()[:100]}


def hardware_info():
    info = {"hostname": socket.gethostname(), "platform": platform.platform(),
            "python": sys.version, "cpu_count_logical": os.cpu_count(),
            "cpu_model": platform.processor(), "ram_gb": None}
    try:
        for line in open("/proc/cpuinfo", encoding="utf-8"):
            if line.startswith("model name"):
                info["cpu_model"] = line.split(":", 1)[1].strip()
                break
        for line in open("/proc/meminfo", encoding="utf-8"):
            if line.startswith("MemTotal"):
                info["ram_gb"] = int(line.split()[1]) / 1024 ** 2
                break
    except OSError:
        pass
    info["slurm"] = {k: v for k, v in os.environ.items()
                     if k in ("SLURM_JOB_ID", "SLURM_JOB_NODELIST",
                              "SLURM_CPUS_PER_TASK", "SLURM_JOB_PARTITION")}
    return info


def package_versions():
    out = {}
    for p in C.PACKAGES:
        try:
            out[p] = version(p)
        except PackageNotFoundError:
            out[p] = None
    return out


def check_instance_hashes(ctx, manifest):
    for rec in manifest["instances"]:
        if sha256_file(ROOT / rec["path"]) != rec["sha256"]:
            raise DataAbort(f"Instanzdatei geaendert seit dem Manifest: {rec['path']}")


def runs_file(ctx, arm):
    return ctx.run_dir / f"runs_{arm}.jsonl"


def run_key(r):
    """(Instanz, Run, Annealing-Zeit); SA-Records haben keine Annealing-Zeit."""
    return (r["instance"], r["run_index"], r.get("annealing_time_us"))


def done_runs(ctx, arm):
    return {run_key(r) for r in read_jsonl(runs_file(ctx, arm))
            if r.get("status") != "error"}


def arm_stats(ctx, arm, total):
    """Startwerte der Dashboard-Zaehler (einmal pro Phase aus der Datei)."""
    st = {"done": 0, "total": total, "solved": 0, "not_embeddable": 0,
          "cegar_triggers": 0, "errors": 0}
    for r in latest_records(read_jsonl(runs_file(ctx, arm))):
        bump(st, r)
    return st


def bump(st, rec):
    """Zaehler um einen neuen Record erhoehen (ohne die Datei neu zu lesen)."""
    if rec.get("status") == "error":
        st["errors"] += 1
        return
    st["done"] += 1
    st["solved"] += bool(rec.get("success"))
    st["not_embeddable"] += rec.get("status") == "not_embeddable"
    st["cegar_triggers"] += bool(rec.get("cycle_terms_added"))


def latest_records(records):
    """Pro (Instanz, run_index) der letzte Record ohne Fehler, sonst der
    letzte Fehler-Record. Fruehere Fehlversuche (von --resume neu gerechnet)
    bleiben in der JSONL-Datei, werden hier aber ausgeblendet."""
    best = {}
    for r in records:
        key = run_key(r)
        old = best.get(key)
        if old is None or r.get("status") != "error" or old.get("status") == "error":
            best[key] = r
    return list(best.values())


def note_record(ctx, rec, inst_rec):
    """Letzten Run fuers Dashboard merken."""
    last_it = rec["iterations"][-1] if rec.get("iterations") else {}
    ctx.progress.state["last"] = {
        "instance": rec["instance"], "arm": rec["arm"], "run_index": rec["run_index"],
        "annealing_time_us": rec.get("annealing_time_us"),
        "status": rec["status"], "E_min": rec.get("E_min"),
        "E_best": last_it.get("E_best"), "p_gs": last_it.get("p_gs"),
        "iterations": len(rec.get("iterations", [])),
        "board": rec.get("best_board"), "violations": rec.get("best_board_violations"),
        "colors": inst_rec.get("color_hex"),
        "error": (rec.get("error") or {}).get("message")}


# ---------------------------------------------------------------------------
# Phasen
# ---------------------------------------------------------------------------
def phase_env(ctx):
    need_qpu = bool(ctx.qa_arms()) and not ctx.mock
    q = {"token_present": bool(ctx.token), "solver_reachable": False,
         "needed": need_qpu}
    if need_qpu:
        if not ctx.token:
            q["error"] = "DWAVE_API_TOKEN ist nicht gesetzt"
        else:
            try:
                base = E.make_base_sampler(False, ctx.token)
                info = E.solver_info(base, False)
                q.update({"solver_reachable": True, **info})
            except Exception as e:
                q["error"] = f"{type(e).__name__}: {e}"
    env = {"created": now_iso(), "hardware": hardware_info(),
           "packages": package_versions(), "git": git_info(), "qpu": q,
           "mock_qpu": ctx.mock}
    atomic_write_json(ctx.run_dir / "environment.json", env)
    ctx.config["code_version"] = env["git"]
    ctx.save_config()
    ctx.log(f"  Host {env['hardware']['hostname']}, Python {platform.python_version()}, "
            f"git {env['git']['commit'][:8]}{' (dirty)' if env['git']['dirty'] else ''}")
    if need_qpu:
        ctx.log(f"  QPU: Token {'ja' if ctx.token else 'NEIN'}, Solver "
                f"{q.get('solver_id', '-')} erreichbar={q['solver_reachable']} "
                f"graph_id={q.get('graph_id', '-')}")
        if not q["solver_reachable"]:
            raise DataAbort(f"QPU nicht nutzbar: {q.get('error')}")


def qa_order(instances):
    """Stratifizierte Verschraenkung: reihum ueber die L-Strata."""
    by = {}
    for r in instances:
        by.setdefault(r["stratum"], []).append(r)
    queues = [sorted(by[s], key=lambda r: (r["L"], r["id"])) for s in sorted(by)]
    order = []
    while any(queues):
        for q in queues:
            if q:
                order.append(q.pop(0)["id"])
    return order


def phase_dataset(ctx):
    if (ctx.run_dir / "manifest.json").exists():
        ctx.log("  manifest.json vorhanden -> uebersprungen")
        return
    rels, excluded = D.discover(ctx.smoke or ctx.mock, ctx.args.instances)
    ctx.log(f"  {len(rels)} Instanzen, {ctx.workers} Worker")
    records = []
    with ctx.pool() as pool:
        for i, rec in enumerate(pool.imap_unordered(D.dataset_job, rels), 1):
            records.append(rec)
            ctx.progress.state["current"] = {"instance": rec["id"]}
            ctx.progress.counts(i, len(rels))
            tag = rec.get("excluded_reason") or f"L={rec['L']:.2f} eindeutig"
            ctx.log(f"    [{i}/{len(rels)}] {rec['id']}: {tag}")
    records.sort(key=lambda r: rels.index(r["path"]))
    inside, info = D.duplicate_groups(rels)
    if inside:
        raise DataAbort(f"Duplikate in der Auswahl (nicht in der Ausschlussliste): {inside}")
    for r in records:
        r["duplicates_other_categories"] = info.get(r["id"], [])
    version_tag = ("custom" if ctx.args.instances else
                   "smoke" if (ctx.smoke or ctx.mock) else "v1")
    manifest = D.assemble_manifest(records, excluded, version_tag)
    if version_tag == "v1":
        frozen = read_json(C.MANIFEST_PATH)
        cur = {r["path"]: r["sha256"] for r in manifest["instances"]}
        if frozen:
            old = {r["path"]: r["sha256"] for r in frozen["instances"]}
            if old != cur:
                raise DataAbort("data/benchmark_v1.json weicht vom aktuellen "
                                "Datensatz ab (Instanzen geaendert/ergaenzt).")
            ctx.log("  data/benchmark_v1.json bestaetigt (eingefroren)")
        else:
            atomic_write_json(C.MANIFEST_PATH, manifest)
            ctx.log("  data/benchmark_v1.json geschrieben (eingefroren)")
    atomic_write_json(ctx.run_dir / "manifest.json", manifest)
    ctx.config["qa_order"] = qa_order(manifest["instances"])
    ctx.config["instances"] = [r["id"] for r in manifest["instances"]]
    ctx.save_config()
    for e in manifest["excluded"]:
        if not e["reason"].startswith("category") and e["path"] not in C.EXCLUDE:
            ctx.progress.event("warning", f"ausgeschlossen: {e['path']} ({e['reason']})")
    ctx.log(f"  Manifest: {manifest['n_instances']} Instanzen, "
            f"{len(manifest['excluded'])} ausgeschlossen")


def phase_preflight(ctx):
    if (ctx.run_dir / "preflight.json").exists():
        ctx.log("  preflight.json vorhanden -> uebersprungen")
        return
    manifest = ctx.manifest()
    env = read_json(ctx.run_dir / "environment.json")
    need_qpu = bool(ctx.qa_arms()) and not ctx.mock
    ctx.log("  globale Checks (FindCycles-Tests, Zyklus-Term, Penalty-Schranken)")
    g = PF.global_checks(env, need_qpu)
    res, warnings = {}, []
    insts = manifest["instances"]
    with ctx.pool() as pool:
        jobs = [(rec, ctx.run_dir) for rec in insts]
        for i, out in enumerate(pool.imap_unordered(PF.preflight_job, jobs), 1):
            if "bug" in out:
                raise BugAbort(f"Preflight: {out['bug']['message']}", out["bug"])
            res[out["id"]] = out
            warnings += out["warnings"]
            ctx.progress.counts(i, len(insts))
            c = {e: out["encodings"][e]["check4_census"] for e in C.ENCODINGS}
            ctx.log(f"    [{i}/{len(insts)}] {out['id']}: ok  E_min cell="
                    f"{out['encodings']['cell']['E_min']} edge="
                    f"{out['encodings']['edge']['E_min']}  GS cell={c['cell']['valid']}"
                    f"/{c['cell']['cyclic']}/{c['cell']['relaxed']} edge="
                    f"{c['edge']['valid']}/{c['edge']['cyclic']}/{c['edge']['relaxed']}")
    for w in warnings:
        ctx.progress.event("warning", w)
    atomic_write_json(ctx.run_dir / "preflight.json",
                      {"created": now_iso(), "global": g, "instances": res,
                       "warnings": warnings})
    ctx.log(f"  Preflight bestanden ({len(res)} Instanzen, {len(warnings)} Warnungen)")


def phase_embed(ctx):
    if not ctx.qa_arms():
        ctx.log("  keine QA-Arme -> uebersprungen")
        return
    manifest, pf = ctx.manifest(), ctx.preflight()
    hw_path = ctx.run_dir / "hardware_graph.json"
    if not hw_path.exists():
        base = E.make_base_sampler(ctx.mock, ctx.token)
        hw = E.hardware_graph_record(base, ctx.mock)
        atomic_write_json(hw_path, hw)
        ctx.log(f"  Hardware-Graph: {hw['solver_id']} graph_id={hw['graph_id']} "
                f"{len(hw['nodelist'])} Qubits")
    encs = [a.split("_")[1] for a in ctx.qa_arms()]
    emb_dir = ctx.run_dir / "embeddings"
    jobs = [(rec, enc) for rec in manifest["instances"] for enc in encs
            if not (emb_dir / f"{rec['id']}__{enc}.json").exists()]
    ctx.log(f"  {len(jobs)} Embeddings zu berechnen ({ctx.workers} Worker)")
    if jobs:
        with ctx.pool(E.init_worker, (str(hw_path),)) as pool:
            for i, res in enumerate(pool.imap_unordered(E.embed_job, jobs), 1):
                key = f"{res['instance']}__{res['encoding']}"
                want = pf["instances"][res["instance"]]["encodings"][res["encoding"]]
                if res["bqm_sha256"] != want["bqm_sha256"]:
                    raise BugAbort("Embedding-BQM != Preflight-BQM", {"key": key})
                for row in res["per_seed"]:
                    append_jsonl(ctx.run_dir / "embedding_stats.jsonl", row)
                atomic_write_json(emb_dir / f"{key}.json", res)
                ctx.progress.counts(i, len(jobs))
                st = res.get("stats", {})
                ctx.log(f"    [{i}/{len(jobs)}] {key}: "
                        + (f"seed {res['seed']} max_chain {st['max_chain_length']} "
                           f"qubits {st['physical_qubits']}" if res["embeddable"]
                           else "NICHT einbettbar"))
    for rec in manifest["instances"]:
        rec["embedding"] = {}
        for enc in encs:
            data = read_json(emb_dir / f"{rec['id']}__{enc}.json")
            st = dict(data.get("stats", {}))
            st.pop("chain_lengths", None)
            rec["embedding"][enc] = {"embeddable": data["embeddable"],
                                     "seed": data.get("seed"), **st}
    atomic_write_json(ctx.run_dir / "manifest.json", manifest)


def phase_estimate(ctx):
    if not ctx.qa_arms():
        ctx.log("  keine QA-Arme -> uebersprungen")
        return
    manifest = ctx.manifest()
    encs = [a.split("_")[1] for a in ctx.qa_arms()]
    blocks = []
    for rec in manifest["instances"]:
        for enc in encs:
            e = rec.get("embedding", {}).get(enc)
            if e is None:
                raise DataAbort("Embeddings fehlen - erst Phase embed ausfuehren")
            if e["embeddable"]:
                blocks.append((rec["id"], enc, e["physical_qubits"]))
    base = E.make_base_sampler(ctx.mock, ctx.token)
    est = ES.estimate(blocks, base, ctx.mock, ctx.num_runs, ctx.args.budget_s)
    atomic_write_json(ctx.run_dir / "budget_estimate.json", est)
    rem = est["remaining_us"]
    ctx.progress.state["qpu"] = {"estimate_s": est["total_s"],
                                 "remaining_s": rem / 1e6 if rem is not None else None,
                                 "consumed_this_run_s": ctx.progress.state["qpu"].get(
                                     "consumed_this_run_s", 0.0)}
    ctx.progress.write()
    ctx.log(f"  {est['num_calls']} QPU-Aufrufe, geschaetzt {est['total_s']:.1f} s "
            f"({est['method']}), verbleibend "
            f"{'-' if rem is None else f'{rem / 1e6:.0f} s'} ({est['budget_source']})")
    if est["abort_reason"]:
        raise ES.BudgetAbort(est["abort_reason"])


def _spec(ctx, rec, pf, arm, run_index, annealing_time_us=None):
    enc = arm.split("_")[1]
    p = pf["instances"][rec["id"]]["encodings"][enc]
    return {"instance": rec, "encoding": enc, "arm": arm, "run_index": run_index,
            "annealing_time_us": annealing_time_us,
            "E_min": p["E_min"], "bqm_sha256": p["bqm_sha256"],
            "max_iter": C.CEGAR_MAX_ITER, "run_dir": ctx.run_dir}


def phase_sa(ctx):
    arms = ctx.sa_arms()
    if not arms:
        ctx.log("  keine SA-Arme -> uebersprungen")
        return
    manifest, pf = ctx.manifest(), ctx.preflight()
    check_instance_hashes(ctx, manifest)
    by_id = {r["id"]: r for r in manifest["instances"]}
    total = {a: len(manifest["instances"]) * ctx.num_runs for a in arms}
    specs = []
    for arm in arms:
        done = done_runs(ctx, arm)
        for rec in manifest["instances"]:
            for r in range(ctx.num_runs):
                if (rec["id"], r, None) not in done:
                    specs.append(_spec(ctx, rec, pf, arm, r))
    ctx.log(f"  {len(specs)} SA-Runs offen ({ctx.workers} Worker)")
    stats = {a: arm_stats(ctx, a, total[a]) for a in arms}
    with ctx.pool() as pool:
        for i, res in enumerate(pool.imap_unordered(R.sa_job, specs), 1):
            if "bug" in res:
                pool.terminate()
                raise BugAbort(f"SA: {res['bug']['message']}", res["bug"])
            append_jsonl(runs_file(ctx, res["arm"]), res)
            note_record(ctx, res, by_id[res["instance"]])
            bump(stats[res["arm"]], res)
            ctx.progress.state["arms"].update(stats)
            ctx.progress.state["current"] = {"arm": res["arm"],
                                             "instance": res["instance"],
                                             "run_index": res["run_index"]}
            if res["status"] == "error":
                ctx.progress.event("error", f"{res['arm']} {res['instance']} "
                                            f"run {res['run_index']}: "
                                            f"{res['error']['message']}")
            ctx.progress.counts(i, len(specs))
            ctx.log(f"    [{i}/{len(specs)}] {res['arm']} {res['instance']} "
                    f"run {res['run_index']}: {res['status']}")


def phase_qa(ctx):
    arms = ctx.qa_arms()
    if not arms:
        ctx.log("  keine QA-Arme -> uebersprungen")
        return
    manifest, pf = ctx.manifest(), ctx.preflight()
    check_instance_hashes(ctx, manifest)
    hw = read_json(ctx.run_dir / "hardware_graph.json")
    est = read_json(ctx.run_dir / "budget_estimate.json")
    if not hw or not est:
        raise DataAbort("hardware_graph.json/budget_estimate.json fehlen - "
                        "erst embed und estimate ausfuehren")
    base = E.make_base_sampler(ctx.mock, ctx.token)
    live = E.hardware_graph_record(base, ctx.mock)
    if live["edgelist_sha256"] != hw["edgelist_sha256"] or \
            live["graph_id"] != hw["graph_id"]:
        raise BugAbort("Arbeitsgraph des Solvers hat sich geaendert",
                       {"live_graph_id": live["graph_id"], "graph_id": hw["graph_id"]})
    sinfo = {"solver_id": live["solver_id"], "graph_id": live["graph_id"],
             "properties_sha256": sha256_text(dumps(live["properties"]))}
    edgelist = [tuple(e) for e in hw["edgelist"]]
    per_call = {(b["instance"], b["encoding"], b["annealing_time_us"]): b["per_call_us"]
                for b in est["blocks"]}
    by_id = {r["id"]: r for r in manifest["instances"]}
    times = C.ANNEALING_TIMES_US
    total = {a: len(manifest["instances"]) * ctx.num_runs * len(times) for a in arms}
    qpu = ctx.progress.state.setdefault("qpu", {})
    consumed = [sum(it.get("qpu_access_time_us", 0) for a in arms
                    for r in read_jsonl(runs_file(ctx, a))
                    for it in r.get("iterations", []))]

    def on_call(qpu_us):
        consumed[0] += qpu_us
        if not ctx.mock:
            budget.update(qpu_us, sinfo["solver_id"], ctx.run_dir)
        qpu["consumed_this_run_s"] = consumed[0] / 1e6
        ctx.progress.write()

    def remaining_us():
        return float("inf") if ctx.mock else ES.remaining_budget_us(ctx.args.budget_s)

    # Reihenfolge: Instanzen stratifiziert; pro Instanz jede Annealing-Zeit,
    # pro Zeit erst qa_cell (alle Runs), dann qa_edge -> ein Abbruch hinterlaesst
    # immer gepaarte Daten je (Instanz, Zeit).
    order = ctx.config["qa_order"]
    done_by_arm = {a: done_runs(ctx, a) for a in arms}
    stats = {a: arm_stats(ctx, a, total[a]) for a in arms}
    n_open = sum(1 for iid in order for t in times for a in arms
                 for r in range(ctx.num_runs) if (iid, r, t) not in done_by_arm[a])
    ctx.log(f"  {n_open} QA-Runs offen ({len(order)} Instanzen x {len(times)} "
            f"Annealing-Zeiten {times} us, stratifizierte Reihenfolge)")
    k = 0
    for iid in order:
        rec = by_id[iid]
        for t in times:
            for arm in arms:
                enc = arm.split("_")[1]
                todo = [r for r in range(ctx.num_runs)
                        if (iid, r, t) not in done_by_arm[arm]]
                if not todo:
                    continue
                emb, data = E.load_embedding(ctx.run_dir / "embeddings" / f"{iid}__{enc}.json")
                if emb is None:
                    for r in todo:
                        res = {"instance": iid, "arm": arm, "solver": "QA",
                               "encoding": enc, "run_index": r,
                               "annealing_time_us": t,
                               "status": "not_embeddable", "success": False,
                               "ground_state_reached": False, "iterations": [],
                               "E_min": pf["instances"][iid]["encodings"][enc]["E_min"],
                               "error": None, "timestamp_start": now_iso(),
                               "timestamp_end": now_iso()}
                        append_jsonl(runs_file(ctx, arm), res)
                        bump(stats[arm], res)
                        k += 1
                    ctx.progress.state["arms"].update(stats)
                    ctx.log(f"    {arm} {iid} T={t}: nicht einbettbar "
                            f"({len(todo)} Runs markiert)")
                    continue
                cost = per_call.get((iid, enc, t), 0.0) * len(todo)
                if not ctx.mock:
                    try:
                        budget.check_valid()
                    except ES.BudgetAbort as e:
                        ctx.progress.update(status="budget_stop")
                        ctx.log(f"  [Budget] {e} -> QA-Phase sauber gestoppt")
                        return
                if remaining_us() < cost:
                    ctx.progress.update(status="budget_stop")
                    ctx.log(f"  [Budget] Rest {remaining_us() / 1e6:.0f} s < Block "
                            f"{cost / 1e6:.1f} s -> QA-Phase sauber gestoppt (resumebar)")
                    return
                for r in todo:
                    ctx.progress.state["current"] = {"arm": arm, "instance": iid,
                                                     "annealing_time_us": t,
                                                     "run_index": r}
                    ctx.progress.write()
                    res = R.qa_run(_spec(ctx, rec, pf, arm, r, t), base, emb,
                                   data["seed"], edgelist, sinfo, on_call, ctx.log)
                    append_jsonl(runs_file(ctx, arm), res)
                    k += 1
                    note_record(ctx, res, rec)
                    bump(stats[arm], res)
                    ctx.progress.state["arms"].update(stats)
                    if res["status"] == "error":
                        ctx.progress.event("error", f"{arm} {iid} T={t} run {r}: "
                                                    f"{res['error']['message']}")
                    ctx.progress.counts(k, n_open)
                    last = res["iterations"][-1] if res.get("iterations") else {}
                    ctx.log(f"    [{k}/{n_open}] {arm} {iid} T={t} run {r}: "
                            f"{res['status']}  E_best={last.get('E_best')} "
                            f"p_gs={last.get('p_gs')} qpu={last.get('qpu_access_time_us')} us")


def phase_finalize(ctx):
    manifest = ctx.manifest()
    pf = read_json(ctx.run_dir / "preflight.json") or {"instances": {}}
    raw_runs = {a: read_jsonl(runs_file(ctx, a)) for a in C.ARMS}
    runs = {a: latest_records(v) for a, v in raw_runs.items()}
    out = {"created": now_iso(), "config": ctx.config,
           "manifest_version": manifest["version"],
           "budget_estimate": read_json(ctx.run_dir / "budget_estimate.json"),
           "superseded_error_records": {a: len(raw_runs[a]) - len(runs[a])
                                        for a in C.ARMS},
           "instances": {}}
    for rec in manifest["instances"]:
        arms = {}
        for a in C.ARMS:
            rs = sorted((r for r in runs[a] if r["instance"] == rec["id"]),
                        key=lambda r: (r.get("annealing_time_us") or 0, r["run_index"]))
            if rs:
                arms[a] = rs
        out["instances"][rec["id"]] = {"features": rec,
                                       "preflight": pf["instances"].get(rec["id"]),
                                       "arms": arms}
    # Kompakt + gzip: beim Hauptlauf waere die eingerueckte Datei ~80 MB
    # (zu gross fuer Git), so ~5 MB.
    path = ctx.run_dir / "summary.json.gz"
    write_gz_json(path, out)
    n = sum(len(v) for v in runs.values())
    ctx.log(f"  {path.name}: {len(out['instances'])} Instanzen, {n} Run-Records, "
            f"{path.stat().st_size / 1e6:.1f} MB")


FUNCS = {"env": phase_env, "dataset": phase_dataset, "preflight": phase_preflight,
         "embed": phase_embed, "estimate": phase_estimate, "sa": phase_sa,
         "qa": phase_qa, "finalize": phase_finalize}


# ---------------------------------------------------------------------------
def parse_args(argv):
    ap = argparse.ArgumentParser(description="final_experiment (siehe README)")
    ap.add_argument("--phase", default="all")
    ap.add_argument("--smoke", action="store_true")
    ap.add_argument("--mock-qpu", dest="mock_qpu", action="store_true")
    ap.add_argument("--resume", default=None)
    ap.add_argument("--arms", default=",".join(C.ARMS))
    ap.add_argument("--num_runs", type=int, default=None)
    ap.add_argument("--workers", type=int, default=None)
    ap.add_argument("--budget_s", type=float, default=None)
    ap.add_argument("--instances", default=None,
                    type=lambda s: [p.strip() for p in s.split(",") if p.strip()])
    return ap.parse_args(argv)


def main(argv=None):
    args = parse_args(sys.argv[1:] if argv is None else argv)
    phases = PHASES if args.phase == "all" else [p.strip() for p in args.phase.split(",")]
    if set(phases) - set(PHASES):
        sys.exit(f"[X] Unbekannte Phase(n): {set(phases) - set(PHASES)}")
    ctx = Ctx(args)
    ctx.log("=" * 72)
    ctx.log(f"final_experiment  mode={ctx.mode}  arms={ctx.arms}  runs={ctx.num_runs}  "
            f"workers={ctx.workers}")
    ctx.log(f"Run-Verzeichnis: {ctx.run_dir}")
    ctx.log(f"Phasen: {phases}")
    try:
        for ph in phases:
            t0 = time.time()
            ctx.progress.phase(ph)
            ctx.log(f"\n[{ph}]")
            FUNCS[ph](ctx)
            ctx.progress.phase_done(ph)
            ctx.log(f"  ({time.time() - t0:.1f} s)")
        ctx.progress.update(status="finished" if ctx.progress.state["status"] == "running"
                            else ctx.progress.state["status"])
        env = read_json(ctx.run_dir / "environment.json")
        if env is not None:
            env.setdefault("invocations", []).append(
                {"phases": phases, "finished": now_iso(),
                 "status": ctx.progress.state["status"]})
            atomic_write_json(ctx.run_dir / "environment.json", env)
        ctx.log("\nfertig.")
    except BugAbort as e:
        dump = {"time": now_iso(), "phase": ctx.progress.state.get("phase"),
                "message": str(e), "dump": e.dump}
        path = ctx.run_dir / f"bug_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        atomic_write_json(path, dump)
        ctx.progress.update(status="bug", bug={"message": str(e), "file": path.name})
        ctx.log(f"\n[BUG] {e}\n      Dump: {path}")
        sys.exit(2)
    except DataAbort as e:
        ctx.progress.update(status="data_abort")
        ctx.progress.event("error", str(e))
        ctx.log(f"\n[ABBRUCH] {e}")
        sys.exit(3)
    except ES.BudgetAbort as e:
        ctx.progress.update(status="budget_abort")
        ctx.progress.event("error", str(e))
        ctx.log(f"\n[BUDGET] {e}")
        sys.exit(4)
    except KeyboardInterrupt:
        ctx.progress.update(status="interrupted")
        ctx.log("\n[Strg+C] abgebrochen - mit --resume fortsetzbar")
        sys.exit(130)
    except Exception as e:
        ctx.progress.update(status="crashed")
        ctx.progress.event("error", f"{type(e).__name__}: {e}")
        ctx.log("\n[ABSTURZ]\n" + traceback.format_exc())
        sys.exit(1)


if __name__ == "__main__":
    main()

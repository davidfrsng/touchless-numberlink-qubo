"""cycle_static_local - CEGAR auf den Reads mit der niedrigsten Energie,
gepaart mit einer Kontrolle ohne Zyklus-Terme. Gerust: final_experiment/run.py.

Spezifikation (verbindlich): experiments/cycle_static_local/README.md.

Phasen (--phase, kommagetrennt oder "all"):
  env       Umgebung, Paketversionen, Git-Stand, Token/Solver pruefen
  setup     Basislauf pruefen, Manifest/Preflight/Hardware-Graph uebernehmen,
            gescheiterte Runs auswaehlen, Ausloeser aus Iteration 1 bestimmen
            (parallel), QPU-Schaetzung (schlimmster Fall)
  sa        Arme sa_cell, sa_edge (parallel, ein Run pro Worker)
  qa        Arme qa_cell, qa_edge bei 400 us (Runde fuer Runde: Re-Embedding
            parallel, QPU-Aufrufe sequentiell)
  finalize  alle Records zu summary.json.gz zusammenfuehren (keine Statistik)

Aufruf:
  python experiments/cycle_static_local/run.py --phase=all --workers=12
  python experiments/cycle_static_local/run.py --mock-qpu --instances=5x6_normal_v1
  python experiments/cycle_static_local/run.py --smoke --arms=qa_cell,qa_edge \
      --instances=5x6_normal_v1 --run_indices=0,1,2,3     (echte QPU, klein)
  python experiments/cycle_static_local/run.py --resume=<run_dir|timestamp>
Optionen: --arms=sa_cell,sa_edge,qa_cell,qa_edge  --workers=N  --budget_s=S
          --base=<Run-Verzeichnis des Hauptlaufs>  --instances=id,id  --run_indices=0,1

Token: nur aus der Umgebungsvariable DWAVE_API_TOKEN (nie geloggt).
Exit-Codes: 0 ok, 2 BUG-Abbruch, 3 Datenfehler, 4 Budget-Abbruch, 130 Strg+C.
"""
import os

for _v in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS"):
    os.environ[_v] = "1"

import argparse  # noqa: E402
import multiprocessing as mp  # noqa: E402
import platform  # noqa: E402
import shutil  # noqa: E402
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

import cycle_static_local  # noqa: E402,F401  (setzt die Modulpfade)
from cycle_static_local import config as C  # noqa: E402
from cycle_static_local import core as K  # noqa: E402
from final_experiment import config as FC  # noqa: E402
from final_experiment import embed as E  # noqa: E402
from final_experiment import estimate as ES  # noqa: E402
from final_experiment import runner as FR  # noqa: E402
from final_experiment import budget  # noqa: E402
from final_experiment.io import (BugAbort, Log, Progress, now_iso,  # noqa: E402
                                 atomic_write_json, read_json, append_jsonl,
                                 read_jsonl, sha256_file, sha256_text, dumps,
                                 write_gz_json)

PHASES = ["env", "setup", "sa", "qa", "finalize"]


class DataAbort(Exception):
    """Datenfehler (z.B. Basislauf unvollstaendig, geaenderte Instanzdatei)."""


# ---------------------------------------------------------------------------
# Kontext
# ---------------------------------------------------------------------------
class Ctx:
    def __init__(self, args):
        self.args = args
        self.mock = args.mock_qpu
        self.mode = "mock" if self.mock else ("smoke" if args.smoke else "main")
        if (args.instances or args.run_indices) and self.mode == "main":
            sys.exit("[X] --instances/--run_indices nur zusammen mit --smoke oder --mock-qpu")
        self.cycle_term = args.cycle_term
        self.cycle_colors = args.cycle_colors
        base = C.results_dir(self.mode, self.cycle_term, self.cycle_colors)
        if args.resume:
            p = Path(args.resume)
            self.run_dir = p if p.is_absolute() or p.exists() else base / args.resume
            if not self.run_dir.exists():
                sys.exit(f"[X] Resume-Verzeichnis fehlt: {self.run_dir}")
        else:
            stamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
            if os.environ.get("SLURM_JOB_ID"):      # parallele Jobs: nie dasselbe Verzeichnis
                stamp += f"_job{os.environ['SLURM_JOB_ID']}"
            self.run_dir = base / stamp
        self.run_dir = self.run_dir.resolve()
        self.run_dir.mkdir(parents=True, exist_ok=True)
        self.base_dir = Path(args.base).resolve() if args.base else C.BASE_RUN
        self.log = Log(self.run_dir)
        self.progress = Progress(self.run_dir, self.mode)
        self.arms = [a.strip() for a in args.arms.split(",") if a.strip()]
        if set(self.arms) - set(C.ARMS):
            sys.exit(f"[X] Unbekannte Arme: {set(self.arms) - set(C.ARMS)}")
        if self.cycle_colors == "all" and any(not a.endswith("_edge") for a in self.arms):
            sys.exit("[X] --cycle_colors=all nur mit Edge-Armen (z. B. --arms=sa_edge)")
        self.workers = args.workers or int(os.environ.get(
            "SLURM_CPUS_PER_TASK", max(1, (os.cpu_count() or 2) - 1)))
        self.token = os.environ.get("DWAVE_API_TOKEN")
        self.config = self._config()
        self.base_dir = Path(self.config["base_run"])

    def qa_arms(self):
        return [a for a in self.arms if a.startswith("qa_")]

    def sa_arms(self):
        return [a for a in self.arms if a.startswith("sa_")]

    def _config(self):
        path = self.run_dir / "config.json"
        new = {
            "created": now_iso(), "mode": self.mode, "mock_qpu": self.mock,
            "arms": self.arms, "base_run": str(self.base_dir),
            "instances_filter": self.args.instances,
            "run_indices_filter": self.args.run_indices,
            "cegar_max_iter": C.CEGAR_MAX_ITER,
            "qa_annealing_time_us": C.QA_ANNEALING_TIME_US,
            "base_failed_status": C.BASE_FAILED_STATUS,
            "params": FC.PARAMS,
            "cycle_penalty_P": {e: FC.cycle_penalty(e) for e in FC.ENCODINGS},
            "cycle_term": self.cycle_term,
            "cycle_colors": self.cycle_colors,
            "cycle_term_detail": ("Rosenberg-Kaskade, r - 1 Aux, M_ros = 2P "
                                  "(qubo.add_cycle_penalty)" if self.cycle_term == "cascade"
                                  else "P/2 x(x-1), x = sum z - 2t, ceil(log2 r) - 1 Aux "
                                       "(qubo.cycle_log.add_cycle_penalty_log)"),
            "qa_num_reads": FC.QA_NUM_READS, "sa_num_reads": FC.SA_NUM_READS,
            "sa_num_sweeps": FC.SA_NUM_SWEEPS, "gs_eps": FC.GS_EPS,
            "sa_beta_range": "fest: Standard-beta_range des Basis-QUBOs in beiden Zweigen"
                             if C.SA_BETA_RANGE == "base" else C.SA_BETA_RANGE,
            "trigger": "echte Zyklen (find_genuine_cycles) in allen verschiedenen "
                       "Reads mit der niedrigsten Energie der vorigen Iteration",
            "branches": {
                "cegar": "Basis-QUBO + ein Zyklus-Term pro noch nicht bestraftem "
                         "Zyklus; Status: solved (ab der ersten Loesung) | "
                         "exhausted | reembed_failed",
                "control": "Basis-QUBO; Status: solved (ab der ersten Loesung) | "
                           "unsolved"},
            "iteration_rule": C.ITERATION_RULE + ": beide Zweige immer alle "
                              "Iterationen 2..max_iter im Gleichschritt, kein "
                              "Abbruch bei Loesung oder ohne neuen Zyklus",
            "seeds": {"sa": "42 + r + 1000(i - 1), gleich in beiden Zweigen",
                      "reembedding": "Warmstart vom bisherigen Embedding des "
                                     "Zweigs, Seed des Basis-Embeddings",
                      "qa": "nicht seedbar (QPU stochastisch)"},
            "embedding": {"tries": FC.EMBED_TRIES,
                          "chainlength_patience": FC.EMBED_PATIENCE,
                          "timeout_s": FC.EMBED_TIMEOUT_S},
        }
        old = read_json(path)
        if old:
            fixed = ("mode", "arms", "base_run", "instances_filter",
                     "run_indices_filter", "cegar_max_iter", "qa_annealing_time_us",
                     "params", "qa_num_reads", "sa_num_reads", "sa_num_sweeps",
                     "sa_beta_range", "iteration_rule", "cycle_term", "cycle_colors")
            diff = [k for k in fixed if old.get(k) != roundtrip(new[k])]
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
            raise DataAbort("manifest.json fehlt - erst Phase setup ausfuehren")
        return m

    def preflight(self):
        p = read_json(self.run_dir / "preflight.json")
        if not p:
            raise DataAbort("preflight.json fehlt - erst Phase setup ausfuehren")
        return p


def roundtrip(v):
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
    for p in FC.PACKAGES:
        try:
            out[p] = version(p)
        except PackageNotFoundError:
            out[p] = None
    return out


def check_instance_hashes(manifest):
    """Instanzdateien unveraendert seit dem Manifest des Hauptlaufs. Nur
    Zeilenenden duerfen abweichen (Windows-Checkout mit core.autocrlf)."""
    import hashlib
    for rec in manifest["instances"]:
        path = ROOT / rec["path"]
        if sha256_file(path) == rec["sha256"]:
            continue
        lf = path.read_bytes().replace(b"\r\n", b"\n")
        if hashlib.sha256(lf).hexdigest() != rec["sha256"]:
            raise DataAbort(f"Instanzdatei geaendert seit dem Manifest: {rec['path']}")


def runs_file(ctx, arm):
    return ctx.run_dir / f"runs_{arm}.jsonl"


def triggers_file(ctx, arm):
    return ctx.run_dir / f"triggers_{arm}.jsonl"


def iters_file(ctx, arm):
    """QA: ein Record pro erledigter (Run, Zweig, Iteration) - Grundlage fuer
    --resume mitten in einem Run."""
    return ctx.run_dir / f"iterations_{arm}.jsonl"


def run_key(r):
    return (r["instance"], r["run_index"], r.get("annealing_time_us"))


def latest_records(records):
    """Pro Run der letzte Record ohne Fehler, sonst der letzte Fehler-Record."""
    best = {}
    for r in records:
        key = run_key(r)
        old = best.get(key)
        if old is None or r.get("status") != "error" or old.get("status") == "error":
            best[key] = r
    return list(best.values())


def done_runs(ctx, arm):
    return {run_key(r) for r in read_jsonl(runs_file(ctx, arm))
            if r.get("status") != "error"}


def wanted(ctx, iid, run_index):
    a = ctx.args
    return ((not a.instances or iid in a.instances)
            and (not a.run_indices or run_index in a.run_indices))


def base_failed(ctx, arm):
    """Gescheiterte Runs des Basislaufs im Umfang dieses Laufs."""
    out = []
    for r in latest_records(read_jsonl(ctx.base_dir / f"runs_{arm}.jsonl")):
        if r["status"] != C.BASE_FAILED_STATUS or not wanted(ctx, r["instance"],
                                                             r["run_index"]):
            continue
        if arm.startswith("qa_") and r["annealing_time_us"] != C.QA_ANNEALING_TIME_US:
            continue
        out.append(r)
    return out


def _spec(ctx, rec, pf, arm, run_index, trigger=None):
    enc = arm.split("_")[1]
    p = pf["instances"][rec["id"]]["encodings"][enc]
    return {"instance": rec, "encoding": enc, "arm": arm, "run_index": run_index,
            "annealing_time_us": (C.QA_ANNEALING_TIME_US if arm.startswith("qa_")
                                  else None),
            "E_min": p["E_min"], "bqm_sha256": p["bqm_sha256"],
            "max_iter": C.CEGAR_MAX_ITER, "run_dir": ctx.run_dir,
            "base_run": str(ctx.base_dir), "base_status": C.BASE_FAILED_STATUS,
            "trigger": trigger, "cycle_term": ctx.cycle_term, "cycle_colors": ctx.cycle_colors}


def new_stats(total):
    return {"done": 0, "total": total, "cegar_solved": 0, "control_solved": 0,
            "no_trigger": 0, "errors": 0}


def bump(st, rec):
    if rec.get("status") == "error":
        st["errors"] += 1
        return
    st["done"] += 1
    if rec["status"] == "no_trigger":
        st["no_trigger"] += 1
        return
    st["cegar_solved"] += rec["cegar"]["success"]
    st["control_solved"] += rec["control"]["success"]


def arm_stats(ctx, arm, total):
    st = new_stats(total)
    for r in latest_records(read_jsonl(runs_file(ctx, arm))):
        bump(st, r)
    return st


def short(rec):
    if rec["status"] != "done":
        return rec["status"]
    return (f"cegar {rec['cegar']['status']} / control {rec['control']['status']} "
            f"({rec['extra_iterations']} Zusatziterationen, "
            f"{rec['cegar']['cycle_terms_total']} Zyklus-Terme)")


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
                q.update({"solver_reachable": True, **E.solver_info(base, False)})
            except Exception as e:
                q["error"] = f"{type(e).__name__}: {e}"
    env = {"created": now_iso(), "hardware": hardware_info(),
           "packages": package_versions(), "git": git_info(), "qpu": q,
           "mock_qpu": ctx.mock, "base_run": str(ctx.base_dir)}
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


def phase_setup(ctx):
    bd = ctx.base_dir
    bp = read_json(bd / "progress.json")
    if not bp or bp.get("status") != "finished" or bp.get("mode") != "main":
        raise DataAbort(f"Basislauf nicht fertig oder kein Hauptlauf: {bd}")
    bcfg = read_json(bd / "config.json")
    if ctx.qa_arms() and C.QA_ANNEALING_TIME_US not in bcfg["annealing_times_us"]:
        raise DataAbort(f"Basislauf hat keine QA-Runs bei {C.QA_ANNEALING_TIME_US} us")
    for name in ("manifest.json", "preflight.json", "hardware_graph.json"):
        if not (ctx.run_dir / name).exists():
            shutil.copy2(bd / name, ctx.run_dir / name)
    if not (ctx.run_dir / "base_config.json").exists():
        atomic_write_json(ctx.run_dir / "base_config.json", bcfg)
    ctx.config["base_runs_sha256"] = {
        a: sha256_file(bd / f"runs_{a}.jsonl") for a in ctx.arms}
    ctx.config["qa_order"] = bcfg["qa_order"]
    ctx.save_config()
    manifest, pf = ctx.manifest(), ctx.preflight()
    check_instance_hashes(manifest)
    by_id = {r["id"]: r for r in manifest["instances"]}
    per_call, worst_calls, worst_us = {}, 0, 0.0
    for arm in ctx.arms:
        failed = base_failed(ctx, arm)
        have = {run_key(t) for t in read_jsonl(triggers_file(ctx, arm))}
        specs = []
        for r in failed:
            if run_key(r) in have:
                continue
            s = _spec(ctx, by_id[r["instance"]], pf, arm, r["run_index"])
            s["base_iteration"] = {"raw_file": r["iterations"][0]["raw_file"],
                                   "E_best": r["iterations"][0]["E_best"]}
            specs.append(s)
        ctx.log(f"  {arm}: {len(failed)} gescheiterte Basis-Runs, "
                f"{len(specs)} Ausloeser zu bestimmen")
        if specs:
            spec_of = {run_key({"instance": s["instance"]["id"],
                                "run_index": s["run_index"],
                                "annealing_time_us": s["annealing_time_us"]}): s
                       for s in specs}
            with ctx.pool() as pool:
                for i, res in enumerate(pool.imap_unordered(K.trigger_job, specs), 1):
                    if "bug" in res:
                        pool.terminate()
                        raise BugAbort(f"setup: {res['bug']['message']}", res["bug"])
                    append_jsonl(triggers_file(ctx, arm), res)
                    if not res["triggered"]:
                        s = spec_of[run_key(res)]
                        append_jsonl(runs_file(ctx, arm), K.no_trigger_record(
                            s, res, "QA" if arm.startswith("qa_") else "SA"))
                    ctx.progress.counts(i, len(specs))
        trig = read_jsonl(triggers_file(ctx, arm))
        n_t = sum(t["triggered"] for t in trig)
        ctx.log(f"  {arm}: Ausloeser bei {n_t} von {len(trig)} gescheiterten Runs")
        if arm.startswith("qa_"):
            enc = arm.split("_")[1]
            for r in read_jsonl(ctx.base_dir / f"runs_{arm}.jsonl"):
                if r.get("annealing_time_us") == C.QA_ANNEALING_TIME_US and r["iterations"]:
                    per_call.setdefault(f"{r['instance']}|{enc}", []).append(
                        r["iterations"][0]["qpu_access_time_us"])
            for t in trig:
                if t["triggered"]:
                    k = f"{t['instance']}|{enc}"
                    n = 2 * (C.CEGAR_MAX_ITER - 1)
                    worst_calls += n
                    worst_us += n * sum(per_call[k]) / len(per_call[k])
    if ctx.qa_arms():
        pc = {k: sum(v) / len(v) for k, v in per_call.items()}
        rem = None if ctx.mock else ES.remaining_budget_us(ctx.args.budget_s)
        est = {"created": now_iso(), "per_call_us": pc,
               "worst_case_calls": worst_calls, "worst_case_s": worst_us / 1e6,
               "remaining_us": rem, "method": "QPU-Zeit des Basislaufs pro Aufruf "
                                              "x 2 Zweige x (max_iter - 1)"}
        atomic_write_json(ctx.run_dir / "budget_estimate.json", est)
        ctx.log(f"  QA schlimmster Fall: {worst_calls} QPU-Aufrufe, "
                f"{worst_us / 1e6 / 60:.1f} min QPU; verbleibend "
                f"{'-' if rem is None else f'{rem / 1e6 / 3600:.1f} h'}")
        if rem is not None and worst_us > rem:
            raise ES.BudgetAbort(f"Schlimmster Fall {worst_us / 1e6:.0f} s > Rest "
                                 f"{rem / 1e6:.0f} s")


def phase_sa(ctx):
    arms = ctx.sa_arms()
    if not arms:
        ctx.log("  keine SA-Arme -> uebersprungen")
        return
    manifest, pf = ctx.manifest(), ctx.preflight()
    check_instance_hashes(manifest)
    by_id = {r["id"]: r for r in manifest["instances"]}
    specs, stats = [], {}
    for arm in arms:
        trig = read_jsonl(triggers_file(ctx, arm))
        if not trig and base_failed(ctx, arm):
            raise DataAbort(f"{arm}: keine Ausloeser - erst Phase setup ausfuehren")
        done = done_runs(ctx, arm)
        stats[arm] = arm_stats(ctx, arm, len(trig))
        for t in trig:
            if t["triggered"] and run_key(t) not in done:
                specs.append(_spec(ctx, by_id[t["instance"]], pf, arm, t["run_index"], t))
    ctx.log(f"  {len(specs)} SA-Runs offen ({ctx.workers} Worker)")
    with ctx.pool() as pool:
        for i, res in enumerate(pool.imap_unordered(K.sa_job, specs), 1):
            if "bug" in res:
                pool.terminate()
                raise BugAbort(f"SA: {res['bug']['message']}", res["bug"])
            append_jsonl(runs_file(ctx, res["arm"]), res)
            bump(stats[res["arm"]], res)
            ctx.progress.state["arms"].update(stats)
            if res["status"] == "error":
                ctx.progress.event("error", f"{res['arm']} {res['instance']} run "
                                            f"{res['run_index']}: {res['error']['message']}")
            ctx.progress.counts(i, len(specs))
            ctx.log(f"    [{i}/{len(specs)}] {res['arm']} {res['instance']} "
                    f"run {res['run_index']}: {short(res)}")


def phase_qa(ctx):
    arms = ctx.qa_arms()
    if not arms:
        ctx.log("  keine QA-Arme -> uebersprungen")
        return
    manifest, pf = ctx.manifest(), ctx.preflight()
    check_instance_hashes(manifest)
    hw_path = ctx.run_dir / "hardware_graph.json"
    hw = read_json(hw_path)
    est = read_json(ctx.run_dir / "budget_estimate.json")
    if not hw or not est:
        raise DataAbort("hardware_graph.json/budget_estimate.json fehlen - "
                        "erst Phase setup ausfuehren")
    base = E.make_base_sampler(ctx.mock, ctx.token)
    if ctx.mock:
        sinfo = E.solver_info(base, True)
    else:
        live = E.hardware_graph_record(base, False)
        if live["edgelist_sha256"] != hw["edgelist_sha256"] or \
                live["graph_id"] != hw["graph_id"]:
            raise BugAbort("Arbeitsgraph des Solvers hat sich geaendert",
                           {"live_graph_id": live["graph_id"], "graph_id": hw["graph_id"]})
        sinfo = {"solver_id": live["solver_id"], "graph_id": live["graph_id"],
                 "properties_sha256": sha256_text(dumps(live["properties"]))}
    by_id = {r["id"]: r for r in manifest["instances"]}
    rank = {iid: i for i, iid in enumerate(ctx.config["qa_order"])}
    models, states, stats = {}, {}, {}
    for arm in arms:
        enc = arm.split("_")[1]
        trig = read_jsonl(triggers_file(ctx, arm))
        if not trig and base_failed(ctx, arm):
            raise DataAbort(f"{arm}: keine Ausloeser - erst Phase setup ausfuehren")
        done = done_runs(ctx, arm)
        stats[arm] = arm_stats(ctx, arm, len(trig))
        saved = {}
        for it in read_jsonl(iters_file(ctx, arm)):
            saved.setdefault(run_key(it), []).append(it)
        for t in trig:
            key = run_key(t)
            if not t["triggered"] or key in done:
                continue
            rec = by_id[t["instance"]]
            spec = _spec(ctx, rec, pf, arm, t["run_index"], t)
            emb, data = E.load_embedding(ctx.base_dir / "embeddings"
                                         / f"{rec['id']}__{enc}.json")
            if emb is None:
                raise DataAbort(f"Basis-Embedding fehlt: {rec['id']} {enc}")
            spec["embedding"], spec["emb_seed"] = emb, data["seed"]
            if (rec["id"], enc) not in models:
                models[(rec["id"], enc)] = FR._setup(spec)
            st = K.RunState(spec, *models[(rec["id"], enc)], t)
            for it in saved.get(key, []):
                emb_it = None
                if it.get("embedding_file"):
                    raw = read_json(ctx.run_dir / it["embedding_file"])
                    emb_it = {int(v): c for v, c in raw.items()}
                st.replay(it, emb_it)
            states[(arm, *key)] = st
    order = sorted(states, key=lambda k: (rank.get(k[1], 0), k[0], k[2]))
    ctx.log(f"  {len(order)} QA-Runs offen ({C.QA_ANNEALING_TIME_US} us, "
            f"max. {C.CEGAR_MAX_ITER} Iterationen, Re-Embedding mit {ctx.workers} Workern)")
    qpu = ctx.progress.state.setdefault("qpu", {})
    consumed = [0]

    def on_call(qpu_us):
        consumed[0] += qpu_us
        if not ctx.mock:
            budget.update(qpu_us, sinfo["solver_id"], ctx.run_dir,
                          note="cycle_static_local")
        qpu["consumed_this_invocation_s"] = consumed[0] / 1e6
        ctx.progress.write()

    def remaining_us():
        return float("inf") if ctx.mock else ES.remaining_budget_us(ctx.args.budget_s)

    def finish(skey, st, rec):
        arm = skey[0]
        append_jsonl(runs_file(ctx, arm), rec)
        bump(stats[arm], rec)
        ctx.progress.state["arms"].update(stats)
        ctx.log(f"    -> {arm} {skey[1]} run {skey[2]}: {short(rec)}")
        del states[skey]

    rnd = 0
    with ctx.pool(E.init_worker, (str(hw_path),)) as pool:
        while True:
            steps = [(skey, b, it) for skey in order if skey in states
                     for b, it in states[skey].pending()]
            if not steps:
                break
            rnd += 1
            cost = sum(est["per_call_us"].get(f"{s[1]}|{s[0].split('_')[1]}", 0.0)
                       for s, _, _ in steps)
            if not ctx.mock:
                try:
                    budget.check_valid()
                except ES.BudgetAbort as e:
                    ctx.progress.update(status="budget_stop")
                    ctx.log(f"  [Budget] {e} -> QA-Phase sauber gestoppt (resumebar)")
                    return
            if remaining_us() < cost:
                ctx.progress.update(status="budget_stop")
                ctx.log(f"  [Budget] Rest {remaining_us() / 1e6:.0f} s < Runde "
                        f"{cost / 1e6:.1f} s -> QA-Phase sauber gestoppt (resumebar)")
                return
            ctx.log(f"  Runde {rnd}: {len(steps)} Schritte, "
                    f"{sum(1 for _, b, _ in steps if b == 'cegar')} cegar")
            jobs = [(i, states[s].bqm(b), states[s].emb[b], states[s].spec["emb_seed"])
                    for i, (s, b, _) in enumerate(steps)]
            embs = {}
            for i, emb, meta in pool.imap_unordered(K.reembed_job, jobs):
                embs[i] = (emb, meta)
            for i, (skey, b, it) in enumerate(steps):
                st = states.get(skey)
                if st is None or st.status[b] is not None:
                    continue
                if b == "control" and it > st.last_it("cegar"):
                    continue    # cegar hat diese Iteration nicht gemacht
                arm = skey[0]
                ident = {"instance": skey[1], "run_index": skey[2],
                         "annealing_time_us": skey[3]}
                emb, meta = embs[i]
                try:
                    if emb is None:
                        if b != "cegar":
                            raise RuntimeError("Re-Embedding der Kontrolle fehlgeschlagen")
                        append_jsonl(iters_file(ctx, arm),
                                     {**ident, **st.fail_reembed(it, meta)})
                        ctx.log(f"    {arm} {skey[1]} run {skey[2]} it {it}: "
                                f"cegar nicht mehr einbettbar")
                        continue
                    rr = K.raw_rel(st.spec, b, it)
                    emb_rel = rr.replace(".json.gz", "_embedding.json")
                    atomic_write_json(ctx.run_dir / emb_rel,
                                      {str(v): [int(q) for q in c] for v, c in emb.items()})
                    ctx.progress.state["current"] = {"arm": arm, **ident, "branch": b,
                                                     "it": it}
                    bqm = st.bqm(b)
                    ss, extra = K.qa_sample(bqm, emb, st.spec, base, sinfo, on_call,
                                            ctx.log)
                    extra.update({"reembedding": meta, "embedding_file": emb_rel})
                    write_gz_json(ctx.run_dir / rr, ss.to_serializable())
                    st.emb[b] = emb
                    itrec = st.apply(b, it, bqm, ss, extra, rr)
                    append_jsonl(iters_file(ctx, arm), {**ident, **itrec})
                    ctx.log(f"    {arm} {skey[1]} run {skey[2]} {b} it {it}: "
                            f"E_best={itrec['E_best']} p_gs={itrec['p_gs']} "
                            f"Zyklen+{len(itrec['cycles_added'])} "
                            f"-> {itrec['status_after'] or 'weiter'}")
                except BugAbort:
                    raise
                except Exception as e:
                    rec = FR._error_record(K.header(st.spec, "QA"), e)
                    ctx.progress.event("error", f"{arm} {skey[1]} run {skey[2]}: {e}")
                    finish(skey, st, rec)
            for skey in [k for k in order if k in states and states[k].finished()]:
                st = states[skey]
                finish(skey, st, st.record(K.header(st.spec, "QA")))


def phase_finalize(ctx):
    manifest = ctx.manifest()
    runs = {a: latest_records(read_jsonl(runs_file(ctx, a))) for a in ctx.arms}
    trig = {a: read_jsonl(triggers_file(ctx, a)) for a in ctx.arms}
    out = {"created": now_iso(), "config": ctx.config,
           "manifest_version": manifest["version"], "triggers": trig, "runs": runs}
    path = ctx.run_dir / "summary.json.gz"
    write_gz_json(path, out)
    ctx.log(f"  {path.name}: {sum(len(v) for v in runs.values())} Run-Records, "
            f"{path.stat().st_size / 1e6:.1f} MB")
    for a in ctx.arms:
        done = [r for r in runs[a] if r["status"] == "done"]
        c = sum(r["cegar"]["success"] for r in done)
        k = sum(r["control"]["success"] for r in done)
        both = sum(r["cegar"]["success"] and r["control"]["success"] for r in done)
        err = sum(r["status"] == "error" for r in runs[a])
        ctx.log(f"  {a}: {len(runs[a])} gescheiterte Basis-Runs, {len(done)} mit Ausloeser; "
                f"geloest cegar {c}, Kontrolle {k}, beide {both}, nur cegar {c - both}, "
                f"nur Kontrolle {k - both}; Fehler {err}")


FUNCS = {"env": phase_env, "setup": phase_setup, "sa": phase_sa, "qa": phase_qa,
         "finalize": phase_finalize}


# ---------------------------------------------------------------------------
def parse_args(argv):
    ap = argparse.ArgumentParser(description="cycle_static_local (siehe README)")
    ap.add_argument("--phase", default="all")
    ap.add_argument("--mock-qpu", dest="mock_qpu", action="store_true")
    ap.add_argument("--smoke", action="store_true",
                    help="echte QPU, aber mit --instances/--run_indices eingeschraenkt")
    ap.add_argument("--resume", default=None)
    ap.add_argument("--base", default=None)
    ap.add_argument("--arms", default=",".join(C.ARMS))
    ap.add_argument("--cycle_term", default="cascade", choices=C.CYCLE_TERMS,
                    help="Zyklus-Term des cegar-Zweigs (log: experiments/cycle_static_log)")
    ap.add_argument("--cycle_colors", default="found", choices=C.CYCLE_COLORS,
                    help="all: jeden Zyklus in allen Farben verbieten (nur Edge-Arme)")
    ap.add_argument("--workers", type=int, default=None)
    ap.add_argument("--budget_s", type=float, default=None)
    ap.add_argument("--instances", default=None,
                    type=lambda s: [p.strip() for p in s.split(",") if p.strip()])
    ap.add_argument("--run_indices", default=None,
                    type=lambda s: [int(p) for p in s.split(",") if p.strip()])
    return ap.parse_args(argv)


def main(argv=None):
    args = parse_args(sys.argv[1:] if argv is None else argv)
    phases = PHASES if args.phase == "all" else [p.strip() for p in args.phase.split(",")]
    if set(phases) - set(PHASES):
        sys.exit(f"[X] Unbekannte Phase(n): {set(phases) - set(PHASES)}")
    ctx = Ctx(args)
    ctx.log("=" * 72)
    ctx.log(f"cycle_static_local  mode={ctx.mode}  arms={ctx.arms}  "
            f"max_iter={C.CEGAR_MAX_ITER}  workers={ctx.workers}")
    ctx.log(f"Run-Verzeichnis: {ctx.run_dir}")
    ctx.log(f"Basislauf: {ctx.base_dir}")
    ctx.log(f"Phasen: {phases}")
    try:
        for ph in phases:
            t0 = time.time()
            ctx.progress.phase(ph)
            ctx.log(f"\n[{ph}]")
            FUNCS[ph](ctx)
            ctx.progress.phase_done(ph)
            ctx.log(f"  ({time.time() - t0:.1f} s)")
            if ctx.progress.state["status"] == "budget_stop":
                break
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

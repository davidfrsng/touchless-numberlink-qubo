"""Prueft einen gebauten Datensatz unabhaengig vom Build-Code.

Aufruf: python experiments/dataset/tests/check_dataset.py <datensatz_dir>
        [--raw_sample=N] [--all_raw] [--workers=N]

 1. Dateien: alle Dateien des Manifests vorhanden, Groesse und SHA-256 stimmen;
    jede Tabelle hat genau die Spalten und Typen des Schemas und die
    Zeilenzahl des Manifests; CSV-Kopien haben dieselben Zeilen.
 2. Schluessel eindeutig, alle Verweise aufloesbar (instance, run_uid,
    iteration_uid, embedding_sha256); reads/reads_samples haben pro Iteration
    genau die Zeilen 0..n_rows-1 und dieselben Schluesselspalten.
 3. Vollstaendigkeit gegen die Original-Records in meta/ (die Kopien sind
    identisch zu results/): jeder Run, jeder Zyklus-Run, jede Iteration ist
    genau einmal da; Status, Erfolg und Kennzahlen stimmen.
 4. Rohdaten (Stichprobe oder --all_raw): jede Zeile jeder gepruefen Iteration
    gegen die Rohdatei: Energie, Haeufigkeit, Chain-Breaks, Bitstring;
    Basis-Energie mit neu gebautem Basis-QUBO, Energie im cegar-Zweig mit dem
    aus trigger_cycles + cycles_added neu gebauten CEGAR-QUBO; Verletzungen
    neu berechnet; Hamming aus instance_arm.solution_packed.
 5. Abgeleitete Spalten (alle Zeilen): solved, Reads bei E_min, Basis-
    Energien, best_*, runs.best_*, cycle_runs.*_solved_it/_best_base_energy,
    cycle_instance_arm und instance_arm neu berechnet.
Exit 0 = alles ok, 1 = Probleme (werden aufgelistet).
"""
import argparse
import gzip
import hashlib
import json
import math
import multiprocessing as mp
import random
import sys
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow.parquet as pq

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "src"))
import final_experiment  # noqa: E402,F401
import dimod  # noqa: E402
from final_experiment.model import Model, grid_to_board, load_instance, preprocess, to_bqm  # noqa: E402
from qubo import add_cycle_penalty  # noqa: E402
from qubo.cycle_log import add_cycle_penalty_log  # noqa: E402
import cycle_static_local  # noqa: E402,F401  (setzt die Modulpfade)
from cycle_static_local.core import expand_all_colors  # noqa: E402
from qubo.violations import ReadChecker  # noqa: E402
from dataset import config as C  # noqa: E402
from dataset.schema import KEYS, TABLES, arrow_schema  # noqa: E402

ISSUES = []
EPS = 1e-6
LN01 = math.log(0.01)


def issue(msg):
    ISSUES.append(msg)


def jl(p):
    return [json.loads(l) for l in open(p, encoding="utf-8") if l.strip()]


def sha256_file(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def tkey(df, cols):
    """Schluessel als Tupel; leere annealing_time_us -> -1."""
    return list(zip(*[df[c].fillna(-1).astype(int) if c == "annealing_time_us" else df[c]
                      for c in cols]))


# ------------------------------------------------------------ 1 Dateien

def check_files(d, man):
    for rel, info in man["files"].items():
        p = d / rel
        if not p.exists():
            issue(f"Datei fehlt: {rel}")
        elif p.stat().st_size != info["bytes"] or sha256_file(p) != info["sha256"]:
            issue(f"Datei veraendert: {rel}")
    for name in TABLES:
        pf = pq.ParquetFile(d / f"{name}.parquet")
        if pf.schema_arrow != arrow_schema(name):
            issue(f"{name}: Schema der Datei != schema.py")
        if pf.metadata.num_rows != man["tables"][name]["rows"]:
            issue(f"{name}: {pf.metadata.num_rows} Zeilen != Manifest")
        csv = d / "csv" / f"{name}.csv"
        if csv.exists():
            n = len(pd.read_csv(csv, usecols=[0]))
            if n != pf.metadata.num_rows:
                issue(f"{name}.csv: {n} Zeilen != Parquet")
    readme = (d / "README.md").read_text(encoding="utf-8")
    for name, cols in TABLES.items():
        for c, _, _ in cols:
            if f"`{c}`" not in readme:
                issue(f"README: Spalte {name}.{c} fehlt im Datenverzeichnis")


# ------------------------------------------------------------ 2 Schluessel

def check_keys(T):
    for name, key in KEYS.items():
        if name in ("reads", "reads_samples"):
            continue
        df = T[name]
        k = tkey(df, key)
        if len(set(k)) != len(k):
            issue(f"{name}: Schluessel {key} nicht eindeutig")
    inst = set(T["instances"].instance)
    for name in ("instance_arm", "runs", "cycle_runs", "iterations", "cycle_instance_arm",
                 "embeddings"):
        bad = set(T[name].instance) - inst
        if bad:
            issue(f"{name}: unbekannte Instanzen {sorted(bad)[:3]}")
    arm_keys = set(tkey(T["instance_arm"], KEYS["instance_arm"]))
    if set(tkey(T["runs"], KEYS["instance_arm"])) - arm_keys:
        issue("runs: (instance, arm, zeit) ohne instance_arm")
    runs = T["runs"].set_index("run_uid")
    for name in ("cycle_runs", "iterations"):
        df = T[name]
        if not set(df.run_uid) <= set(runs.index):
            issue(f"{name}: run_uid ohne Run")
            continue
        a = tkey(df, KEYS["runs"])
        b = tkey(runs.loc[df.run_uid].reset_index(), KEYS["runs"])
        if a != b:
            issue(f"{name}: Schluesselspalten passen nicht zum run_uid")
    it = T["iterations"]
    uids = set(it.iteration_uid)
    sv = T["sample_variables"]
    if set(sv.iteration_uid) != uids or len(sv) != len(uids):
        issue("sample_variables: nicht genau eine Zeile pro Iteration")
    emb = set(T["embeddings"].embedding_sha256)
    for name in ("instance_arm", "iterations"):
        bad = set(T[name].embedding_sha256.dropna()) - emb
        if bad:
            issue(f"{name}: embedding_sha256 ohne Embedding ({len(bad)})")


def check_read_tables(d, T):
    """reads und reads_samples: pro Iteration genau die Zeilen 0..n_rows-1."""
    it = T["iterations"].set_index("iteration_uid")
    keycols = ["iteration_uid", "instance", "arm", "annealing_time_us", "run_index",
               "cycle_run", "branch", "it", "read"]
    for name in ("reads", "reads_samples"):
        df = pd.read_parquet(d / f"{name}.parquet", columns=keycols)
        g = df.groupby("iteration_uid")["read"].agg(["count", "min", "max", "nunique"])
        if set(g.index) != set(it.index):
            issue(f"{name}: Iterationen fehlen oder ueberzaehlig")
            continue
        n = it.loc[g.index, "n_rows"]
        if not ((g["count"] == n) & (g["min"] == 0) & (g["max"] == n - 1)
                & (g["nunique"] == n)).all():
            issue(f"{name}: Zeilen pro Iteration != 0..n_rows-1")
        first = df.drop_duplicates("iteration_uid").set_index("iteration_uid")
        for c in keycols[1:-1]:
            a, b = first[c], it.loc[first.index, c]
            if c == "annealing_time_us":
                a, b = a.fillna(-1), b.fillna(-1)
            if not (a.values == b.values).all():
                issue(f"{name}: Spalte {c} passt nicht zu iterations")
        if name == "reads":
            T["_reads_key_ok"] = True


# ------------------------------------------------------------ 3 Records

def check_records(d, T, man):
    meta = d / "meta"
    base = meta / C.BASE_RUN
    insts = set(T["instances"].instance)
    for p in sorted(base.glob("runs_*.jsonl")):
        src = C.RESULTS / C.BASE_RUN / p.name
        if src.exists() and sha256_file(src) != sha256_file(p):
            issue(f"meta: {p.name} weicht vom Original ab")
    runs = T["runs"]
    rk = dict(zip(tkey(runs, KEYS["runs"]), runs.index))
    it = T["iterations"]
    itk = dict(zip(tkey(it, KEYS["iterations"]), it.index))
    seen_runs, seen_its = set(), set()
    for arm in C.ARMS:
        for rec in jl(base / f"runs_{arm}.jsonl"):
            if rec["instance"] not in insts:
                continue
            k = (rec["instance"], arm, rec.get("annealing_time_us") or -1, rec["run_index"])
            if k not in rk:
                issue(f"runs: fehlt {k}")
                continue
            row = runs.loc[rk[k]]
            seen_runs.add(k)
            for f in ("status", "success", "seed", "host"):
                v = rec.get(f)
                if not (v == row[f] or (v is None and pd.isna(row[f]))):
                    issue(f"runs {k}: {f} {row[f]!r} != Record {v!r}")
            for x in rec["iterations"]:
                ik = k + (C.BASE, C.BASE, x["it"])
                seen_its.add(ik)
                _cmp_it(it, itk, ik, x)
    if len(seen_runs) != len(runs):
        issue(f"runs: {len(runs) - len(seen_runs)} Zeilen ohne Record")
    cr = T["cycle_runs"]
    crk = dict(zip(tkey(cr, KEYS["cycle_runs"]), cr.index))
    n_cr = 0
    for crun, info in man["sources"]["cycle_runs"].items():
        rd = meta / info["dir"] / crun
        for p in [rd / f"runs_{a}.jsonl" for a in info["arms"]]:
            for rec in jl(p):
                if rec["instance"] not in insts:
                    continue
                n_cr += 1
                k = (rec["instance"], rec["arm"], rec.get("annealing_time_us") or -1,
                     rec["run_index"], crun)
                if k not in crk:
                    issue(f"cycle_runs: fehlt {k}")
                    continue
                row = cr.loc[crk[k]]
                if row["status"] != rec["status"]:
                    issue(f"cycle_runs {k}: status")
                for b in C.BRANCHES:
                    if not rec.get(b):
                        continue
                    if row[f"{b}_status"] != rec[b]["status"]:
                        issue(f"cycle_runs {k}: {b}_status")
                    for x in rec[b]["iterations"]:
                        ik = k[:4] + (crun, b, x["it"])
                        seen_its.add(ik)
                        _cmp_it(it, itk, ik, x)
    if n_cr != len(cr):
        issue(f"cycle_runs: {len(cr)} Zeilen, {n_cr} Records")
    if len(seen_its) != len(it):
        issue(f"iterations: {len(it)} Zeilen, {len(seen_its)} Iterationen in den Records")


def _cmp_it(it, itk, ik, x):
    if ik not in itk:
        issue(f"iterations: fehlt {ik}")
        return
    row = it.loc[itk[ik]]
    for f in ("num_reads", "E_best", "n_reads_at_E_min", "p_gs", "qpu_access_time_us",
              "cpu_time_s", "chain_strength", "embedding_sha256", "seed", "problem_id"):
        v = x.get(f)
        w = row[f]
        if v is None:
            if not pd.isna(w):
                issue(f"iterations {ik}: {f} {w!r} statt leer")
        elif isinstance(v, float):
            if abs(v - w) > EPS * max(1, abs(v)):
                issue(f"iterations {ik}: {f} {w!r} != {v!r}")
        elif v != w:
            issue(f"iterations {ik}: {f} {w!r} != {v!r}")


# ------------------------------------------------------------ 4 Rohdaten

_M = {}


def _model(inst_rec, enc):
    k = (inst_rec["instance"], enc)
    if k not in _M:
        inst = load_instance(inst_rec["path"])
        m = Model(inst, enc, preprocess(inst)[0])
        ref = grid_to_board(json.loads(inst_rec["reference_solution"]))
        _M[k] = (inst, m, ReadChecker(inst, enc, ref, m.var_of))
    return _M[k]


def raw_job(job):
    """Alle gewaehlten Iterationen einer (Instanz, Arm) gegen ihre Rohdateien."""
    d, inst_name, arm_name, items = job
    flt = [("instance", "==", inst_name), ("arm", "==", arm_name)]
    R_ = pd.read_parquet(Path(d) / "reads.parquet", filters=flt)
    S_ = pd.read_parquet(Path(d) / "reads_samples.parquet", filters=flt)
    V_ = pd.read_parquet(Path(d) / "sample_variables.parquet", filters=flt)
    out = []
    for it, inst_rec, arm_row, cegar_cycles in items:
        u = it["iteration_uid"]
        try:
            out += raw_iteration(it, inst_rec, arm_row, cegar_cycles,
                                 R_[R_.iteration_uid == u].sort_values("read"),
                                 S_[S_.iteration_uid == u].sort_values("read"),
                                 V_[V_.iteration_uid == u])
        except Exception as e:      # Pruefung selbst gescheitert -> als Problem melden
            out.append(f"iteration {u}: Pruefung abgebrochen ({type(e).__name__}: {e})")
    return out


def raw_iteration(it, inst_rec, arm_row, cegar_cycles, reads, smp, var):
    """Eine Iteration gegen ihre Rohdatei. -> Liste von Problemen"""
    out = []
    enc = it["encoding"]
    inst, m, chk = _model(inst_rec, enc)
    with gzip.open(C.RESULTS / it["raw_file"], "rt", encoding="utf-8") as f:
        ss = dimod.SampleSet.from_serializable(json.load(f))
    tag = f"iteration {it['iteration_uid']} ({it['raw_file']})"
    order = [int(v) for v in ss.variables]
    if not (len(reads) == len(smp) == len(ss.record) and len(var) == 1):
        return [f"{tag}: {len(reads)} reads / {len(smp)} samples / {len(var)} Variablenzeilen, "
                f"Rohdatei {len(ss.record)} Zeilen"]
    if list(var.variables.iloc[0]) != order:
        return [f"{tag}: Variablenreihenfolge != Rohdatei"]
    S = np.asarray(ss.record.sample).astype(np.uint8)
    n = len(order)
    bits = np.stack([np.unpackbits(np.frombuffer(b, np.uint8))[:n] for b in smp.sample_packed])
    if not (bits == S).all():
        out.append(f"{tag}: Bitstrings != Rohdatei")
    if not np.allclose(reads.energy.values, ss.record.energy, atol=EPS):
        out.append(f"{tag}: energy != Rohdatei")
    if not (reads.num_occurrences.values == ss.record.num_occurrences).all():
        out.append(f"{tag}: num_occurrences != Rohdatei")
    if "chain_break_fraction" in ss.record.dtype.names:
        if not np.allclose(reads.chain_break_fraction.values,
                           ss.record.chain_break_fraction.astype(np.float32), atol=1e-7):
            out.append(f"{tag}: chain_break_fraction != Rohdatei")
    elif reads.chain_break_fraction.notna().any():
        out.append(f"{tag}: chain_break_fraction ohne Rohdaten")
    samples = [dict(zip(order, row)) for row in bits.tolist()]
    pos = {v: j for j, v in enumerate(order)}
    bv = list(m.bqm.variables)
    base = m.bqm.energies((bits[:, [pos[v] for v in bv]], bv))
    if not np.allclose(reads.base_energy.values, base, atol=EPS):
        out.append(f"{tag}: base_energy != neu gebautes Basis-QUBO")
    if it["branch"] == "cegar":
        # wie RunState: Term nach Variante (Kaskade bzw. log-Term); bei log_allcolors die
        # Ausloeser-Zyklen in alle Farben erweitert (die Iterationen zeichnen ihre Terme schon
        # vollstaendig auf); bereits bestrafte Zyklen werden uebersprungen
        trig_c, added_c = cegar_cycles
        variant = it.get("cycle_variant") or "cascade"
        if variant == "log_allcolors":
            trig_c = expand_all_colors(trig_c, m.var_of, inst.NUM_COLORS)
        add_term = add_cycle_penalty_log if variant in ("log", "log_allcolors") else add_cycle_penalty
        Q, na, seen = dict(m.Q), list(m.next_aux), set()
        for c in list(trig_c) + list(added_c):
            key = (int(c["color"]), frozenset(int(v) for v in c["var_ids"]))
            if key in seen:
                continue
            seen.add(key)
            add_term(Q, [int(v) for v in c["var_ids"]], na, arm_row["cycle_penalty_P"])
        bqm = to_bqm(Q, inst, enc)
        if set(bqm.variables) != set(order):
            out.append(f"{tag}: Variablen des neu gebauten CEGAR-QUBOs != Rohdatei")
        else:
            cv = list(bqm.variables)
            e = bqm.energies((bits[:, [pos[v] for v in cv]], cv))
            if not np.allclose(reads.energy.values, e, atol=EPS):
                out.append(f"{tag}: energy != neu gebautes CEGAR-QUBO")
    elif not np.allclose(reads.energy.values, base, atol=EPS):
        out.append(f"{tag}: energy != Basis-QUBO")
    cols = ["class", "coverage", "coverage_empty", "coverage_multi", "degree", "n_cycles",
            "disconnected_cells", "correct_cells", "hamming", "edge_degree", "edge_cycles"]
    sv = list(arm_row["solution_variables"])
    sol = np.unpackbits(np.frombuffer(arm_row["solution_packed"], np.uint8))[:len(sv)]
    logical = [(v, b) for v, b in zip(sv, sol) if v < arm_row["n_logical"]]
    for j, (s, (_, r)) in enumerate(zip(samples, reads.iterrows())):
        res = chk.check(s)
        for c in cols:
            a, b = res[c], r[c]
            if not (a == b or (a is None and pd.isna(b))):
                out.append(f"{tag} read {j}: {c} {b!r} != neu berechnet {a!r}")
                break
        if list(r["cycle_lengths"]) != res["cycle_lengths"]:
            out.append(f"{tag} read {j}: cycle_lengths")
        ham = sum(int(s.get(v, 0)) != int(b) for v, b in logical)
        if ham != r["hamming"]:
            out.append(f"{tag} read {j}: hamming {r['hamming']} != aus solution_packed {ham}")
        if len(out) > 5:
            break
    return out


def check_raw(d, T, n_sample, all_raw, workers):
    it = T["iterations"]
    inst = T["instances"].set_index("instance")
    arm = T["instance_arm"]
    arm_rows = {k: r for k, (_, r) in zip(tkey(arm, KEYS["instance_arm"]), arm.iterrows())}
    cr = T["cycle_runs"]
    trig = {(u, c): json.loads(t) for u, c, t in zip(cr.run_uid, cr.cycle_run, cr.trigger_cycles)
            if isinstance(t, str)}
    added = {}
    for _, r in it[it.branch == "cegar"].sort_values("it").iterrows():
        added.setdefault((r.run_uid, r.cycle_run), []).append((r.it, json.loads(r.cycles_added)))
    if all_raw:
        pick = list(it.index)
    else:
        rng = random.Random(1)
        pick = set(rng.sample(list(it.index), min(n_sample, len(it))))
        for b in ("cegar", "control"):     # jeden Zweig und jede Quelle mindestens einmal
            for (a, c), g in it[it.branch == b].groupby(["arm", "cycle_run"]):
                pick.add(g.index[0])
        pick = sorted(pick)
    groups = defaultdict(list)
    for i in pick:
        r = it.loc[i]
        cycles = ([], [])                 # (Ausloeser-Zyklen, in frueheren Iterationen hinzugefuegte)
        if r.branch == "cegar":
            prior = []
            for k, ca in added.get((r.run_uid, r.cycle_run), []):
                if k < r.it:
                    prior += ca
            cycles = (list(trig[(r.run_uid, r.cycle_run)]), prior)
        ak = (r.instance, r.arm, -1 if pd.isna(r.annealing_time_us) else int(r.annealing_time_us))
        ir = inst.loc[r.instance].to_dict()
        ir["instance"] = r.instance
        groups[(r.instance, r.arm)].append((r.to_dict(), ir, arm_rows[ak].to_dict(), cycles))
    jobs = [(str(d), i, a, items) for (i, a), items in sorted(groups.items())]
    if workers > 1:
        with mp.Pool(workers) as pool:
            res = pool.map(raw_job, jobs, chunksize=1)
    else:
        res = [raw_job(j) for j in jobs]
    for r in res:
        ISSUES.extend(r)
    return len(pick)


# ------------------------------------------------------------ 5 Abgeleitet

def check_derived(d, T):
    it = T["iterations"].set_index("iteration_uid")
    arm = T["instance_arm"]
    emin = {(i, e): v for i, e, v in zip(arm.instance, arm.encoding, arm.E_min)}
    reads = pd.read_parquet(d / "reads.parquet", columns=[
        "iteration_uid", "read", "energy", "base_energy", "num_occurrences", "class",
        "coverage", "degree", "n_cycles", "disconnected_cells", "hamming", "correct_cells"])
    em = it.apply(lambda r: emin[(r.instance, r.encoding)], axis=1)
    reads["E_min"] = em.loc[reads.iteration_uid].values
    reads["at_min"] = reads.energy <= reads.E_min + EPS
    reads["sol_min"] = reads.at_min & (reads["class"] == "solution")
    reads["occ_min"] = reads.num_occurrences * reads.at_min
    reads["wb"] = reads.base_energy * reads.num_occurrences
    g = reads.groupby("iteration_uid")
    agg = pd.DataFrame({"solved": g.sol_min.any(), "n_min": g.occ_min.sum(),
                        "bmin": g.base_energy.min(), "wb": g.wb.sum(),
                        "occ": g.num_occurrences.sum(), "emin_read": g.energy.min()})
    if not (agg.solved == it.loc[agg.index, "solved"]).all():
        issue("iterations.solved passt nicht zu den Reads")
    if not (agg.n_min == it.loc[agg.index, "n_reads_at_E_min"]).all():
        issue("iterations.n_reads_at_E_min passt nicht zu den Reads")
    if not np.allclose(agg.bmin, it.loc[agg.index, "base_energy_min"]):
        issue("iterations.base_energy_min passt nicht")
    if not np.allclose(agg.wb / agg.occ, it.loc[agg.index, "base_energy_mean"]):
        issue("iterations.base_energy_mean passt nicht")
    if not np.allclose(agg.emin_read, it.loc[agg.index, "E_best"]):
        issue("iterations.E_best passt nicht zu den Reads")
    first = reads.loc[reads.groupby("iteration_uid").energy.idxmin()].set_index("iteration_uid")
    if not (first.read == it.loc[first.index, "best_read"]).all():
        issue("iterations.best_read ist nicht der erste Read mit niedrigster Energie")
    for c in ("class", "coverage", "degree", "n_cycles", "disconnected_cells", "hamming",
              "correct_cells"):
        if not (first[c].values == it.loc[first.index, f"best_{c}"].values).all():
            issue(f"iterations.best_{c} != Read best_read")
    base = it[it.branch == "base"]
    if not np.allclose(reads.energy[reads.iteration_uid.isin(base.index)],
                       reads.base_energy[reads.iteration_uid.isin(base.index)]):
        issue("Basis-Iterationen: energy != base_energy")
    runs = T["runs"].set_index("run_uid")
    b = base.reset_index().set_index("run_uid")
    for c in [c for c in runs.columns if c.startswith("best_") and c not in
              ("best_board", "best_board_violations", "best_cycle_lengths")]:
        x, y = runs.loc[b.index, c], b[c]
        if not ((x.values == y.values) | (pd.isna(x.values) & pd.isna(y.values))).all():
            issue(f"runs.{c} != Basis-Iteration")
    # cycle_runs neu
    cr = T["cycle_runs"]
    itr = it.reset_index()
    for _, r in cr[cr.status == "done"].iterrows():
        e1 = b.loc[r.run_uid, "base_energy_min"]
        for br in C.BRANCHES:
            its = itr[(itr.run_uid == r.run_uid) & (itr.cycle_run == r.cycle_run)
                      & (itr.branch == br)].sort_values("it")
            sol = its[its.solved].it
            want = sol.iloc[0] if len(sol) else None
            got = r[f"{br}_solved_it"]
            if not (want == got or (want is None and pd.isna(got))):
                issue(f"cycle_runs run_uid {r.run_uid} {r.cycle_run}: {br}_solved_it")
            if bool(len(sol)) != bool(r[f"{br}_success"]):
                issue(f"cycle_runs run_uid {r.run_uid} {r.cycle_run}: {br}_success != Iterationen")
            best = min([e1] + list(its.base_energy_min))
            if abs(best - r[f"{br}_best_base_energy"]) > EPS:
                issue(f"cycle_runs run_uid {r.run_uid}: {br}_best_base_energy")
            if len(its) != r[f"{br}_iterations_used"]:
                issue(f"cycle_runs run_uid {r.run_uid}: {br}_iterations_used")
            if list(its.it) != list(range(2, 2 + len(its))):
                issue(f"cycle_runs run_uid {r.run_uid}: {br}-Iterationen nicht fortlaufend")
    # cycle_instance_arm neu
    cia = T["cycle_instance_arm"]
    ciak = dict(zip(tkey(cia, KEYS["cycle_instance_arm"]), cia.index))
    for k, g in cr.groupby(["instance", "arm", cr.annealing_time_us.fillna(-1), "cycle_run"]):
        k = (k[0], k[1], int(k[2]), k[3])
        if k not in ciak:
            issue(f"cycle_instance_arm: fehlt {k}")
            continue
        row = cia.loc[ciak[k]]
        t = g[g.status == "done"]
        c_ok, k_ok = t.cegar_success.astype(bool), t.control_success.astype(bool)
        want = {"n_base_failed": len(g), "n_triggered": len(t), "n_cegar_solved": c_ok.sum(),
                "n_control_solved": k_ok.sum(), "n_only_cegar": (c_ok & ~k_ok).sum(),
                "n_only_control": (k_ok & ~c_ok).sum()}
        for f, v in want.items():
            if row[f] != v:
                issue(f"cycle_instance_arm {k}: {f} {row[f]} != {v}")
        if len(t):
            em_ = emin[(k[0], k[1].split("_")[1])]
            for br, ok in (("cegar", c_ok), ("control", k_ok)):
                a = np.mean((t[f"{br}_best_base_energy"] - em_) / abs(em_) * 100)
                if abs(a - row[f"arpd_best_{br}_pct"]) > 1e-9:
                    issue(f"cycle_instance_arm {k}: arpd_best_{br}_pct")
                qa = k[1].startswith("qa_")
                tr = np.mean(t[f"{br}_qpu_access_time_us_to_solve"] / 1e6 if qa
                             else t[f"{br}_cpu_time_s_to_solve"])
                s = ok.mean()
                tts = math.inf if s <= 0 else (tr if s >= 1 else tr * LN01 / math.log1p(-s))
                if not (tts == row[f"tts99_{br}_s"] or abs(tts - row[f"tts99_{br}_s"]) < 1e-9 * tts):
                    issue(f"cycle_instance_arm {k}: tts99_{br}_s {row[f'tts99_{br}_s']} != {tts}")
    if len(ciak) != cr.groupby(["instance", "arm", cr.annealing_time_us.fillna(-1),
                                "cycle_run"]).ngroups:
        issue("cycle_instance_arm: ueberzaehlige Zeilen")
    # instance_arm neu (Hauptlauf)
    runs_r = T["runs"]
    for k, g in runs_r.groupby(["instance", "arm", runs_r.annealing_time_us.fillna(-1)]):
        row = arm[(arm.instance == k[0]) & (arm.arm == k[1])
                  & (arm.annealing_time_us.fillna(-1) == k[2])].iloc[0]
        its = base.reset_index().set_index("run_uid").reindex(g.run_uid)
        n_solved = int(g.success.sum())
        if row.n_runs != len(g) or row.n_solved != n_solved:
            issue(f"instance_arm {k}: n_runs/n_solved")
        if (g.status == "not_embeddable").any():
            if row.p_gs != 0 or not math.isinf(row.tts99_s):
                issue(f"instance_arm {k}: nicht einbettbar, aber p_gs/TTS gesetzt")
            continue
        p = its.n_reads_at_E_min.sum() / its.num_reads.sum()
        if abs(p - row.p_gs) > 1e-12:
            issue(f"instance_arm {k}: p_gs")
        t = (np.mean(its.qpu_access_time_us / its.num_reads) * 1e-6 if k[1].startswith("qa_")
             else np.mean(its.cpu_time_s / its.num_reads))
        tts = math.inf if p <= 0 else (t if p >= 1 else t * LN01 / math.log1p(-p))
        if not (tts == row.tts99_s or abs(tts - row.tts99_s) < 1e-9 * tts):
            issue(f"instance_arm {k}: tts99_s")


def headline(T):
    """Kennzahlen zum Vergleich mit den bisherigen Auswertungen."""
    cia = T["cycle_instance_arm"]
    out = cia.groupby(["cycle_run", "arm"])[["n_triggered", "n_cegar_solved", "n_control_solved",
                                             "n_only_cegar", "n_only_control"]].sum()
    print(out.to_string())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("dir")
    ap.add_argument("--raw_sample", type=int, default=300)
    ap.add_argument("--all_raw", action="store_true")
    ap.add_argument("--workers", type=int, default=1)
    a = ap.parse_args()
    d = Path(a.dir)
    man = json.loads((d / "dataset_manifest.json").read_text(encoding="utf-8"))
    T = {n: pd.read_parquet(d / f"{n}.parquet") for n in TABLES
         if n not in ("reads", "reads_samples")}
    steps = [("Dateien", lambda: check_files(d, man)), ("Schluessel", lambda: check_keys(T)),
             ("Read-Tabellen", lambda: check_read_tables(d, T)),
             ("Records", lambda: check_records(d, T, man)),
             ("Abgeleitete Spalten", lambda: check_derived(d, T))]
    for name, f in steps:
        n0 = len(ISSUES)
        f()
        print(f"{name}: {'ok' if len(ISSUES) == n0 else f'{len(ISSUES) - n0} Probleme'}",
              flush=True)
    n0 = len(ISSUES)
    n = check_raw(d, T, a.raw_sample, a.all_raw, a.workers)
    print(f"Rohdaten ({n} Iterationen): {'ok' if len(ISSUES) == n0 else f'{len(ISSUES) - n0} Probleme'}")
    headline(T)
    if ISSUES:
        print(f"\n{len(ISSUES)} PROBLEME:")
        for x in ISSUES[:60]:
            print("  -", x)
        return 1
    print("\nOK - Datensatz vollstaendig und konsistent")
    return 0


if __name__ == "__main__":
    sys.exit(main())

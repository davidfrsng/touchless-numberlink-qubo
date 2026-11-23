"""Baut den Datensatz: Tabellen (Parquet, kleine zusaetzlich CSV), meta/,
README mit Datenverzeichnis und dataset_manifest.json.

build(out_dir, cycle_runs=None, instances=None, workers=1)
"""
import hashlib
import json
import math
import multiprocessing as mp
import shutil
import subprocess
import time
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq

from . import config as C
from . import records as R
from .reads import TOL, VIOL, process_group, setup
from .readme import write_readme
from .schema import CSV_TABLES, KEYS, PA_TYPES, TABLES, arrow_schema, columns

COMPRESSION = "zstd"


def to_table(name, rows):
    """Zeilen (Dicts) -> Arrow-Tabelle exakt nach Schema."""
    cols = TABLES[name]
    known = {c[0] for c in cols}
    for r in rows:
        extra = [k for k in r if k not in known and not k.startswith("_")]
        if extra:
            raise R.UnknownField(f"{name}: Spalten nicht im Schema: {sorted(extra)}")
    arrays = []
    for c, typ, _ in cols:
        vals = [r.get(c) for r in rows]
        if typ == "json":
            vals = [None if v is None else json.dumps(v, sort_keys=False) for v in vals]
        elif typ == "bool":
            vals = [None if v is None else bool(v) for v in vals]
        elif typ.startswith("int"):
            vals = [None if v is None else int(v) for v in vals]
        elif typ.startswith("float"):
            vals = [None if v is None else float(v) for v in vals]
        try:
            arrays.append(pa.array(vals, type=PA_TYPES[typ]))
        except (pa.ArrowInvalid, pa.ArrowTypeError, OverflowError) as e:
            raise R.DataError(f"{name}.{c}: {e}") from None
    return pa.Table.from_arrays(arrays, schema=arrow_schema(name))


def check_keys(name, table):
    df = table.select(KEYS[name]).to_pandas()
    dup = df.duplicated(keep=False)
    if dup.any():
        raise R.DataError(f"{name}: doppelte Schluessel, z. B. {df[dup].head(3).to_dict('records')}")


def write_csv(table, path):
    df = table.to_pandas()
    for c, typ, _ in TABLES[path.stem]:
        if typ == "binary":
            df[c] = df[c].map(lambda b: None if b is None else b.hex())
        elif typ.startswith("list_"):
            df[c] = df[c].map(lambda v: None if v is None else json.dumps(list(map(_py, v))))
    df.to_csv(path, index=False)


def _py(x):
    return x.item() if hasattr(x, "item") else x


# ---------------------------------------------------------------- Reads

ITER_KEY_COLS = ["iteration_uid", "instance", "arm", "annealing_time_us", "run_index",
                 "cycle_run", "branch", "it"]


def _part_tables(it, part):
    n = len(part["energy"])
    key = {c: pa.array([it[c]] * n, type=arrow_schema("reads").field(c).type)
           for c in ITER_KEY_COLS}
    read = pa.array(np.arange(n, dtype=np.int32))
    rs = arrow_schema("reads")
    cols = dict(key, read=read,
                energy=pa.array(part["energy"], type=pa.float64()),
                base_energy=pa.array(part["base_energy"], type=pa.float64()),
                num_occurrences=pa.array(part["num_occurrences"].astype(np.int32)),
                chain_break_fraction=(pa.array(part["chain_break_fraction"].astype(np.float32))
                                      if part["chain_break_fraction"] is not None
                                      else pa.nulls(n, type=pa.float32())))
    for k in VIOL:
        cols[k] = pa.array(part["viol"][k], type=rs.field(k).type)
    reads = pa.Table.from_arrays([cols[c] for c in rs.names], schema=rs)
    ss = arrow_schema("reads_samples")
    samples = pa.Table.from_arrays(
        [key[c] for c in ITER_KEY_COLS] + [read, pa.array(part["samples"], type=pa.binary())],
        schema=ss)
    vs = arrow_schema("sample_variables")
    variables = pa.Table.from_arrays(
        [pa.array([it[c]], type=vs.field(c).type) for c in ITER_KEY_COLS]
        + [pa.array([len(part["variables"])], type=pa.int32()),
           pa.array([part["variables"]], type=pa.list_(pa.int32()))], schema=vs)
    return reads, samples, variables


def extract_reads(src, iterations, out, workers, e_min, log):
    by_uid = {it["iteration_uid"]: it for it in iterations}
    groups = defaultdict(list)
    for it in iterations:
        groups[(it["instance"], it["arm"])].append(it)
    man = {r["id"]: r for r in src.instances}
    order = sorted(groups, key=lambda g: (g[0], R.ARM_ORDER[g[1]]))
    jobs = [{"instance": man[i], "encoding": a.split("_")[1], "e_min": e_min[(i, a.split("_")[1])],
             "eps": src.cfg["gs_eps"], "iterations": groups[(i, a)]} for i, a in order]
    writers = {t: pq.ParquetWriter(out / f"{t}.parquet", arrow_schema(t), compression=COMPRESSION)
               for t in ("reads", "reads_samples", "sample_variables")}
    n_reads, t0 = 0, time.time()
    try:
        pool = mp.Pool(workers) if workers > 1 else None
        results = pool.imap(process_group, jobs) if pool else map(process_group, jobs)
        for gi, res in enumerate(results):
            for uid, d in res["derived"].items():
                it = by_uid[uid]
                for k, v in d.items():
                    if k == "beta_range" and it.get("beta_range") is not None:
                        continue      # Record-Wert, gegen die Rohdaten geprueft
                    it[k] = v
            # eine Row-Group pro (Instanz, Arm): schnelles Filtern, kleiner Footer
            tabs = [_part_tables(by_uid[uid], part) for uid, part in res["parts"]]
            for j, t in enumerate(("reads", "reads_samples", "sample_variables")):
                if tabs:
                    writers[t].write_table(pa.concat_tables([x[j] for x in tabs]),
                                           row_group_size=1 << 21)
            n_reads += sum(len(part["energy"]) for _, part in res["parts"])
            if gi % 20 == 0 or gi == len(jobs) - 1:
                log(f"  Reads: Gruppe {gi + 1}/{len(jobs)} ({order[gi][0]} {order[gi][1]}), "
                    f"{n_reads} Reads, {time.time() - t0:.0f} s")
        if pool:
            pool.close()
            pool.join()
    finally:
        for w in writers.values():
            w.close()
    missing = [it["iteration_uid"] for it in iterations if "n_rows" not in it]
    if missing:
        raise R.DataError(f"{len(missing)} Iterationen ohne Rohdaten, z. B. {missing[:3]}")
    return n_reads


# ---------------------------------------------------------------- meta

def copy_meta(src, out):
    meta = out / "meta"
    shutil.copytree(src.base_dir, meta / src.base_dir.relative_to(C.RESULTS),
                    ignore=shutil.ignore_patterns(*C.META_SKIP_DIRS))
    for cr, c in src.cycle.items():
        # nur die Dateien der gelesenen Arme (z. B. nicht die SA-Arme des QA-Laufs)
        other = [a for a in c["cfg"]["arms"] if a not in C.cycle_arms(cr)]
        skip = [*C.META_SKIP_DIRS, *(f"*_{a}.jsonl" for a in other)]
        shutil.copytree(c["dir"], meta / c["dir"].relative_to(C.RESULTS),
                        ignore=shutil.ignore_patterns(*skip))
    docs = meta / "docs"
    docs.mkdir(parents=True, exist_ok=True)
    for rel in ("experiments/final_experiment/README.md", "experiments/final_experiment/METHODS.md",
                "experiments/cycle_static_local/README.md", "src/qubo/violations.py",
                "src/qubo/cycles.py"):
        p = C.RESULTS.parent / rel
        if p.exists():
            shutil.copy2(p, docs / rel.replace("/", "__"))


def git_info():
    def run(*a):
        try:
            return subprocess.run(["git", *a], cwd=C.RESULTS.parent, capture_output=True,
                                  text=True, timeout=30).stdout.strip()
        except Exception:
            return None
    return {"commit": run("rev-parse", "HEAD"),
            "dirty_files": [l for l in (run("status", "--porcelain") or "").splitlines()
                            if not l.endswith("/") and "results/" not in l]}


def sha256_file(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


# ---------------------------------------------------------------- build

def build(out, cycle_runs=None, instances=None, workers=1, log=print):
    out = Path(out)
    if out.exists():
        raise FileExistsError(f"{out} existiert schon")
    t0 = time.time()
    src = R.Sources(cycle_runs, instances)
    log(f"Quellen: Hauptlauf {C.BASE_RUN}, Zyklus-Laeufe {list(src.cycle)}, "
        f"{len(src.instances)} Instanzen")
    models = {(r["id"], enc): setup(r, enc) for r in src.instances for enc in ("cell", "edge")}
    e_min = {(i, enc): src.preflight["instances"][i]["encodings"][enc]["E_min"]
             for i, enc in models}
    for (i, enc), (_, model, ref) in models.items():
        if abs(model.e_min(ref) - e_min[(i, enc)]) > TOL:
            raise R.DataError(f"{i}/{enc}: E_min aus dem Code != Preflight")
    rows = {"instances": R.instance_rows(src), "instance_arm": R.instance_arm_rows(src, models)}
    rows["runs"], run_uid = R.run_rows(src)
    rows["iterations"] = R.iteration_rows(src, run_uid)
    rows["cycle_runs"] = R.cycle_run_rows(src, run_uid)
    R.fill_base_lowest(rows["iterations"], rows["cycle_runs"])
    log(f"Records: {len(rows['runs'])} Runs, {len(rows['cycle_runs'])} Zyklus-Runs, "
        f"{len(rows['iterations'])} Iterationen ({time.time() - t0:.0f} s)")

    tmp = out.with_name(out.name + ".partial")
    if tmp.exists():
        shutil.rmtree(tmp)
    tmp.mkdir(parents=True)
    n_reads = extract_reads(src, rows["iterations"], tmp, workers, e_min, log)
    R.finish_cycle_runs(rows["cycle_runs"], rows["iterations"])
    rows["cycle_instance_arm"] = R.cycle_instance_arm_rows(rows["cycle_runs"], e_min)
    R.run_best_from_iterations(rows["runs"], rows["iterations"])
    rows["embeddings"] = R.embedding_rows(src, rows["iterations"])

    counts = {"reads": n_reads, "reads_samples": n_reads,
              "sample_variables": len(rows["iterations"])}
    for name in ("instances", "instance_arm", "runs", "cycle_runs", "iterations",
                 "cycle_instance_arm", "embeddings"):
        tab = to_table(name, rows[name])
        check_keys(name, tab)
        pq.write_table(tab, tmp / f"{name}.parquet", compression=COMPRESSION)
        if name in CSV_TABLES:
            (tmp / "csv").mkdir(exist_ok=True)
            write_csv(tab, tmp / "csv" / f"{name}.csv")
        counts[name] = tab.num_rows
    for name in ("reads", "reads_samples", "sample_variables"):
        if pq.ParquetFile(tmp / f"{name}.parquet").metadata.num_rows != counts[name]:
            raise R.DataError(f"{name}: Zeilenzahl der Datei passt nicht")
    copy_meta(src, tmp)

    manifest = {
        "created": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "build_wall_s": round(time.time() - t0, 1),
        "code": git_info(),
        "sources": {"base_run": C.BASE_RUN,
                    "cycle_runs": {cr: {"dir": C.cycle_dir(cr),
                                        "arms": list(C.cycle_arms(cr)),
                                        "variant": c["variant"],
                                        "primary": c["primary"],
                                        "sa_temperature": c["sa_temperature"],
                                        "iteration_rule": c["iteration_rule"]}
                                   for cr, c in src.cycle.items()},
                    "instances_filter": instances},
        "tables": {n: {"rows": counts[n], "columns": columns(n), "key": KEYS[n]}
                   for n in TABLES},
    }
    write_readme(tmp, manifest)
    files = sorted(p for p in tmp.rglob("*") if p.is_file())
    manifest["files"] = {p.relative_to(tmp).as_posix(): {"bytes": p.stat().st_size,
                                                         "sha256": sha256_file(p)} for p in files}
    (tmp / "dataset_manifest.json").write_text(json.dumps(manifest, indent=1), encoding="utf-8")
    tmp.rename(out)
    log(f"fertig: {out} ({time.time() - t0:.0f} s)")
    return manifest

"""Tests fuer src/dataset (ohne pytest).

Aufruf: python experiments/dataset/tests/test_build.py
Braucht den lokalen Hauptlauf und die Zyklus-Laeufe 2026-11-14_16-03-10_job228753
(SA cell) und 2026-11-14_16-03-10_job228754 (SA edge) unter results/.

  - Flatten/Schema: unbekanntes Feld, widerspruechliche Werte, Typen
  - Abgleich Record <-> Rohdaten: jede manipulierte Kennzahl wird erkannt
  - kleiner Build + check_dataset: ok; danach jede eingebaute Verfaelschung
    (Energie, Bit, fehlende Zeile, Klasse, Aggregat, ...) wird erkannt
"""
import copy
import json
import shutil
import sys
import traceback
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from dataset import config as C  # noqa: E402
from dataset import records as R  # noqa: E402
from dataset.build import build, sha256_file, to_table  # noqa: E402
from dataset.reads import process_group  # noqa: E402
from dataset.schema import arrow_schema  # noqa: E402
import check_dataset as CD  # noqa: E402

INST = "5x7_normal_v5"
CRUNS = ["2026-11-14_16-03-10_job228753", "2026-11-14_16-03-10_job228754"]
OUT = C.OUT_DIRS["test"] / "_unittest"


def raises(exc, f, text=""):
    try:
        f()
    except exc as e:
        assert text in str(e), f"Meldung {e!r} ohne {text!r}"
        return
    raise AssertionError(f"{exc.__name__} erwartet")


# ------------------------------------------------------------ Schema

def test_unknown_field_aborts():
    raises(R.UnknownField, lambda: R.take("runs", {"status": "solved", "neues_feld": 1}),
           "neues_feld")


def test_conflicting_values_abort():
    raises(R.DataError, lambda: R.take("runs", {"status": "solved"}, extra={"status": "x"}))


def test_dropped_fields_are_skipped():
    row = R.take("cycle_runs", {"trigger_instance": "a", "status": "done"})
    assert row == {"status": "done"}


def test_to_table_types_and_extra_columns():
    raises(R.UnknownField, lambda: to_table("embeddings", [{"embedding_sha256": "x", "neu": 1}]))
    t = to_table("embeddings", [{"embedding_sha256": "x", "chains": {"0": [1, 2]},
                                 "n_uses": 3, "max_chain_length": None}])
    assert t.schema == arrow_schema("embeddings")
    assert json.loads(t.column("chains")[0].as_py()) == {"0": [1, 2]}
    assert t.column("max_chain_length")[0].as_py() is None


# ------------------------------------------------------------ Record <-> Rohdaten

_JOB = {}


def job(arm, branch, cycle_run=None, cond=lambda it: True):
    """Echte Iteration (arm, branch[, Zyklus-Lauf, Bedingung]) der Testinstanz als Job."""
    if not _JOB:
        src = R.Sources(CRUNS, [INST])
        _, uid = R.run_rows(src)
        its = R.iteration_rows(src, uid)
        _JOB["src"], _JOB["its"] = src, its
    src, its = _JOB["src"], _JOB["its"]
    it = next(x for x in its if x["arm"] == arm and x["branch"] == branch
              and cycle_run in (None, x["cycle_run"]) and cond(x))
    rec = next(r for r in src.instances if r["id"] == INST)
    enc = arm.split("_")[1]
    e_min = src.preflight["instances"][INST]["encodings"][enc]["E_min"]
    return {"instance": rec, "encoding": enc, "e_min": e_min, "eps": src.cfg["gs_eps"],
            "iterations": [copy.deepcopy(it)]}


def test_untouched_iterations_pass():
    for arm, branch in (("sa_cell", "base"), ("qa_edge", "base"), ("sa_edge", "cegar"),
                        ("sa_cell", "cegar"), ("sa_edge", "control")):
        res = process_group(job(arm, branch))
        (uid, part), = res["parts"]
        assert len(part["energy"]) == res["derived"][uid]["n_rows"]


def test_manipulated_record_is_detected():
    cases = [
        ("sa_cell", "base", "num_reads", lambda v: v + 1, "num_reads"),
        ("sa_cell", "base", "energies_mean", lambda v: v + 0.01, "energies_mean"),
        ("qa_edge", "base", "energies_std", lambda v: v * 1.001, "energies_std"),
        ("qa_edge", "base", "E_best", lambda v: v - 1, "E_best"),
        ("qa_edge", "base", "n_reads_at_E_min", lambda v: v + 1, "E_min"),
        ("sa_cell", "cegar", "reads_at_E_min_by_class_valid", lambda v: v + 1, "Loesungs-Reads"),
        ("qa_edge", "base", "chain_break_fraction_mean", lambda v: v + 1e-3, "chain_break"),
        ("qa_cell", "base", "chain_break_fraction_max", lambda v: v + 1e-3, "chain_break"),
        ("sa_edge", "cegar", "beta_range", lambda v: [v[0] * 1.01, v[1]], "beta_range"),
    ]
    for arm, branch, field, f, text in cases:
        j = job(arm, branch, CRUNS[1] if field == "beta_range" else None)
        it = j["iterations"][0]
        it[field] = f(it[field])
        raises(R.DataError, lambda: process_group(j), text)
    j = job("sa_edge", "cegar", CRUNS[1])
    j["iterations"][0]["_check"]["base_energies_mean"] += 0.5
    raises(R.DataError, lambda: process_group(j), "base_energies.mean")
    j = job("sa_edge", "base", cond=lambda it: it["n_reads_at_E_min"] > 0)
    j["e_min"] += 1           # E_min falsch -> Reads bei E_min falsch gezaehlt
    raises(R.DataError, lambda: process_group(j))


# ------------------------------------------------------------ Build + Pruefung

def built():
    if not (OUT / "dataset_manifest.json").exists():
        if OUT.exists():
            shutil.rmtree(OUT)
        build(OUT, cycle_runs=CRUNS, instances=[INST], workers=4, log=lambda m: None)
    return OUT


def run_check(d):
    CD.ISSUES.clear()
    CD._M.clear()
    man = json.loads((d / "dataset_manifest.json").read_text(encoding="utf-8"))
    T = {n: pd.read_parquet(d / f"{n}.parquet") for n in man["tables"]
         if n not in ("reads", "reads_samples")}
    CD.check_files(d, man)
    CD.check_keys(T)
    CD.check_read_tables(d, T)
    CD.check_records(d, T, man)
    CD.check_derived(d, T)
    CD.check_raw(d, T, 0, True, 1)
    return list(CD.ISSUES)


def test_build_passes_check():
    issues = run_check(built())
    assert not issues, issues[:5]


def corrupt(name, f, table):
    """Kopie des Test-Datensatzes, Tabelle verfaelscht, Manifest-Hashes neu
    (damit nur die inhaltlichen Pruefungen den Fehler finden koennen)."""
    d = OUT.with_name("_unittest_corrupt")
    if d.exists():
        shutil.rmtree(d)
    shutil.copytree(built(), d)
    p = d / f"{table}.parquet"
    df = pd.read_parquet(p)
    df = f(df)
    pq.write_table(pa.Table.from_pandas(df, schema=arrow_schema(table), preserve_index=False), p)
    man = json.loads((d / "dataset_manifest.json").read_text(encoding="utf-8"))
    man["tables"][table]["rows"] = len(df)
    for rel in man["files"]:
        q = d / rel
        man["files"][rel] = {"bytes": q.stat().st_size, "sha256": sha256_file(q)}
    (d / "dataset_manifest.json").write_text(json.dumps(man), encoding="utf-8")
    csv = d / "csv" / f"{table}.csv"
    if csv.exists():
        df.to_csv(csv, index=False)
    return d


def _set(df, i, col, v):
    df = df.copy()
    df.at[df.index[i], col] = v
    return df


def _flip_bit(df):
    df = df.copy()
    b = bytearray(df.at[df.index[7], "sample_packed"])
    b[0] ^= 0x80
    df.at[df.index[7], "sample_packed"] = bytes(b)
    return df


def added_row(df):
    """Position einer cegar-Iteration mit neuen Zyklen, nach der der Zweig
    weiterlaeuft (sonst aendert sich kein spaeteres CEGAR-QUBO)."""
    c = df[df.branch == "cegar"]
    for pos, (i, r) in enumerate(df.iterrows()):
        if r.branch == "cegar" and r.cycles_added != "[]" and (
                (c.run_uid == r.run_uid) & (c.cycle_run == r.cycle_run) & (c.it > r.it)).any():
            return pos
    raise AssertionError("keine passende cegar-Iteration")


def test_corruptions_are_detected():
    def it_row(df, branch):
        return int(np.flatnonzero((df.branch == branch).values)[0])

    cases = [
        ("reads", lambda df: _set(df, 5, "energy", df.energy.iloc[5] + 1), "energy"),
        ("reads", lambda df: _set(df, 5, "base_energy", df.base_energy.iloc[5] + 1), "base_energy"),
        ("reads", lambda df: _set(df, 9, "degree", df.degree.iloc[9] + 1), "degree"),
        ("reads", lambda df: _set(df, 9, "hamming", df.hamming.iloc[9] + 1), "hamming"),
        ("reads", lambda df: _set(df, 9, "class", "cycle" if df["class"].iloc[9] != "cycle"
                                  else "invalid"), "class"),
        ("reads", lambda df: df.drop(df.index[3]), "Zeilen pro Iteration"),
        ("reads_samples", _flip_bit, "Bitstrings"),
        ("iterations", lambda df: _set(df, it_row(df, "cegar"), "solved",
                                       not df.solved.iloc[it_row(df, "cegar")]), "solved"),
        ("iterations", lambda df: _set(df, 0, "best_read", 99), "best_read"),
        ("iterations", lambda df: _set(df, 0, "p_gs", 0.123), "p_gs"),
        ("iterations", lambda df: _set(df, it_row(df, "cegar"), "base_energy_min", -1e9),
         "base_energy_min"),
        ("iterations", lambda df: _set(df, added_row(df), "cycles_added", "[]"), "CEGAR-QUBO"),
        ("runs", lambda df: _set(df, 0, "status", "kaputt"), "status"),
        ("cycle_runs", lambda df: _set(df, int(np.flatnonzero((df.status == "done").values)[0]),
                                       "cegar_solved_it", 7), "solved_it"),
        ("cycle_instance_arm", lambda df: _set(df, 0, "n_cegar_solved", 99), "n_cegar_solved"),
        ("cycle_instance_arm", lambda df: _set(df, 0, "tts99_cegar_s", 1.5), "tts99_cegar_s"),
        ("instance_arm", lambda df: _set(df, 2, "p_gs", 0.5), "p_gs"),
        ("instance_arm", lambda df: _set(df, 2, "n_logical", 1), "hamming"),
    ]
    for table, f, text in cases:
        issues = run_check(corrupt(table, f, table))
        assert any(text in x for x in issues), (table, text, issues[:4])
    # Verfaelschung einer Datei ohne neue Hashes -> Dateipruefung
    d = corrupt("reads", lambda df: df, "reads")
    with open(d / "csv" / "runs.csv", "a", encoding="utf-8") as fh:
        fh.write("x\n")
    assert any("Datei veraendert: csv/runs.csv" in x for x in run_check(d))


TESTS = [test_unknown_field_aborts, test_conflicting_values_abort, test_dropped_fields_are_skipped,
         test_to_table_types_and_extra_columns, test_untouched_iterations_pass,
         test_manipulated_record_is_detected, test_build_passes_check,
         test_corruptions_are_detected]

if __name__ == "__main__":
    failed = 0
    for t in TESTS:
        try:
            t()
            print(f"OK    {t.__name__}", flush=True)
        except Exception:
            failed += 1
            print(f"FEHLER {t.__name__}", flush=True)
            traceback.print_exc()
    for d in (OUT, OUT.with_name("_unittest_corrupt")):
        if d.exists():
            shutil.rmtree(d)
    print(f"\n{len(TESTS) - failed}/{len(TESTS)} Tests bestanden")
    sys.exit(1 if failed else 0)

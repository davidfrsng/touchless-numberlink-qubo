"""Unabhaengiges Audit eines Run-Verzeichnisses: rechnet die gespeicherten
Kennzahlen aus den Rohdaten neu nach, ohne den Runner-Code zu benutzen.

Geprueft:
  - Vollstaendigkeit: jede (Instanz, Arm, Run[, Annealing-Zeit]) genau einmal
    (letzter Nicht-Fehler-Record), nur erlaubte Status
  - Iteration 1 jedes Runs: Energien aus raw/ auf dem Basis-BQM aus qubos/ neu
    berechnet -> num_reads, E_best, n_reads_at_E_min, p_gs muessen stimmen
  - jeder Grundzustands-Read neu dekodiert + verifiziert -> Anzahl gueltiger Reads
    stimmt; Status "solved" nach Iteration 1 <=> gueltiger Read vorhanden
  - SA: Seed = 42 + r + 1000(i-1); QA: Annealing-Zeit im Record = angefordert,
    Chain-Strength = uniform_torque_compensation(bqm.spin, Faktor)
Aufruf: python experiments/final_experiment/tests/audit_run.py <run_dir>
"""
import gzip
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "src"))
import final_experiment  # noqa: E402,F401
from final_experiment.model import load_instance, preprocess  # noqa: E402

import dimod  # noqa: E402
import numpy as np  # noqa: E402
from dwave.embedding.chain_strength import uniform_torque_compensation  # noqa: E402
from qubo import reconstruct  # noqa: E402
from solution_verifier import verify  # noqa: E402

STATUSES = {"solved", "no_ground_state", "ground_state_invalid_no_cycle",
            "cegar_exhausted", "not_embeddable", "error"}


def jl(p):
    return [json.loads(l) for l in open(p, encoding="utf-8") if l.strip()] if p.exists() else []


def main(rd):
    rd = Path(rd)
    cfg = json.load(open(rd / "config.json", encoding="utf-8"))
    man = json.load(open(rd / "manifest.json", encoding="utf-8"))
    eps = cfg["gs_eps"]
    issues, checked = [], Counter()
    insts = {r["id"]: r for r in man["instances"]}
    bqms, models = {}, {}
    for arm in cfg["arms"]:
        enc = arm.split("_")[1]
        recs = jl(rd / f"runs_{arm}.jsonl")
        latest = {}
        for r in recs:
            k = (r["instance"], r["run_index"], r.get("annealing_time_us"))
            if k not in latest or r["status"] != "error" or latest[k]["status"] == "error":
                latest[k] = r
        times = cfg["annealing_times_us"] if arm.startswith("qa_") else [None]
        want = {(i, r, t) for i in insts for r in range(cfg["num_runs"]) for t in times}
        if set(latest) != want:
            issues.append(f"{arm}: fehlend {len(want - set(latest))}, zuviel {len(set(latest) - want)}")
        for k, r in latest.items():
            if r["status"] not in STATUSES:
                issues.append(f"{arm} {k}: unbekannter Status {r['status']}")
            if r["status"] in ("error", "not_embeddable"):
                checked[r["status"]] += 1
                continue
            iid = r["instance"]
            if (iid, enc) not in bqms:
                q = json.load(open(rd / "qubos" / f"{iid}__{enc}.json", encoding="utf-8"))
                bqms[(iid, enc)] = (dimod.BinaryQuadraticModel.from_serializable(q["bqm"]), q["E_min"])
                inst = load_instance(insts[iid]["path"])
                models[iid] = (inst, preprocess(inst)[0])
            bqm, e_min = bqms[(iid, enc)]
            inst, allowed = models[iid]
            it = r["iterations"][0]
            ss = dimod.SampleSet.from_serializable(json.load(gzip.open(rd / it["raw_file"], "rt")))
            e = bqm.energies(ss)
            occ = ss.record.num_occurrences
            n_gs = int(occ[e <= e_min + eps].sum())
            n_valid = 0
            for i in np.where(e <= e_min + eps)[0]:
                smp = dict(zip(ss.variables, map(int, ss.record.sample[i])))
                if not verify(inst, reconstruct(inst, smp, encoding=enc, allowed=allowed)):
                    n_valid += int(occ[i])
            exp = {"num_reads": int(occ.sum()), "E_best": float(e.min()),
                   "n_reads_at_E_min": n_gs, "p_gs": n_gs / int(occ.sum()),
                   "valid_reads": n_valid}
            got = {"num_reads": it["num_reads"], "E_best": it["E_best"],
                   "n_reads_at_E_min": it["n_reads_at_E_min"], "p_gs": it["p_gs"],
                   "valid_reads": it["reads_at_E_min_by_class"]["valid"]}
            for f in exp:
                if abs(exp[f] - got[f]) > 1e-9:
                    issues.append(f"{arm} {k} it1: {f} gespeichert {got[f]} != neu {exp[f]}")
            if len(r["iterations"]) == 1 and (r["status"] == "solved") != (n_valid > 0):
                issues.append(f"{arm} {k}: Status {r['status']} passt nicht zu {n_valid} gueltigen Reads")
            if arm.startswith("sa_"):
                for j in r["iterations"]:
                    if j["seed"] != 42 + r["run_index"] + 1000 * (j["it"] - 1):
                        issues.append(f"{arm} {k}: Seed {j['seed']} in Iteration {j['it']}")
            else:
                if it["annealing_time_us"] != k[2]:
                    issues.append(f"{arm} {k}: Annealing-Zeit {it['annealing_time_us']} != {k[2]}")
                cs = uniform_torque_compensation(bqm.spin, prefactor=cfg["params"][enc]["cs_prefactor"])
                if abs(cs - it["chain_strength"]) > 1e-9:
                    issues.append(f"{arm} {k}: chain_strength {it['chain_strength']} != {cs}")
                tim = it.get("timing", {}).get("qpu_anneal_time_per_sample")
                if not cfg.get("mock_qpu") and tim is not None and abs(tim - k[2]) > 1e-6:
                    issues.append(f"{arm} {k}: QPU-Timing anneal {tim} != {k[2]}")
            checked[r["status"]] += 1
    print(f"Audit {rd.name}: {sum(checked.values())} Runs geprueft {dict(checked)}")
    print("OK - alle Kennzahlen stimmen mit den Rohdaten ueberein" if not issues
          else f"{len(issues)} PROBLEME:\n  " + "\n  ".join(issues[:40]))
    return 1 if issues else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))

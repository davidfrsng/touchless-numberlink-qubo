"""Audit eines cycle_static_local-Laufs: Vollstaendigkeit, Gleichschritt der
Zweige, Status-Logik und alle Kennzahlen aus den Rohdaten neu berechnet.

Geprueft:
  - jeder gescheiterte Basis-Run im Umfang hat genau einen Trigger und einen
    Record (no_trigger <=> kein Zyklus in den Reads mit der niedrigsten Energie)
  - Iterationen beider Zweige fortlaufend ab 2; die Kontrolle hat gleich viele
    Iterationen wie cegar, ausser sie hat vorher geloest
  - Endstatus passt zur letzten Iteration (solved, no_cycle, no_new_cycle,
    exhausted, reembed_failed)
  - jede Iteration: Energien aus raw/ auf dem BQM neu berechnet (Kontrolle:
    Basis-QUBO; cegar: Basis-QUBO + Zyklus-Terme aus Trigger und vorigen
    Iterationen, unabhaengig mit add_cycle_penalty nachgebaut) ->
    num_reads, E_best, n_reads_at_E_min, Zahl der Zyklen in den Reads mit der
    niedrigsten Energie stimmen
  - SA: Seed = 42 + r + 1000(i - 1); QA: Annealing-Zeit, Embedding-Datei
    deckt alle Variablen ab
Aufruf: python experiments/cycle_static_local/tests/check_run.py <run_dir>
"""
import gzip
import json
import sys
from collections import Counter
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "src"))
import cycle_static_local  # noqa: E402,F401
from cycle_static_local import config as C  # noqa: E402
from cycle_static_local.core import expand_all_colors, sa_beta_range  # noqa: E402
from final_experiment.config import cycle_penalty, sa_seed  # noqa: E402
from final_experiment.model import Model, load_instance, preprocess, to_bqm  # noqa: E402
from qubo import add_cycle_penalty, reconstruct  # noqa: E402
from qubo.cycle_log import add_cycle_penalty_log  # noqa: E402
from qubo.cycles import find_genuine_cycles  # noqa: E402

import dimod  # noqa: E402


def jl(p):
    return [json.loads(l) for l in open(p, encoding="utf-8") if l.strip()] if p.exists() else []


def latest(recs):
    best = {}
    for r in recs:
        k = (r["instance"], r["run_index"], r.get("annealing_time_us"))
        if k not in best or r["status"] != "error" or best[k]["status"] == "error":
            best[k] = r
    return best


def load_ss(path):
    with gzip.open(path, "rt", encoding="utf-8") as f:
        return dimod.SampleSet.from_serializable(json.load(f))


def recompute(model, bqm, ss, e_min, eps):
    order = list(ss.variables)
    samples = ss.record.sample
    en = np.asarray(bqm.energies((samples, order)), dtype=float)
    occ = np.asarray(ss.record.num_occurrences, dtype=int)
    low = en.min()
    logical = [j for j, v in enumerate(order) if v < model.n_logical]
    seen, cyc = set(), set()
    for i in np.where(en <= low + eps)[0]:
        key = samples[i, logical].tobytes()
        if key in seen:
            continue
        seen.add(key)
        s = dict(zip(order, (int(b) for b in samples[i])))
        board = reconstruct(model.inst, s, encoding=model.encoding, allowed=model.allowed)
        for c in find_genuine_cycles(model.inst, model.encoding, board=board, sample=s,
                                     var_of=model.var_of):
            cyc.add((c["color"], frozenset(c["var_ids"])))
    return {"num_reads": int(occ.sum()), "E_best": float(low),
            "n_reads_at_E_min": int(occ[en <= e_min + eps].sum()), "n_cycles": len(cyc)}


def main(rd):
    rd = Path(rd)
    cfg = json.load(open(rd / "config.json", encoding="utf-8"))
    man = {r["id"]: r for r in json.load(open(rd / "manifest.json", encoding="utf-8"))["instances"]}
    base = Path(cfg["base_run"])
    if not base.is_dir():
        # config.json speichert den absoluten Pfad des Laufrechners; sonst im eigenen Repo suchen
        base = ROOT / "results" / "final_experiment" / base.name
    if not base.is_dir():
        raise SystemExit(f"Basis-Lauf nicht gefunden: {cfg['base_run']} (auch nicht {base})")
    eps, T, max_iter = cfg["gs_eps"], cfg["qa_annealing_time_us"], cfg["cegar_max_iter"]
    # ab 2026-10-20: SA in beiden Zweigen mit festem beta_range des Basis-QUBOs
    fixed_beta = str(cfg.get("sa_beta_range", "")).startswith("fest")
    # ab 2026-11-14: beide Zweige immer alle Iterationen bis max_iter
    fixed_iters = str(cfg.get("iteration_rule", "")).startswith("fixed")
    # Zyklus-Term (fehlt in Laeufen vor 2026-11-15: Kaskade)
    add_term = (add_cycle_penalty_log if cfg.get("cycle_term", "cascade") == "log"
                else add_cycle_penalty)
    all_colors = cfg.get("cycle_colors", "found") == "all"
    inst_f, run_f = cfg.get("instances_filter"), cfg.get("run_indices_filter")
    issues, checked = [], Counter()
    models = {}

    def model_of(iid, enc):
        if (iid, enc) not in models:
            inst = load_instance(man[iid]["path"])
            models[(iid, enc)] = Model(inst, enc, preprocess(inst)[0])
        return models[(iid, enc)]

    for arm in cfg["arms"]:
        enc = arm.split("_")[1]
        want = set()
        for r in latest(jl(base / f"runs_{arm}.jsonl")).values():
            if r["status"] != C.BASE_FAILED_STATUS:
                continue
            if arm.startswith("qa_") and r["annealing_time_us"] != T:
                continue
            if (inst_f and r["instance"] not in inst_f) or (run_f and r["run_index"] not in run_f):
                continue
            want.add((r["instance"], r["run_index"], r.get("annealing_time_us")))
        trig = {(t["instance"], t["run_index"], t.get("annealing_time_us")): t
                for t in jl(rd / f"triggers_{arm}.jsonl")}
        recs = latest(jl(rd / f"runs_{arm}.jsonl"))
        if set(trig) != want:
            issues.append(f"{arm}: Trigger fehlen {len(want - set(trig))}, zuviel {len(set(trig) - want)}")
        if set(recs) != want:
            issues.append(f"{arm}: Records fehlen {len(want - set(recs))}, zuviel {len(set(recs) - want)}")
        for k, r in recs.items():
            tag = f"{arm} {k}"
            t = trig.get(k)
            if r["status"] == "error":
                issues.append(f"{tag}: Status error ({r['error']['message']})")
                continue
            if r["status"] == "no_trigger":
                checked["no_trigger"] += 1
                if t and t["triggered"]:
                    issues.append(f"{tag}: no_trigger trotz Zyklen")
                continue
            checked["done"] += 1
            if not t or not t["triggered"]:
                issues.append(f"{tag}: Record ohne Ausloeser")
                continue
            m = model_of(k[0], enc)
            e_min = r["E_min"]
            # cegar-QUBO unabhaengig nachbauen: Basis + Trigger-Zyklen + die in
            # jeder Iteration hinzugefuegten Zyklen
            Q, na, pen = dict(m.Q), list(m.next_aux), set()

            def add(cycles):
                for c in cycles:
                    key = (c["color"], frozenset(c["var_ids"]))
                    if key not in pen:
                        pen.add(key)
                        add_term(Q, list(c["var_ids"]), na, cycle_penalty(enc))
            # Ausloeser-Zyklen: bei cycle_colors "all" in allen Farben, wie in RunState
            # (die Iterationen zeichnen ihre Terme schon vollstaendig auf)
            add(expand_all_colors(t["cycles"], m.var_of, m.inst.NUM_COLORS)
                if all_colors else t["cycles"])
            ci, ki = r["cegar"]["iterations"], r["control"]["iterations"]
            for name, its in (("cegar", ci), ("control", ki)):
                if [i["it"] for i in its] != list(range(2, 2 + len(its))):
                    issues.append(f"{tag}: {name}-Iterationen nicht fortlaufend")
            cs, ks = r["cegar"]["status"], r["control"]["status"]
            if fixed_iters:
                # beide Zweige alle Iterationen (cegar nur bei reembed_failed kuerzer);
                # Status solved genau dann, wenn eine Iteration geloest hat
                if len(ki) != max_iter - 1:
                    issues.append(f"{tag}: Kontrolle {len(ki)} statt {max_iter - 1} Iterationen")
                if cs != "reembed_failed" and len(ci) != max_iter - 1:
                    issues.append(f"{tag}: cegar {len(ci)} statt {max_iter - 1} Iterationen")
                for name, its, s in (("cegar", ci, cs), ("control", ki, ks)):
                    any_ok = any(i["n_valid_ground_states"] > 0 for i in its)
                    if (s == "solved") != any_ok:
                        issues.append(f"{tag}: {name}-Status {s}, geloeste Iteration: {any_ok}")
                if cs not in ("solved", "exhausted", "reembed_failed"):
                    issues.append(f"{tag}: cegar-Status {cs} bei fester Iterationszahl")
                if cs == "reembed_failed" and not r["cegar"]["events"]:
                    issues.append(f"{tag}: reembed_failed ohne Ereignis")
                if cs != "reembed_failed" and ci and ci[-1]["cycles_added"]:
                    issues.append(f"{tag}: Zyklus-Terme in der letzten Iteration")
            else:
                if ks == "solved":
                    if len(ki) > len(ci) or not ki or ki[-1]["n_valid_ground_states"] == 0:
                        issues.append(f"{tag}: Kontrolle solved inkonsistent")
                elif len(ki) != len(ci):
                    issues.append(f"{tag}: Gleichschritt verletzt ({len(ci)} cegar, {len(ki)} Kontrolle)")
                last = ci[-1] if ci else None
                # Abbruch ohne neuen Zyklus nur nach zwei solchen Iterationen in Folge
                idle2 = len(ci) >= 2 and not ci[-1]["cycles_added"] and not ci[-2]["cycles_added"]
                ok = {"solved": last and last["n_valid_ground_states"] > 0,
                      "no_cycle": idle2 and last["lowest_energy_reads"]["n_cycles"] == 0,
                      "no_new_cycle": idle2 and last["lowest_energy_reads"]["n_cycles"] > 0,
                      "exhausted": last and last["it"] == max_iter,
                      "reembed_failed": bool(r["cegar"]["events"])}.get(cs)
                if not ok:
                    issues.append(f"{tag}: cegar-Status {cs} passt nicht zur letzten Iteration")
            for name, its in (("cegar", ci), ("control", ki)):
                for it in its:
                    bqm = to_bqm(Q, m.inst, enc) if name == "cegar" else m.bqm
                    p = rd / it["raw_file"]
                    if not p.exists():
                        issues.append(f"{tag}: raw fehlt {it['raw_file']}")
                        continue
                    ss = load_ss(p)
                    got = recompute(m, bqm, ss, e_min, eps)
                    want_v = {"num_reads": it["num_reads"], "E_best": it["E_best"],
                              "n_reads_at_E_min": it["n_reads_at_E_min"],
                              "n_cycles": it["lowest_energy_reads"]["n_cycles"]}
                    if "base_energies" in it:     # ab 2026-10-20 gespeichert
                        order, bv = list(ss.variables), list(m.bqm.variables)
                        cols = [order.index(v) for v in bv]
                        en = np.asarray(m.bqm.energies((ss.record.sample[:, cols], bv)))
                        occ = ss.record.num_occurrences
                        got["base_min"] = float(np.min(en))
                        got["base_mean"] = float((en * occ).sum() / occ.sum())
                        want_v["base_min"] = it["base_energies"]["min"]
                        want_v["base_mean"] = it["base_energies"]["mean"]
                    if any(abs(got[x] - want_v[x]) > eps for x in got):
                        issues.append(f"{tag} {name} it {it['it']}: {got} != {want_v}")
                    if arm.startswith("sa_") and it["seed"] != sa_seed(k[1], it["it"]):
                        issues.append(f"{tag} {name} it {it['it']}: Seed {it['seed']}")
                    if arm.startswith("sa_") and fixed_beta:
                        want_b = sa_beta_range(m.bqm)
                        if not it.get("beta_range") or any(
                                abs(a - b) > 1e-12 for a, b in zip(it["beta_range"], want_b)):
                            issues.append(f"{tag} {name} it {it['it']}: beta_range "
                                          f"{it.get('beta_range')} != Basis {want_b}")
                    if arm.startswith("qa_"):
                        if it["annealing_time_us"] != T:
                            issues.append(f"{tag} {name} it {it['it']}: Annealing-Zeit")
                        emb = json.load(open(rd / it["embedding_file"], encoding="utf-8"))
                        if set(map(int, emb)) != set(bqm.variables):
                            issues.append(f"{tag} {name} it {it['it']}: Embedding deckt BQM nicht ab")
                    if name == "cegar":
                        add(it["cycles_added"])
                    checked["iterations"] += 1
    print(f"Check {rd.name}: {dict(checked)}")
    if issues:
        print(f"{len(issues)} PROBLEME:")
        for x in issues[:50]:
            print("  -", x)
        return 1
    print("OK - Vollstaendigkeit, Gleichschritt, Status und alle Kennzahlen stimmen")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))

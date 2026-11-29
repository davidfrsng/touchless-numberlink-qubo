"""Auswertung auf dem gemeinsamen Datensatz, mit unabhaengiger Nachrechnung.

Aufruf (Repo-Root): python experiments/dataset/analysis.py [<datensatz_dir>]
Schreibt nach results/final_dataset_analysis/:
  cegar_vs_control/<arm>/      Variante "cascade" (Paper); cegar_log_vs_control/ und
                               cegar_log_allcolors_vs_control/ fuer die Varianten "log"
                               und "log_allcolors", gleicher Aufbau;
                               je Arm 6 quadratische Plots (1_zyklen, 2_erfolgsrate,
                               3_arpd, 4_tts99): CEGAR und Kontrolle als Kurven,
                               jede fuer sich aufsteigend sortiert (Cactus-Plot);
                               TTS99 nur geloeste Instanzen (Kurvenlaenge =
                               Anzahl geloester); Paarvergleich pro Instanz im Titel;
                               5_erfolgsrate_vs_iteration, 6_zyklen_vs_iteration:
                               je Iteration Mittel ueber die Instanzen (pro Instanz
                               ueber ihre Runs), letzte Iteration = Plot 2 bzw. 1;
                               7_verletzungen_vs_iteration: Grad-, Coverage- und
                               Zyklus-Verletzungen des besten Reads je Iteration;
                               8_zyklen_gefunden_vs_iteration: verschiedene echte Zyklen
                               in allen Reads mit der niedrigsten Energie je Iteration
                               und davon neu ins QUBO aufgenommene (CEGAR);
                               9_qubo_groesse_vs_iteration: Variablen und quadratische
                               Terme relativ zum Basis-QUBO; 10_arpd_vs_iteration: ARPD
                               des besten Reads bis t; 11_cpu_zeit_vs_iteration:
                               SA-CPU-Zeit je Iteration; 12_kanten_zyklen_vs_iteration
                               (nur edge): Zyklen des besten Reads in der Kanten-Sicht
                               (so findet CEGAR sie) neben der Brett-Sicht;
                               13_tts99_vs_iteration: TTS99 bei einem Budget von t
                               Iterationen (geom. Mittel ueber die Instanzen, bei denen
                               beide Zweige bis t loesen), bei t = 10 wie Plot 4
  cegar_variants/<arm>/        dieselben Plots 1-13 mit der Kontrolle und allen CEGAR-
                               Varianten in einem Plot (7: drei Felder), dazu
                               14_zyklen_ungeloeste_runs_vs_iteration: Zyklen im Read mit
                               der niedrigsten Energie jeder Iteration, nur ungeloeste Runs
  report.md, results.json      Kennzahlen, Tests, RQ1-RQ3, Pruefungen

CEGAR gegen Kontrolle (pro Variante, Runs mit Ausloeser):
  bester Read eines Runs = Read mit der niedrigsten Basis-Energie ueber
  Iteration 1 und alle Iterationen des Zweigs (erster bei Gleichstand)
  Zyklen = echte Zyklen dieses Reads; ARPD = (E - E_min)/|E_min|*100;
  Erfolgsrate = geloeste Runs / Runs; TTS99 = t_run*ln(0.01)/ln(1 - Erfolgsrate)
  mit t_run = mittlere Rechenzeit der Zusatziterationen bis zur eigenen ersten
  Loesung, ungeloest alle (SA CPU, QA QPU).
  Pro Instanz Mittel ueber die Runs, Test gepaart ueber Instanzen (Wilcoxon).
RQ1-RQ3: Hauptlauf, QA bei der fest gewaehlten Zeit 400 µs (METHODS.md, Abschnitt 13); Read-Metriken
  nur auf beidseitig vorhandenen (eingebetteten) Instanzen.
"""
import json
import math
import random
import sys
import textwrap
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
import final_experiment  # noqa: E402,F401
import matplotlib  # noqa: E402
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import theme  # noqa: E402
from final_experiment.model import Model, grid_to_board, load_instance, preprocess  # noqa: E402
from qubo.violations import ReadChecker  # noqa: E402
from dataset.reads import load_sampleset  # noqa: E402

theme.apply()
LN01 = math.log(0.01)
QA_T = 400   # muss analysis_rq.QA_T und analyze.py --qa-time entsprechen
OUT = ROOT / "results" / "final_dataset_analysis"
CHECKS = []          # (Pruefung, ok, Detail)
ARMS = ("sa_cell", "sa_edge", "qa_cell", "qa_edge")
LABEL = {"sa_cell": "SA cell", "sa_edge": "SA edge", "qa_cell": "QA cell", "qa_edge": "QA edge"}
VARIANTS = ("cascade", "log", "log_allcolors")              # = dataset.config.VARIANTS
VARIANT_DIR = {"cascade": "cegar_vs_control", "log": "cegar_log_vs_control",
               "log_allcolors": "cegar_log_allcolors_vs_control"}
VLABEL = {"cascade": "CEGAR", "log": "CEGAR log", "log_allcolors": "CEGAR log, alle Farben"}


def check(name, ok, detail=""):
    CHECKS.append((name, bool(ok), detail))


# Laufordner des Hauptlaufs (rohe SampleSets, analysis.json von analyze.py --qa-time=400). Er gehoert
# nicht zum Zenodo-Datensatz; fehlt er, werden nur die Gegenpruefungen dagegen uebersprungen, die
# Auswertung selbst haengt nicht davon ab.
MAIN_RUN = ROOT / "results" / "final_experiment" / "2026-10-18_17-59-00"
MAIN_ANALYSIS = MAIN_RUN / "analysis" / "analysis.json"
SKIPPED = []         # Pruefungen, die ohne Laufordner des Hauptlaufs entfallen


def skip(name):
    SKIPPED.append(name)


def tts99(t, s):
    if s <= 0:
        return math.inf
    return t if s >= 1 else t * LN01 / math.log1p(-s)


def holm(ps):
    order = sorted(range(len(ps)), key=lambda i: ps[i])
    adj, run = [None] * len(ps), 0.0
    for r, i in enumerate(order):
        run = max(run, min(1.0, (len(ps) - r) * ps[i]))
        adj[i] = run
    return adj


def paired(x, y, lower_better=True):
    """Wilcoxon gepaart ueber Instanzen; NaN-Paare raus."""
    x, y = np.asarray(x, float), np.asarray(y, float)
    m = ~(np.isnan(x) | np.isnan(y))
    x, y = x[m], y[m]
    d = np.round(x - y, 12)          # exakte Gleichstaende (wie analyze.wilcoxon)
    nz = d[d != 0]
    p = stats.wilcoxon(nz).pvalue if len(nz) > 1 else float("nan")
    xb = int((d < 0).sum()) if lower_better else int((d > 0).sum())
    yb = int((d > 0).sum()) if lower_better else int((d < 0).sum())
    return {"n": int(m.sum()), "mean_x": float(np.mean(x)) if len(x) else None,
            "std_x": float(np.std(x, ddof=1)) if len(x) > 1 else None,
            "mean_y": float(np.mean(y)) if len(y) else None,
            "std_y": float(np.std(y, ddof=1)) if len(y) > 1 else None,
            "x_better": xb, "y_better": yb, "ties": int(len(d) - xb - yb), "p": float(p)}


# ------------------------------------------------------------ Laden

def load(d):
    T = {n: pd.read_parquet(d / f"{n}.parquet") for n in
         ("instances", "instance_arm", "runs", "cycle_runs", "iterations", "cycle_instance_arm",
          "embeddings")}
    T["reads"] = pd.read_parquet(d / "reads.parquet", columns=[
        "iteration_uid", "read", "energy", "base_energy", "class", "coverage", "degree",
        "n_cycles", "disconnected_cells", "correct_cells", "chain_break_fraction", "edge_cycles"])
    return T


# ------------------------------------------------------------ CEGAR gegen Kontrolle

def cycle_arms(T, variant):
    """Arme mit Zyklus-Laeufen dieser Variante im Datensatz (nur SA; der einzige QA-Lauf
    nutzte eine fruehere Iterationsregel und ist nicht im Datensatz)."""
    cr = T["cycle_runs"]
    present = set(cr[cr.cycle_variant == variant].arm)
    return [a for a in ARMS if a in present]


def done_runs(T, variant):
    cr = T["cycle_runs"]
    return cr[(cr.status == "done") & (cr.cycle_variant == variant)]


def best_reads(T, variant):
    """Pro (Zyklus-Run, Zweig): bester Read ueber Iteration 1 + Zweig-Iterationen."""
    it, reads = T["iterations"], T["reads"]
    done = done_runs(T, variant)
    base = it[it.branch == "base"].set_index("run_uid").iteration_uid
    rows = []
    for _, r in done.iterrows():
        for b in ("cegar", "control"):
            its = it[(it.run_uid == r.run_uid) & (it.cycle_run == r.cycle_run) & (it.branch == b)]
            uids = [int(base.loc[r.run_uid])] + sorted(its.iteration_uid.tolist())
            rows += [(r.run_uid, r.cycle_run, b, u, k) for k, u in enumerate(uids)]
    m = pd.DataFrame(rows, columns=["run_uid", "cycle_run", "branch", "iteration_uid", "pos"])
    sub = reads[reads.iteration_uid.isin(set(m.iteration_uid))]
    j = m.merge(sub, on="iteration_uid").sort_values(["run_uid", "branch", "pos", "read"])
    best = j.loc[j.groupby(["run_uid", "cycle_run", "branch"]).base_energy.idxmin()]
    return best.reset_index(drop=True)


def cegar_vs_control(T, best, variant):
    inst = T["instances"].set_index("instance")
    arm_t = T["instance_arm"]
    emin = {(i, e): v for i, e, v in zip(arm_t.instance, arm_t.encoding, arm_t.E_min)}
    done = done_runs(T, variant).set_index(["run_uid", "cycle_run"])
    best = best.join(done[["instance", "arm", "encoding", "solver"]],
                     on=["run_uid", "cycle_run"])
    best["E_min"] = [emin[(i, e)] for i, e in zip(best.instance, best.encoding)]
    best["arpd"] = (best.base_energy - best.E_min) / best.E_min.abs() * 100
    per = {}
    for arm in cycle_arms(T, variant):
        rows = []
        for i, g in done[done.arm == arm].groupby("instance"):
            row = {"instance": i, "L": inst.loc[i, "L"], "N": inst.loc[i, "N"], "n_runs": len(g)}
            for b in ("cegar", "control"):
                bb = best[(best.instance == i) & (best.arm == arm) & (best.branch == b)]
                qa = arm.startswith("qa_")
                t = (g[f"{b}_qpu_access_time_us_to_solve"] / 1e6 if qa
                     else g[f"{b}_cpu_time_s_to_solve"])
                s = g[f"{b}_success"].astype(bool).mean()
                row.update({f"cycles_{b}": bb.n_cycles.mean(),
                            f"cycle_share_{b}": (bb.n_cycles > 0).mean(),
                            f"success_{b}": s, f"arpd_{b}": bb.arpd.mean(),
                            f"t_run_{b}": t.mean(), f"tts_{b}": tts99(t.mean(), s)})
            rows.append(row)
        df = pd.DataFrame(rows).sort_values(["L", "instance"]).reset_index(drop=True)
        per[arm] = df
    return per, best


def iteration_curves(T, per, variant, ct=None):
    """Pro Arm und Iteration t (1 = gescheiterter Basis-Run): Anteil geloester Runs
    bis t sowie echte Zyklen, Coverage- und Grad-Verletzungen im besten Read bis t
    (niedrigste Basis-Energie ueber die Iterationen 1..t, erster bei Gleichstand wie in
    best_reads), dazu dessen ARPD und (edge) Zyklen in der Kanten-Sicht. Ausserdem
    Kennzahlen der Iteration t selbst: verschiedene echte Zyklen in allen Reads mit der
    niedrigsten Energie (found_*), davon danach neu ins QUBO aufgenommene (added_*;
    Iteration 1: die Ausloeser-Zyklen), QUBO-Variablen und quadratische Terme relativ zum
    Basis-QUBO (qubo_vars_*, qubo_quad_*) und SA-CPU-Zeit (cpu_*). Je Instanz ueber ihre
    Runs gemittelt, dann ueber die Instanzen; nach dem Ende eines Zweigs bleibt der
    Stand. Bei der letzten Iteration gleich success_*, cycles_* bzw. arpd_* aus per."""
    it, reads = T["iterations"], T["reads"]
    done = done_runs(T, variant)
    base = it[it.branch == "base"].set_index("run_uid").iteration_uid
    t_max = int(done.max_iter.max())
    rows = []
    for _, r in done.iterrows():
        for b in ("cegar", "control"):
            its = it[(it.run_uid == r.run_uid) & (it.cycle_run == r.cycle_run) & (it.branch == b)]
            rows.append((r.run_uid, r.cycle_run, b, int(base.loc[r.run_uid]), 1))
            rows += [(r.run_uid, r.cycle_run, b, int(u), int(k)) for u, k in zip(its.iteration_uid, its.it)]
    m = pd.DataFrame(rows, columns=["run_uid", "cycle_run", "branch", "iteration_uid", "it"])
    sub = reads[reads.iteration_uid.isin(set(m.iteration_uid))][["iteration_uid", "read", "base_energy",
                                                                 "n_cycles", "coverage", "degree",
                                                                 "edge_cycles"]]
    j = m.merge(sub, on="iteration_uid").sort_values(["run_uid", "cycle_run", "branch", "it", "read"])
    k = j.loc[j.groupby(["run_uid", "cycle_run", "branch", "it"]).base_energy.idxmin()]
    arm_t = T["instance_arm"]
    emin = {(i, e): v for i, e, v in zip(arm_t.instance, arm_t.encoding, arm_t.E_min)}
    run_emin = {(u, c): emin[(i, e)] for u, c, i, e in
                zip(done.run_uid, done.cycle_run, done.instance, done.encoding)}
    k = k.assign(E_min=[run_emin[(u, c)] for u, c in zip(k.run_uid, k.cycle_run)])
    k["arpd"] = (k.base_energy - k.E_min) / k.E_min.abs() * 100
    k["edge_cycles"] = k.edge_cycles.astype(float)            # cell: None -> NaN
    BEST = ("cycles", "coverage", "degree", "arpd", "edge_cycles")
    viol = {}            # (run_uid, cycle_run, branch) -> je t die Kennzahlen BEST des besten Reads
    for key, g in k.sort_values("it").groupby(["run_uid", "cycle_run", "branch"]):
        best_e, best_v, cur, out = np.inf, (np.nan,) * len(BEST), {}, []
        for e, c, cv, dg, ap, ec, tt in zip(g.base_energy, g.n_cycles, g.coverage, g.degree,
                                            g.arpd, g.edge_cycles, g.it):
            if e < best_e:                             # Gleichstand: frueherer Read bleibt
                best_e, best_v = e, (c, cv, dg, ap, ec)
            cur[tt] = best_v
        last = (np.nan,) * len(BEST)
        for tt in range(1, t_max + 1):
            last = cur.get(tt, last)
            out.append(last)
        viol[key] = np.asarray(out, dtype=float)
    # Kennzahlen der Iteration selbst; Iteration 1 = Basis-Iteration bzw. Ausloeser
    bi = it[it.branch == "base"].set_index("run_uid")
    zi = it[it.cycle_run.isin(set(done.cycle_run)) & it.branch.isin(["cegar", "control"])]
    zi = zi.set_index(["run_uid", "cycle_run", "branch", "it"]).sort_index()
    ITER = ("found", "added", "qubo_vars", "qubo_quad", "cpu", "low_cyc")
    # low_cyc: echte Zyklen (edge: Kanten-Sicht, wie CEGAR sie findet) im Read mit der
    # niedrigsten Energie der Iteration auf dem gesampelten QUBO (best_* der Iteration)
    cyc_col = {a: ("best_edge_cycles" if a.endswith("_edge") else "best_n_cycles") for a in ARMS}
    zz = it[it.cycle_run.isin(set(done.cycle_run)) & it.branch.isin(["cegar", "control"])]
    check(f"{VLABEL[variant]}: best_* einer Iteration = Read mit der niedrigsten Energie auf dem "
          "gesampelten QUBO (best_energy = energies_min)",
          np.allclose(zz.best_energy.astype(float), zz.energies_min.astype(float), atol=1e-6))
    per_it = {}          # (run_uid, cycle_run, branch) -> je t die Kennzahlen ITER
    for _, r in done.iterrows():
        b0 = bi.loc[r.run_uid]
        n_trig = len(json.loads(r.trigger_cycles))
        for b in ("cegar", "control"):
            # CPU-Zeit von Iteration 1 (Basis-Run des Hauptlaufs, andere Rechner) nicht vergleichbar
            rows = [(r.trigger_lowest_energy_reads_n_cycles, n_trig if b == "cegar" else 0,
                     1.0, 1.0, np.nan, b0[cyc_col[r.arm]])]
            for tt in range(2, t_max + 1):
                x = zi.loc[(r.run_uid, r.cycle_run, b, tt)]
                rows.append((x.lowest_energy_reads_n_cycles, len(json.loads(x.cycles_added)),
                             x.qubo_size_variables / b0.qubo_size_variables,
                             x.qubo_size_quadratic_terms / b0.qubo_size_quadratic_terms,
                             x.cpu_time_s, x[cyc_col[r.arm]]))
            a = np.asarray(rows, dtype=float)
            a[-1, 1] = np.nan                     # nach der letzten Iteration wird nichts mehr aufgenommen
            per_it[(r.run_uid, r.cycle_run, b)] = a
    curves, tts_inst = {}, {}
    for arm in cycle_arms(T, variant):
        x = done[done.arm == arm]
        res = {}
        last_un = {}         # je Zweig: Zyklen (low_cyc) der letzten Iteration, ungeloeste Runs, je Instanz
        for b in ("cegar", "control"):
            sit = x[f"{b}_solved_it"].fillna(np.inf).values
            s = pd.DataFrame([(sit <= tt).astype(float) for tt in range(1, t_max + 1)],
                             columns=x.instance.values).T.groupby(level=0).mean().mean()
            per_t = {}
            for src, names in ((viol, BEST), (per_it, ITER)):
                for j_v, name in enumerate(names):
                    per_t[name] = pd.DataFrame([src[(u, cid, b)][:, j_v]
                                                for u, cid in zip(x.run_uid, x.cycle_run)],
                                               index=x.instance.values).groupby(level=0).mean().mean()
            c = per_t["cycles"]
            res[f"success_{b}"] = s.values
            for name in BEST + ITER:
                res[f"{name}_{b}"] = per_t[name].values
            # nur am Ende ungeloeste Runs: je Instanz Mittel, dann ueber die Instanzen mit solchen Runs
            un = ~x[f"{b}_success"].astype(bool).values
            lc = pd.DataFrame([per_it[(u, cid, b)][:, ITER.index("low_cyc")]
                               for u, cid in zip(x.run_uid, x.cycle_run)], index=x.instance.values).loc[un]
            res[f"low_cyc_unsolved_{b}"] = (lc.groupby(level=0).mean().mean().values if len(lc)
                                            else np.full(t_max, np.nan))
            res[f"n_unsolved_inst_{b}"] = int(lc.index.nunique())
            last_un[b] = (lc.groupby(level=0).mean().iloc[:, -1] if len(lc)
                          else pd.Series(dtype=float))
            check(f"{VLABEL[variant]}, {LABEL[arm]} {b}: Iterationskurven bei Iteration {t_max} = Erfolgsrate, Zyklen "
                  "und ARPD bester Read (Mittel ueber die Instanzen)",
                  np.isclose(s.values[-1], per[arm][f"success_{b}"].mean())
                  and np.isclose(c.values[-1], per[arm][f"cycles_{b}"].mean())
                  and np.isclose(per_t["arpd"].values[-1], per[arm][f"arpd_{b}"].mean()),
                  f"{s.values[-1]} / {per[arm][f'success_{b}'].mean()}, "
                  f"{c.values[-1]} / {per[arm][f'cycles_{b}'].mean()}, "
                  f"{per_t['arpd'].values[-1]} / {per[arm][f'arpd_{b}'].mean()}")
        # Test zu Figure 6 rechts (Paper 6.5): echte Zyklen im Read mit der niedrigsten Energie der
        # letzten Iteration, nur die Runs, die der jeweilige Zweig am Ende ungeloest laesst (je
        # Instanz gemittelt); gepaart ueber die Instanzen, die in beiden Zweigen ungeloeste Runs
        # haben. Die Auswahl der Runs haengt vom Ergebnis des Zweigs ab.
        if ct is not None:
            common = last_un["cegar"].index.intersection(last_un["control"].index)
            ct[arm]["low_cyc_unsolved"] = paired(last_un["cegar"].loc[common],
                                                 last_un["control"].loc[common])
        # TTS99 bei einem Budget von T Iterationen: je Instanz Erfolgsrate bis T und mittlere
        # CPU-Zeit der Zusatziterationen 2..min(T, eigene erste Loesung), tts99 wie in per;
        # Kurve = geometrisches Mittel ueber die Instanzen, bei denen beide Zweige bei T endlich sind
        tts_i = {}
        for b in ("cegar", "control"):
            rec = []
            for u, cid, inst_name, si in zip(x.run_uid, x.cycle_run, x.instance,
                                             x[f"{b}_solved_it"].fillna(np.inf)):
                cpu = np.nan_to_num(per_it[(u, cid, b)][:, ITER.index("cpu")])   # Iteration 1: 0
                for tt in range(1, t_max + 1):
                    rec.append((inst_name, tt, cpu[1:int(min(tt, si))].sum(), float(si <= tt)))
            g = pd.DataFrame(rec, columns=["instance", "it", "t", "s"]).groupby(["instance", "it"]).mean()
            tts_i[b] = pd.Series([tts99(t_, s_) for t_, s_ in zip(g.t, g.s)],
                                 index=g.index).unstack("it")
            ref = per[arm].set_index("instance")[f"tts_{b}"].astype(float).reindex(tts_i[b].index)
            last = tts_i[b][t_max].values
            check(f"{VLABEL[variant]}, {LABEL[arm]} {b}: TTS99 bei Budget {t_max} = TTS99 pro Instanz (Plot 4)",
                  np.array_equal(np.isinf(last), np.isinf(ref.values))
                  and np.allclose(last[np.isfinite(last)], ref.values[np.isfinite(last)]))
        both = np.isfinite(tts_i["cegar"]) & np.isfinite(tts_i["control"])
        for b in ("cegar", "control"):
            res[f"tts_{b}"] = [float(np.exp(np.log(tts_i[b][tt][both[tt]]).mean())) if both[tt].any()
                               else np.nan for tt in range(1, t_max + 1)]
        res["tts_n"] = [int(both[tt].sum()) for tt in range(1, t_max + 1)]
        tts_inst[arm] = tts_i
        check(f"{VLABEL[variant]}, {LABEL[arm]}: Kontrolle ohne Zyklus-Terme (QUBO = Basis-QUBO, "
              "nichts aufgenommen)",
              np.allclose(res["qubo_vars_control"], 1) and np.allclose(res["qubo_quad_control"], 1)
              and np.nansum(res["added_control"]) == 0)
        curves[arm] = pd.DataFrame(res, index=pd.Index(range(1, t_max + 1), name="it"))
    return curves, tts_inst


def verify_cegar(T, per, best, d, variant):
    cia = T["cycle_instance_arm"]
    cia = cia[cia.cycle_variant == variant].set_index(["instance", "arm"])
    tag = VLABEL[variant]
    for arm, df in per.items():
        x = cia.loc[[(i, arm) for i in df.instance]]
        for b in ("cegar", "control"):
            check(f"{tag}, {LABEL[arm]} {b}: Erfolgsrate = cycle_instance_arm",
                  np.allclose(df[f"success_{b}"], x[f"success_{b}"]))
            check(f"{tag}, {LABEL[arm]} {b}: ARPD = cycle_instance_arm (andere Herleitung: "
                  "beste Basis-Energie der Zyklus-Runs)",
                  np.allclose(df[f"arpd_{b}"], x[f"arpd_best_{b}_pct"]))
            a, c = df[f"tts_{b}"].values, x[f"tts99_{b}_s"].values
            check(f"{tag}, {LABEL[arm]} {b}: TTS99 = cycle_instance_arm",
                  np.all((np.isinf(a) & np.isinf(c)) | np.isclose(a, c)))
    # Erfolg gegen die Original-Records (nicht aus dem Datensatz abgeleitet)
    sources = json.loads((d / "dataset_manifest.json").read_text(encoding="utf-8"))["sources"]
    cr_all = T["cycle_runs"]
    for cr_id in cr_all[cr_all.cycle_variant == variant].cycle_run.unique():
        info = sources["cycle_runs"][cr_id]
        for arm in info["arms"]:
            f = d / "meta" / info["dir"] / cr_id / f"runs_{arm}.jsonl"
            if arm not in per:
                continue
            recs = [json.loads(l) for l in open(f, encoding="utf-8")]
            done = [r for r in recs if r["status"] == "done"]
            for b in ("cegar", "control"):
                s = pd.Series([r[b]["success"] for r in done],
                              index=[r["instance"] for r in done]).groupby(level=0).mean()
                df = per[arm].set_index("instance")
                check(f"{tag}, {LABEL[arm]} {b}: Erfolgsrate = Original-Records ({cr_id})",
                      np.allclose(df[f"success_{b}"], s.loc[df.index]))
    # bester Read: Energie und Zyklen aus dem Bitstring neu berechnet
    import pyarrow.parquet as pq
    var = pd.read_parquet(d / "sample_variables.parquet",
                          columns=["iteration_uid", "variables"]).set_index("iteration_uid")
    inst = T["instances"].set_index("instance")
    want = set(zip(best.iteration_uid, best.read))
    smp = pq.read_table(d / "reads_samples.parquet",
                        columns=["iteration_uid", "read", "sample_packed"],
                        filters=[("iteration_uid", "in", sorted(set(best.iteration_uid)))]).to_pandas()
    smp = smp[[k in want for k in zip(smp.iteration_uid, smp.read)]].set_index(["iteration_uid", "read"])
    models, bad_e, bad_c = {}, 0, 0
    for _, r in best.iterrows():
        k = (r.instance, r.encoding)
        if k not in models:
            mod = load_instance(inst.loc[r.instance, "path"])
            mdl = Model(mod, r.encoding, preprocess(mod)[0])
            ref = grid_to_board(json.loads(inst.loc[r.instance, "reference_solution"]))
            models[k] = (mdl, ReadChecker(mod, r.encoding, ref, mdl.var_of))
        mdl, chk = models[k]
        order = list(var.loc[r.iteration_uid, "variables"])
        bits = np.unpackbits(np.frombuffer(smp.loc[(r.iteration_uid, r.read), "sample_packed"],
                                           np.uint8))[:len(order)]
        s = dict(zip(order, bits.tolist()))
        e = mdl.bqm.energy({v: s[v] for v in mdl.bqm.variables})
        bad_e += abs(e - r.base_energy) > 1e-6
        bad_c += chk.check(s)["n_cycles"] != r.n_cycles
    check(f"{tag}: beste Reads ({len(best)}): Basis-Energie aus dem Bitstring neu berechnet",
          bad_e == 0, f"{bad_e} Abweichungen")
    check(f"{tag}: beste Reads ({len(best)}): echte Zyklen aus dem Bitstring neu berechnet",
          bad_c == 0, f"{bad_c} Abweichungen")


C_COL, K_COL = "#1f77b4", "#ff7f0e"
# (Metrik, Dateiname, Titel, y-Achse, Nachkommastellen im Titel)
METRICS = [("cycles", "1_zyklen", "Echte Zyklen im besten Read",
            "echte Zyklen im besten Read (Mittel über die Runs)", 2),
           ("success", "2_erfolgsrate", "Erfolgsrate", "Erfolgsrate (gelöste Runs / Runs)", 3),
           ("arpd", "3_arpd", "ARPD des besten Reads", "ARPD bester Read [%]", 2),
           ("tts", "4_tts99", "TTS99 (nur gelöste Instanzen)", "TTS99 [s]", 2)]
CURVES = [("control", K_COL, "s", "Kontrolle (ohne Zyklus-Terme)"), ("cegar", C_COL, "o", "CEGAR")]


def _plot_metric(df, m, title, ylab, sub, path):
    """Ein quadratischer Plot: CEGAR und Kontrolle als verbundene Kurven, jede
    fuer sich aufsteigend sortiert (Cactus-Plot); der Paarvergleich pro
    Instanz steht im Titel. TTS99 (log): nur geloeste Instanzen, jede Kurve
    endet nach ihren geloesten Instanzen (Laenge = Anzahl geloester)."""
    n = len(df)
    x = np.arange(1, n + 1)
    fig, ax = plt.subplots(figsize=(6.4, 6.4))
    if m != "tts":
        for b, col, mk, name in CURVES:
            ax.plot(x, np.sort(df[f"{m}_{b}"].values.astype(float)), "-" + mk, color=col,
                    ms=3.5, lw=1.6, label=name)
        ax.set_xlabel(f"Instanzen (n = {n}), jede Kurve für sich aufsteigend sortiert")
        ax.set_xlim(0.5, n + 0.5)
    else:
        fin, n_solved = [], 0
        for b, col, mk, name in CURVES:
            v = np.sort(df[f"tts_{b}"].values.astype(float))
            v = v[np.isfinite(v)]
            fin += list(v)
            n_solved = max(n_solved, len(v))
            ax.plot(np.arange(1, len(v) + 1), v, "-" + mk, color=col, ms=3.5, lw=1.6,
                    label=f"{name}: {len(v)} von {n} gelöst")
        ax.set_yscale("log")
        if fin:    # volle Zehnerpotenzen, sonst krumme Achsenbeschriftung bei wenigen Werten
            lo = 10.0 ** np.floor(np.log10(min(fin)))
            hi = 10.0 ** np.ceil(np.log10(max(fin) * 1.01))
            ax.set_ylim(lo, max(hi, lo * 10))
        ax.yaxis.set_minor_formatter(matplotlib.ticker.NullFormatter())
        ax.set_xlabel(f"gelöste Instanzen (von n = {n}), jede Kurve für sich aufsteigend "
                      "sortiert")
        # x-Achse nur bis zur groessten Zahl geloester Instanzen: Kurven fuellen das Quadrat
        ax.set_xlim(0.5, max(n_solved, 1) + 0.5)
        ax.xaxis.set_major_locator(matplotlib.ticker.MaxNLocator(integer=True))
    ax.set_ylabel(ylab)
    ax.set_title(f"{title}\n{_wrap(sub)}", fontsize=10)
    ax.grid(alpha=0.3)
    # TTS-Kurven enden oben links/mittig, unten rechts ist frei
    ax.legend(loc="lower right" if m == "tts" else "upper left", frameon=True, framealpha=0.9,
              fontsize=9)
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)


def _wrap(sub, width=78):
    """Untertitel zeilenweise umbrechen, damit nichts abgeschnitten wird."""
    return "\n".join(textwrap.fill(line, width) for line in sub.split("\n"))


def _plot_iter(cv, m, title, ylab, sub, path, loc=None):
    """Quadratischer Plot: CEGAR und Kontrolle je Iteration (Mittel ueber die Instanzen)."""
    fig, ax = plt.subplots(figsize=(6.4, 6.4))
    for b, col, mk, name in CURVES:
        ax.plot(cv.index, cv[f"{m}_{b}"], "-" + mk, color=col, ms=4.5, lw=1.6, label=name)
    ax.set_xlabel("Iteration (1 = gescheiterter Basis-Run)")
    ax.set_xticks(cv.index)
    ax.set_xlim(cv.index.min() - 0.3, cv.index.max() + 0.3)
    ax.set_ylim(bottom=0)
    ax.set_ylabel(ylab)
    ax.set_title(f"{title}\n{_wrap(sub)}", fontsize=10)
    ax.grid(alpha=0.3)
    # Erfolg steigt (links oben frei), Zyklen fallen bzw. bleiben (links unten frei)
    ax.legend(loc=loc or ("upper left" if m == "success" else "lower left"), frameon=True,
              framealpha=0.9, fontsize=9)
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)


def _plot_lines(cv, lines, title, ylab, sub, path, loc="best", ylim0=True, logy=False, headroom=1.0):
    """Quadratischer Plot je Iteration mit frei gewaehlten Kurven:
    lines = [(Spalte, Farbe, Stil, Marker, Name)]; NaN-Punkte werden ausgelassen."""
    fig, ax = plt.subplots(figsize=(6.4, 6.4))
    for col_name, col, ls, mk, name in lines:
        y = cv[col_name]
        ok = y.notna()
        ax.plot(cv.index[ok], y[ok], ls + mk, color=col, ms=4.5, lw=1.6,
                mfc="white" if ls == "--" else col, label=name)
    ax.set_xlabel("Iteration (1 = gescheiterter Basis-Run)")
    ax.set_xticks(cv.index)
    ax.set_xlim(cv.index.min() - 0.3, cv.index.max() + 0.3)
    if logy:
        ax.set_yscale("log")
        if headroom > 1:                           # Platz fuer die Legende oberhalb der Kurven
            lo, hi = ax.get_ylim()
            ax.set_ylim(lo, hi * headroom)
    elif ylim0:
        ax.set_ylim(bottom=0)
    ax.set_ylabel(ylab)
    ax.set_title(f"{title}\n{_wrap(sub)}", fontsize=10)
    ax.grid(alpha=0.3, which="both" if logy else "major")
    ax.legend(loc=loc, frameon=True, framealpha=0.9, fontsize=8)
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)


def plot_cegar(per, ct, curves, variant):
    """<VARIANT_DIR[variant]>/<arm>/<metrik>.png: pro Arm 6 Plots."""
    d = OUT / VARIANT_DIR[variant]
    for old in list(OUT.glob("cegar_vs_control_*.png")) + list(d.glob("*.png")):
        old.unlink()                                  # fruehere Plot-Varianten ersetzen
    files = []
    for arm, df in per.items():
        (d / arm).mkdir(parents=True, exist_ok=True)
        r = ct[arm]
        head = (f"{LABEL[arm]}, {int(df.n_runs.sum())} Runs mit Auslöser"
                + ("" if variant == "cascade" else f" ({VLABEL[variant]}),"))
        sep = ": " if variant == "cascade" else "\n"      # lange Varianten-Titel umbrechen
        for m, fname, title, ylab, nd in METRICS:
            if m == "tts":
                tb, to = r["tts_both_finite"], r["tts_only_finite"]
                sub = (f"pro Instanz, beide endlich ({tb['n']}): CEGAR schneller {tb['x_better']} / "
                       f"langsamer {tb['y_better']}, p = {fp(tb['p'])}\n"
                       f"nur CEGAR endlich {to['cegar']} / nur Kontrolle {to['control']}, "
                       f"p = {fp(to['p'])}")
            else:
                x = r[m]
                sub = (f"Mittel: CEGAR {fmt(x['mean_x'], nd)} / Kontrolle {fmt(x['mean_y'], nd)}\n"
                       f"pro Instanz: CEGAR besser {x['x_better']} / schlechter {x['y_better']}, "
                       f"Wilcoxon p = {fp(x['p'])}")
            p = d / arm / f"{fname}.png"
            _plot_metric(df, m, f"{head}{sep}{title}", ylab, sub, p)
            files.append(p)
        cv, n_it = curves[arm], curves[arm].index.max()
        for m, fname, title, ylab, nd in (
                ("success", "5_erfolgsrate_vs_iteration", "Erfolgsrate über die Iterationen",
                 "Anteil gelöster Runs (Mittel über die Instanzen)", 3),
                ("cycles", "6_zyklen_vs_iteration", "Echte Zyklen im besten Read über die Iterationen",
                 "echte Zyklen im besten Read bis zur Iteration (Mittel über die Instanzen)", 2)):
            sub = (f"Mittel über {len(df)} Instanzen (je Instanz über ihre Runs); "
                   f"nach Iteration {n_it}: CEGAR {fmt(cv[f'{m}_cegar'].iloc[-1], nd)} / "
                   f"Kontrolle {fmt(cv[f'{m}_control'].iloc[-1], nd)}")
            p = d / arm / f"{fname}.png"
            _plot_iter(cv, m, f"{head}{sep}{title}", ylab, sub, p)
            files.append(p)
        p = d / arm / "7_verletzungen_vs_iteration.png"
        _plot_viol(cv, f"{head}\nVerletzungen im besten Read über die Iterationen",
                   f"Mittel über {len(df)} Instanzen; in Klammern: Wert nach Iteration {n_it}", p)
        files.append(p)
        mean_it = f"Mittel über {len(df)} Instanzen (je Instanz über ihre Runs)"
        f = lambda c, nd=2: fmt(np.nanmean(cv[c].loc[2:n_it - 1].values), nd)   # noqa: E731
        p = d / arm / "8_zyklen_gefunden_vs_iteration.png"
        _plot_lines(cv, [("found_cegar", C_COL, "-", "o", f"gefunden, CEGAR ({f('found_cegar')})"),
                         ("added_cegar", C_COL, "--", "o",
                          f"davon neu ins QUBO, CEGAR ({f('added_cegar')})"),
                         ("found_control", K_COL, "-", "s", f"gefunden, Kontrolle ({f('found_control')})")],
                    f"{head}\nVerschiedene echte Zyklen in allen Reads mit der niedrigsten Energie",
                    "Zyklen je Iteration", f"{mean_it}; in Klammern: Mittel über die Iterationen "
                    f"2-{n_it - 1}. Iteration 1: Auslöser; nach Iteration t aufgenommen für t+1, "
                    f"nach Iteration {n_it} nichts mehr", p, loc="upper right")
        files.append(p)
        last = n_it
        p = d / arm / "9_qubo_groesse_vs_iteration.png"
        _plot_lines(cv, [("qubo_vars_cegar", C_COL, "-", "o", "Variablen, CEGAR"),
                         ("qubo_quad_cegar", C_COL, "--", "D", "quadratische Terme, CEGAR"),
                         ("qubo_vars_control", K_COL, "-", "s", "Variablen und Terme, Kontrolle")],
                    f"{head}\nQUBO-Größe relativ zum Basis-QUBO",
                    "QUBO-Größe / Basis-QUBO (Mittel über die Instanzen)",
                    f"{mean_it}; nach Iteration {last}: Variablen ×{fmt(cv['qubo_vars_cegar'].iloc[-1], 2)}, "
                    f"Terme ×{fmt(cv['qubo_quad_cegar'].iloc[-1], 2)}", p, loc="upper left",
                    ylim0=False)
        files.append(p)
        p = d / arm / "10_arpd_vs_iteration.png"
        _plot_iter(cv, "arpd", f"{head}\nARPD des besten Reads über die Iterationen",
                   "ARPD bester Read bis zur Iteration [%] (Mittel über die Instanzen)",
                   f"{mean_it}; nach Iteration {last}: CEGAR {fmt(cv['arpd_cegar'].iloc[-1], 2)} / "
                   f"Kontrolle {fmt(cv['arpd_control'].iloc[-1], 2)} (= Plot 3)", p,
                   loc="upper right")
        files.append(p)
        p = d / arm / "11_cpu_zeit_vs_iteration.png"
        _plot_iter(cv, "cpu", f"{head}\nSA-CPU-Zeit je Iteration",
                   "CPU-Zeit der Iteration [s] (Mittel über die Instanzen)",
                   f"{mean_it}; Mittel über die Iterationen 2-{last}: CEGAR "
                   f"{fmt(cv['cpu_cegar'].iloc[1:].mean(), 2)} s / Kontrolle "
                   f"{fmt(cv['cpu_control'].iloc[1:].mean(), 2)} s. Iteration 1 (Basis-Run des "
                   "Hauptlaufs, andere Rechner) nicht gezeigt", p, loc="lower right")
        files.append(p)
        p = d / arm / "13_tts99_vs_iteration.png"
        n_lo, n_hi = int(np.nanmin(cv.tts_n.loc[2:])), int(np.nanmax(cv.tts_n.loc[2:]))
        _plot_lines(cv.loc[2:], [("tts_control", K_COL, "-", "s",
                                  f"Kontrolle ({fmt(cv['tts_control'].iloc[-1], 2)} s)"),
                                 ("tts_cegar", C_COL, "-", "o", f"CEGAR ({fmt(cv['tts_cegar'].iloc[-1], 2)} s)")],
                    f"{head}\nTTS99 über die Iterationen",
                    "TTS99 [s] (geom. Mittel über die Instanzen)",
                    f"TTS99 bei einem Budget von t Iterationen: Erfolgsrate bis t und mittlere "
                    f"CPU-Zeit der Zusatziterationen bis zur eigenen ersten Lösung; geom. Mittel "
                    f"über die Instanzen, bei denen beide Zweige bis t lösen (n = {n_lo}-{n_hi}); "
                    f"in Klammern: Wert nach Iteration {last}; Paarvergleich bei {last}: Plot 4",
                    p, loc="upper right", logy=True)
        files.append(p)
        if arm.endswith("_edge"):
            p = d / arm / "12_kanten_zyklen_vs_iteration.png"
            e = lambda c: fmt(cv[c].iloc[-1], 2)                       # noqa: E731
            _plot_lines(cv, [("edge_cycles_cegar", C_COL, "-", "o", f"Kanten-Sicht, CEGAR ({e('edge_cycles_cegar')})"),
                             ("edge_cycles_control", K_COL, "-", "s",
                              f"Kanten-Sicht, Kontrolle ({e('edge_cycles_control')})"),
                             ("cycles_cegar", C_COL, "--", "o", f"Brett-Sicht, CEGAR ({e('cycles_cegar')})"),
                             ("cycles_control", K_COL, "--", "s",
                              f"Brett-Sicht, Kontrolle ({e('cycles_control')})")],
                        f"{head}\nZyklen im besten Read: Kanten- und Brett-Sicht",
                        "Zyklen im besten Read bis zur Iteration (Mittel über die Instanzen)",
                        f"{mean_it}; in Klammern: Wert nach Iteration {last}; Kanten-Sicht = "
                        "geschlossene Kantenschleifen\nohne Endpunkt (so findet CEGAR sie), "
                        "Brett-Sicht: Schleife am eigenen Pfad zählt als Grad", p, loc="upper right")
            files.append(p)
    return files


# Verletzungen des besten Reads: (Spalte, Name, Farbe, Marker)
VIOL = [("degree", "Grad", "#9467bd", "o"), ("coverage", "Coverage", "#8c564b", "s"),
        ("cycles", "echte Zyklen", "#e377c2", "^")]


def _plot_viol(cv, title, sub, path):
    """Quadratischer Plot: mittlere Verletzungen des besten Reads je Iteration, je Typ eine
    Farbe; CEGAR durchgezogen, Kontrolle gestrichelt; Wert der letzten Iteration in der
    Legende."""
    fig, ax = plt.subplots(figsize=(6.4, 6.4))
    for m, name, col, mk in VIOL:
        ax.plot(cv.index, cv[f"{m}_cegar"], "-" + mk, color=col, ms=4.5, lw=1.6,
                label=f"{name}, CEGAR ({fmt(cv[f'{m}_cegar'].iloc[-1], 2)})")
        ax.plot(cv.index, cv[f"{m}_control"], "--" + mk, color=col, ms=4.5, lw=1.4,
                mfc="white", label=f"{name}, Kontrolle ({fmt(cv[f'{m}_control'].iloc[-1], 2)})")
    ax.set_xlabel("Iteration (1 = gescheiterter Basis-Run)")
    ax.set_xticks(cv.index)
    ax.set_xlim(cv.index.min() - 0.3, cv.index.max() + 0.3)
    ax.set_ylim(bottom=0)
    ax.set_ylabel("Verletzungen im besten Read bis zur Iteration (Mittel über die Instanzen)")
    ax.set_title(f"{title}\n{_wrap(sub)}", fontsize=10)
    ax.grid(alpha=0.3)
    ax.legend(loc="upper right", frameon=True, framealpha=0.9, fontsize=8, ncol=1)
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)


VCOL = {"cascade": C_COL, "log": "#2ca02c", "log_allcolors": "#d62728"}
VMK = {"cascade": "o", "log": "D", "log_allcolors": "^"}


def _cactus_var(curves, m, title, ylab, sub, path):
    """Cactus-Plot mit mehreren Kurven, jede fuer sich aufsteigend sortiert; TTS99 (log): nur
    geloeste Instanzen, Kurvenlaenge = Anzahl geloester."""
    fig, ax = plt.subplots(figsize=(6.4, 6.4))
    xmax, fin = 0, []
    for vals, col, mk, name in curves:
        v = np.sort(np.asarray(vals, dtype=float))
        if m == "tts":
            v = v[np.isfinite(v)]
            name = f"{name}: {len(v)} gelöst"
            fin += list(v)
        xmax = max(xmax, len(v))
        ax.plot(np.arange(1, len(v) + 1), v, "-" + mk, color=col, ms=3.5, lw=1.6, label=name)
    if m == "tts":
        ax.set_yscale("log")
        if fin:
            lo = 10.0 ** np.floor(np.log10(min(fin)))
            hi = 10.0 ** np.ceil(np.log10(max(fin) * 1.01))
            ax.set_ylim(lo, max(hi, lo * 10))
        ax.yaxis.set_minor_formatter(matplotlib.ticker.NullFormatter())
        ax.set_xlabel("gelöste Instanzen, jede Kurve für sich aufsteigend sortiert")
        loc = "lower right"
    else:
        ax.set_xlabel("Instanzen, jede Kurve für sich aufsteigend sortiert")
        loc = "lower right" if m == "arpd" else "upper left"
    ax.set_xlim(0.5, max(xmax, 1) + 0.5)
    ax.xaxis.set_major_locator(matplotlib.ticker.MaxNLocator(integer=True))
    ax.set_ylabel(ylab)
    ax.set_title(f"{title}\n{_wrap(sub)}", fontsize=10)
    ax.grid(alpha=0.3)
    ax.legend(loc=loc, frameon=True, framealpha=0.9, fontsize=8)
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)


def plot_variants(res):
    """cegar_variants/<arm>/: die Plots 1-13 aus cegar_vs_control mit der Kontrolle und allen
    CEGAR-Varianten eines Arms in einem Plot, dazu 14 (Zyklen in ungeloesten Runs). Die
    Kontrolle ist in allen Varianten dieselbe (gleiche Runs, Seeds und Basis-QUBOs); das wird
    hier geprueft und dann einmal gezeichnet."""
    d = OUT / "cegar_variants"
    d.mkdir(parents=True, exist_ok=True)
    for old in list(d.glob("*.png")) + list(d.glob("*/*.png")):
        old.unlink()
    files = []
    ctrl = ("control", K_COL, "s", "Kontrolle")
    for arm in [a for a in ARMS if any(a in r["curves"] for r in res.values())]:
        have = [v for v in VARIANTS if v in res and arm in res[v]["curves"]]
        ref = res[have[0]]["curves"][arm]
        for v in have[1:]:
            cv = res[v]["curves"][arm]
            # Zeiten (cpu_*, tts_*) unterscheiden sich zwischen den Laeufen (andere Rechner),
            # die Stichproben der Kontrolle sind identisch
            cols = [c for c in ref.columns if c.endswith("_control")
                    and not c.startswith(("cpu_", "tts_"))]
            check(f"{LABEL[arm]}: Kontrolle in {VLABEL[v]} = Kontrolle in {VLABEL[have[0]]} "
                  "(alle Iterationskurven ausser Zeiten)",
                  cv.index.equals(ref.index)
                  and all(np.allclose(cv[c], ref[c], equal_nan=True) for c in cols))
        # eine Tabelle: <metrik>_control und <metrik>_<variante> (CEGAR-Zweig der Variante)
        cols = {c: ref[c] for c in ref.columns if c.endswith("_control")}
        for v in have:
            cv = res[v]["curves"][arm]
            cols.update({c[:-len("_cegar")] + "_" + v: cv[c] for c in cv.columns if c.endswith("_cegar")})
        # Zeiten: jede Variante mit der Kontrolle aus demselben Lauf (cpu_control_<variante>)
        cols.update({f"cpu_control_{v}": res[v]["curves"][arm]["cpu_control"] for v in have})
        va = pd.DataFrame(cols, index=ref.index)
        # TTS99 je Budget: geom. Mittel ueber die Instanzen, die in ALLEN Zweigen (CEGAR und
        # Kontrolle jedes Laufs) bis t loesen
        ti = {v: res[v]["tts_inst"][arm]["cegar"] for v in have}
        ti.update({f"control_{v}": res[v]["tts_inst"][arm]["control"] for v in have})
        fin_all = None                     # DataFrame Instanz x Iteration, beschriftet ausgerichtet
        for t_ in ti.values():
            fin_all = np.isfinite(t_) if fin_all is None else (fin_all & np.isfinite(t_))
        for k_, t_ in ti.items():
            va[f"tts_{k_}"] = [float(np.exp(np.log(t_[tt][fin_all[tt]]).mean())) if fin_all[tt].any()
                               else np.nan for tt in va.index]
        n_tts = [int(fin_all[tt].sum()) for tt in va.index]
        per_c = res[have[0]]["per"][arm]
        n, n_runs, n_it = len(per_c), int(per_c.n_runs.sum()), va.index.max()
        (d / arm).mkdir(parents=True, exist_ok=True)
        head = f"{LABEL[arm]}, {n_runs} Runs mit Auslöser: Kontrolle und CEGAR-Varianten"
        mean_it = f"Mittel über {n} Instanzen (je Instanz über ihre Runs)"
        L = lambda m, ls="-", suf="", c=True: (                                  # noqa: E731
            ([(f"{m}_control", K_COL, ls, "s", "Kontrolle" + suf)] if c else [])
            + [(f"{m}_{v}", VCOL[v], ls, VMK[v], VLABEL[v] + suf) for v in have])
        lv = lambda m, nd=2: [(c_, col, ls, mk, f"{nm} ({fmt(va[c_].iloc[-1], nd)})")   # noqa: E731
                              for c_, col, ls, mk, nm in L(m)]

        def save(p):
            files.append(p)
            return p
        # 1-4: Cactus-Plots ueber die Instanzen
        for m, fname, title, ylab, _ in METRICS:
            curves = [(per_c[f"{m}_control"], K_COL, "s", "Kontrolle")]
            curves += [(res[v]["per"][arm][f"{m}_cegar"], VCOL[v], VMK[v], VLABEL[v]) for v in have]
            _cactus_var(curves, m, f"{head}\n{title}", ylab,
                        f"{n} Instanzen, Paarvergleiche je Variante in den Variantenordnern (Plots 1-4)",
                        save(d / arm / f"{fname}.png"))
        # 5, 6, 10: bester Read bzw. Erfolgsrate bis t
        for m, fname, title, ylab, nd, loc in (
                ("success", "5_erfolgsrate_vs_iteration", "Erfolgsrate über die Iterationen",
                 "Anteil gelöster Runs (Mittel über die Instanzen)", 3, "lower right"),
                ("cycles", "6_zyklen_vs_iteration", "Echte Zyklen im besten Read über die Iterationen",
                 "echte Zyklen im besten Read bis zur Iteration (Mittel über die Instanzen)", 2, "upper right"),
                ("arpd", "10_arpd_vs_iteration", "ARPD des besten Reads über die Iterationen",
                 "ARPD bester Read bis zur Iteration [%] (Mittel über die Instanzen)", 2, "upper right")):
            _plot_lines(va, lv(m, nd), f"{head}\n{title}", ylab,
                        f"{mean_it}; in Klammern: Wert nach Iteration {n_it}", save(d / arm / f"{fname}.png"),
                        loc=loc)
        # 7: Verletzungen, drei Felder
        fig, axs = plt.subplots(1, 3, figsize=(17, 6))
        for ax, (m, name, _, _) in zip(axs, VIOL):
            for c_, col, ls, mk, nm in lv(m):
                ax.plot(va.index, va[c_], ls + mk, color=col, ms=4.5, lw=1.6, label=nm)
            ax.set_title(name, fontsize=11)
            ax.set_xlabel("Iteration (1 = gescheiterter Basis-Run)")
            ax.set_xticks(va.index)
            ax.set_ylim(bottom=0)
            ax.grid(alpha=0.3)
            ax.legend(loc="upper right", frameon=True, framealpha=0.9, fontsize=8)
        axs[0].set_ylabel("Verletzungen im besten Read bis zur Iteration (Mittel über die Instanzen)")
        fig.suptitle(f"{head}: Verletzungen im besten Read über die Iterationen\n{mean_it}; "
                     f"in Klammern: Wert nach Iteration {n_it}", fontsize=11)
        fig.tight_layout()
        fig.savefig(save(d / arm / "7_verletzungen_vs_iteration.png"), dpi=150)
        plt.close(fig)
        # 8: gefundene und aufgenommene Zyklen
        _plot_lines(va, L("found") + L("added", "--", ", davon neu ins QUBO", c=False),
                    f"{head}\nVerschiedene echte Zyklen in allen Reads mit der niedrigsten Energie",
                    "Zyklen je Iteration",
                    f"{mean_it}; durchgezogen: gefunden, gestrichelt: danach neu ins QUBO aufgenommen "
                    "(alle Farben: je Zyklus ein Term pro Farbe); Iteration 1: Auslöser",
                    save(d / arm / "8_zyklen_gefunden_vs_iteration.png"), loc="upper right")
        # 9: QUBO-Groesse
        _plot_lines(va, L("qubo_vars") + L("qubo_quad", "--", ", quadr. Terme", c=False),
                    f"{head}\nQUBO-Größe relativ zum Basis-QUBO",
                    "QUBO-Größe / Basis-QUBO (Mittel über die Instanzen)",
                    f"{mean_it}; durchgezogen: Variablen, gestrichelt: quadratische Terme; Kontrolle = "
                    "Basis-QUBO", save(d / arm / "9_qubo_groesse_vs_iteration.png"), loc="upper left",
                    ylim0=False)
        # 11: CPU-Zeit
        own = lambda m: [ln for v in have for ln in (                            # noqa: E731
            (f"{m}_{v}", VCOL[v], "-", VMK[v], f"{VLABEL[v]} ({fmt(va[f'{m}_{v}'].iloc[-1], 2)})"),
            (f"{m}_control_{v}", VCOL[v], "--", "s",
             f"Kontrolle zu {VLABEL[v]} ({fmt(va[f'{m}_control_{v}'].iloc[-1], 2)})"))]
        _plot_lines(va.loc[2:], own("cpu"), f"{head}\nSA-CPU-Zeit je Iteration",
                    "CPU-Zeit der Iteration [s] (Mittel über die Instanzen)",
                    f"{mean_it}; gestrichelt: Kontrolle aus demselben Lauf (die Läufe liefen auf "
                    "verschiedenen Rechnern, Zeiten nur innerhalb eines Laufs vergleichbar); Iteration 1 "
                    f"(Basis-Run des Hauptlaufs) nicht gezeigt; in Klammern: Wert nach Iteration {n_it}",
                    save(d / arm / "11_cpu_zeit_vs_iteration.png"), loc="lower right")
        # 12: Kanten- und Brett-Sicht (edge)
        if arm.endswith("_edge"):
            _plot_lines(va, lv("edge_cycles") + [(c_, col, "--", mk, nm + ", Brett-Sicht")
                                                 for c_, col, _, mk, nm in L("cycles")],
                        f"{head}\nZyklen im besten Read: Kanten- und Brett-Sicht",
                        "Zyklen im besten Read bis zur Iteration (Mittel über die Instanzen)",
                        f"{mean_it}; durchgezogen: Kanten-Sicht (so findet CEGAR sie, in Klammern nach "
                        f"Iteration {n_it}), gestrichelt: Brett-Sicht",
                        save(d / arm / "12_kanten_zyklen_vs_iteration.png"), loc="upper right")
        # 13: TTS99 je Budget
        _plot_lines(va.loc[2:], own("tts"), f"{head}\nTTS99 über die Iterationen",
                    "TTS99 [s] (geom. Mittel über die Instanzen)",
                    f"TTS99 bei einem Budget von t Iterationen wie in den Variantenordnern; geom. Mittel "
                    f"über die Instanzen, die in allen Zweigen bis t lösen (n = {min(n_tts[1:])}-"
                    f"{max(n_tts[1:])}); gestrichelt: Kontrolle aus demselben Lauf (Zeiten nur innerhalb "
                    f"eines Laufs vergleichbar); in Klammern: Wert nach Iteration {n_it}",
                    save(d / arm / "13_tts99_vs_iteration.png"), loc="upper left", logy=True,
                    headroom=6.0)
        # 14: Zyklen im Read mit der niedrigsten Energie, nur ungeloeste Runs
        nu = {"control": ref["n_unsolved_inst_control"].iloc[0]}
        nu.update({v: res[v]["curves"][arm]["n_unsolved_inst_cegar"].iloc[0] for v in have})
        lines14 = [(c_, col, ls, mk, f"{nm} ({fmt(va[c_].iloc[-1], 2)}; {int(nu[c_.split('_', 3)[-1]])} Inst.)")
                   for c_, col, ls, mk, nm in L("low_cyc_unsolved")]
        _plot_lines(va, lines14, f"{head}\nZyklen in ungelösten Runs über die Iterationen",
                    "Zyklen im Read mit der niedrigsten Energie der Iteration (Mittel über die Instanzen)",
                    "nur Runs, die der Zweig bis Iteration "
                    f"{n_it} nicht löst; Read mit der niedrigsten Energie auf dem gesampelten QUBO (mit "
                    "Zyklus-Termen); " + ("Kanten-Sicht" if arm.endswith("_edge") else "Brett-Sicht")
                    + "; je Instanz Mittel über ihre ungelösten Runs, dann über die Instanzen mit "
                    "solchen Runs; in Klammern: Wert nach Iteration 10 und Zahl der Instanzen",
                    save(d / arm / "14_zyklen_ungeloeste_runs_vs_iteration.png"), loc="center right")
    return files


def cegar_tests(per):
    res = {}
    for arm, df in per.items():
        r = {}
        for m, lb in (("cycles", True), ("success", False), ("arpd", True)):
            r[m] = paired(df[f"{m}_cegar"], df[f"{m}_control"], lower_better=lb)
        both = np.isfinite(df.tts_cegar) & np.isfinite(df.tts_control)
        r["tts_both_finite"] = paired(np.log10(df.tts_cegar[both]), np.log10(df.tts_control[both]))
        oc = int((np.isfinite(df.tts_cegar) & ~np.isfinite(df.tts_control)).sum())
        ok = int((~np.isfinite(df.tts_cegar) & np.isfinite(df.tts_control)).sum())
        r["tts_only_finite"] = {"cegar": oc, "control": ok,
                                "p": float(stats.binomtest(min(oc, ok), oc + ok).pvalue)
                                if oc + ok else float("nan")}
        res[arm] = r
    return res


def boot_ci_mean(values, B=20000, seed=0):
    """Mittelwert und 95-%-Bootstrap-Intervall (Perzentile, Resampling ueber die Instanzen).
    Die Werte werden sortiert, damit das Ergebnis nicht von ihrer Reihenfolge abhaengt."""
    x = np.sort(np.asarray(values, float))
    means = x[np.random.default_rng(seed).integers(0, len(x), (B, len(x)))].mean(axis=1)
    return float(x.mean()), float(np.percentile(means, 2.5)), float(np.percentile(means, 97.5))


def gain_difference(cell, edge):
    """Unterschied der CEGAR-Gewinne zwischen den Encodings (Paper, CEGAR for Solution Quality).
    cell, edge: {Instanz: (Erfolgsrate CEGAR, Erfolgsrate Kontrolle)}. Auf den Instanzen, die in
    beiden Encodings vorkommen: (Gewinn cell) - (Gewinn edge) in Prozentpunkten, gepaart."""
    shared = sorted(set(cell) & set(edge))
    d = [100 * ((cell[i][0] - cell[i][1]) - (edge[i][0] - edge[i][1])) for i in shared]
    m, lo, hi = boot_ci_mean(d)
    return {"n": len(shared), "mean_points": m, "ci95_low": lo, "ci95_high": hi,
            "cell_larger": int(sum(v > 0 for v in d)), "edge_larger": int(sum(v < 0 for v in d)),
            "equal": int(sum(v == 0 for v in d))}


def gain_differences(per):
    """gain_difference fuer jeden Solver, der in beiden Encodings Runs mit Ausloeser hat."""
    out = {}
    for solver in ("sa", "qa"):
        c, e = per.get(f"{solver}_cell"), per.get(f"{solver}_edge")
        if c is None or e is None:
            continue
        pairs = [dict(zip(df.instance, zip(df.success_cegar, df.success_control))) for df in (c, e)]
        out[solver] = gain_difference(*pairs)
    return out


# ------------------------------------------------------------ RQ1-RQ3

def read_metrics(T):
    """Pro (Instanz, Arm, Zeit) aus den Reads der Basis-Iterationen (Hauptlauf)."""
    it = T["iterations"]
    base = it[it.branch == "base"][["iteration_uid", "run_uid", "instance", "arm",
                                    "annealing_time_us", "encoding"]]
    free = T["instances"].set_index("instance").free_cells
    arm_t = T["instance_arm"]
    emin = {(i, e): v for i, e, v in zip(arm_t.instance, arm_t.encoding, arm_t.E_min)}
    r = T["reads"].merge(base, on="iteration_uid")
    r["T"] = r.annealing_time_us.fillna(-1).astype(int)
    r["cf"] = r.correct_cells / free.loc[r.instance].values
    r["E_min"] = [emin[k] for k in zip(r.instance, r.encoding)]
    r["arpd"] = (r.energy - r.E_min) / r.E_min.abs() * 100
    r["cyc"] = r.n_cycles > 0
    key = ["instance", "arm", "T"]
    g = r.groupby(key)
    allr = pd.DataFrame({"mean_correct_frac": g.cf.mean(), "cycle_read_share": g.cyc.mean(),
                         "mean_arpd_reads": g.arpd.mean(), "solution_read_share":
                         g["class"].apply(lambda c: (c == "solution").mean())})
    bi = r.loc[r.sort_values(["iteration_uid", "read"]).groupby("iteration_uid").energy.idxmin()]
    gb = bi.groupby(key)
    bestm = pd.DataFrame({"best_correct_frac": gb.cf.mean(), "best_cycle_share": gb.cyc.mean(),
                          "best_coverage_share": gb.coverage.apply(lambda v: (v > 0).mean()),
                          "best_degree_share": gb.degree.apply(lambda v: (v > 0).mean()),
                          "best_disconnected_share": gb.disconnected_cells.apply(lambda v: (v > 0).mean())})
    out = allr.join(bestm).reset_index()
    return out, r


def verify_rq(T, rm, d):
    # Kennzahlen des Hauptlaufs gegen die bisherige Auswertung (analysis.json)
    # aktuelle Auswertung (QA_T = 400), nicht die 20-us-Kopie in <datensatz>/meta
    have_run = MAIN_ANALYSIS.exists()
    a = json.loads(MAIN_ANALYSIS.read_text(encoding="utf-8")) if have_run else None
    ia = T["instance_arm"]
    for arm in ARMS:
        t = QA_T if arm.startswith("qa_") else None
        x = ia[(ia.arm == arm) & ((ia.annealing_time_us == t) if t else ia.annealing_time_us.isna())]
        x = x.set_index("instance")
        if have_run:
            diff_s = max(abs(x.loc[i, "success_rate"] - v[arm]["success"]) for i, v in a["per_instance"].items())
            diff_p = max(abs(x.loc[i, "p_gs"] - v[arm]["p_gs"]) for i, v in a["per_instance"].items())
            tts_ok = all((math.isinf(x.loc[i, "tts99_s"]) and v[arm]["tts_qpu"] in (None, float("inf")))
                         or (v[arm]["tts_qpu"] is not None and math.isclose(x.loc[i, "tts99_s"],
                                                                             v[arm]["tts_qpu"]))
                         for i, v in a["per_instance"].items())
            check(f"{LABEL[arm]}: Erfolgsrate, p_gs, TTS99 = bisherige Auswertung (analysis.json)",
                  diff_s < 1e-12 and diff_p < 1e-12 and tts_ok,
                  f"max. Abweichung Erfolg {diff_s:.1e}, p_gs {diff_p:.1e}")
        else:
            skip(f"{LABEL[arm]}: Erfolgsrate, p_gs, TTS99 = bisherige Auswertung (analysis.json)")
        solved = int(T["runs"][(T["runs"].arm == arm)].success.sum())
        check(f"{LABEL[arm]}: geloeste Runs aller Zeiten = Records",
              solved == sum(int(json.loads(l)["success"]) for l in open(
                  d / "meta" / "final_experiment" / "2026-10-18_17-59-00" / f"runs_{arm}.jsonl",
                  encoding="utf-8")))
    # Read-Metriken direkt aus den Rohdaten (unabhaengig vom Datensatz), Stichprobe
    if not have_run:
        skip("RQ-Read-Metriken (24 zufaellige Instanz x Arm x Zeit) direkt aus den Rohdateien "
             "nachgerechnet")
        return
    rawdir = ROOT / "results"
    inst = T["instances"].set_index("instance")
    it = T["iterations"]
    rng = random.Random(3)
    keys = rng.sample(sorted(set(zip(rm.instance, rm.arm, rm["T"]))), 24)
    bad = []
    for (i, arm, t) in keys:
        enc = arm.split("_")[1]
        mod = load_instance(inst.loc[i, "path"])
        mdl = Model(mod, enc, preprocess(mod)[0])
        ref = grid_to_board(json.loads(inst.loc[i, "reference_solution"]))
        chk = ReadChecker(mod, enc, ref, mdl.var_of)
        sel = it[(it.branch == "base") & (it.instance == i) & (it.arm == arm)
                 & (it.annealing_time_us.fillna(-1) == t)]
        cf, cyc, bcf = [], [], []
        for f in sel.raw_file:
            ss = load_sampleset(rawdir / f)
            order = list(ss.variables)
            res = [chk.check(dict(zip(order, row))) for row in ss.record.sample.tolist()]
            cf += [x["correct_cells"] / inst.loc[i, "free_cells"] for x in res]
            cyc += [x["n_cycles"] > 0 for x in res]
            b = int(np.argmin(ss.record.energy))
            bcf.append(res[b]["correct_cells"] / inst.loc[i, "free_cells"])
        row = rm[(rm.instance == i) & (rm.arm == arm) & (rm["T"] == t)].iloc[0]
        if not (math.isclose(np.mean(cf), row.mean_correct_frac) and
                math.isclose(np.mean(cyc), row.cycle_read_share, abs_tol=1e-12) and
                math.isclose(np.mean(bcf), row.best_correct_frac)):
            bad.append((i, arm, t))
    check("RQ-Read-Metriken (24 zufaellige Instanz x Arm x Zeit) direkt aus den Rohdateien "
          "nachgerechnet", not bad, f"Abweichungen: {bad[:3]}")


# ------------------------------------------------------------ Bericht

def fmt(v, nd=3):
    if v is None or (isinstance(v, float) and math.isnan(v)):
        return "–"
    if isinstance(v, float) and math.isinf(v):
        return "∞"
    return f"{v:.{nd}g}" if abs(v) < 1e-3 and v != 0 else f"{v:.{nd}f}"


def fp(p):
    return "–" if p is None or math.isnan(p) else (f"{p:.1e}" if p < 1e-3 else f"{p:.3f}")


def report(res, files):
    a = ["# Auswertung auf dem Datensatz", ""]
    a += ["## CEGAR gegen Kontrolle (Instanzen gepaart)", "",
          "Varianten: cascade = Rosenberg-Kaskade (Paper, `cegar_vs_control/`), log = "
          "logarithmischer Zyklus-Term (`cegar_log_vs_control/`), log_allcolors = log-Term, jeder "
          "Zyklus in allen Farben (`cegar_log_allcolors_vs_control/`); gemeinsamer Plot in "
          "`cegar_variants/`.", "",
          "| Variante | Arm | Instanzen | Runs | Zyklen bester Read C / K | p | Erfolgsrate C / K | p | "
          "ARPD C / K [%] | p | TTS beide endlich: C schneller / langsamer, p | nur C / nur K endlich, p |",
          "|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for variant, rv in res.items():
      for arm, df in rv["per"].items():
        r = rv["ct"][arm]
        tb, to = r["tts_both_finite"], r["tts_only_finite"]
        a.append(f"| {variant} | {LABEL[arm]} | {len(df)} | {int(df.n_runs.sum())} | "
                 f"{fmt(r['cycles']['mean_x'], 2)} / {fmt(r['cycles']['mean_y'], 2)} | {fp(r['cycles']['p'])} | "
                 f"{fmt(r['success']['mean_x'])} / {fmt(r['success']['mean_y'])} | {fp(r['success']['p'])} | "
                 f"{fmt(r['arpd']['mean_x'], 2)} / {fmt(r['arpd']['mean_y'], 2)} | {fp(r['arpd']['p'])} | "
                 f"{tb['x_better']} / {tb['y_better']} (n={tb['n']}), {fp(tb['p'])} | "
                 f"{to['cegar']} / {to['control']}, {fp(to['p'])} |")
    a += ["", "Zyklen im Read niedrigster Energie, letzte Iteration, ungeloeste Runs (Figure 6 rechts): "
          "je Instanz gemittelt, gepaart ueber die Instanzen mit ungeloesten Runs in beiden Zweigen "
          "(Wilcoxon, zweiseitig).", "",
          "| Variante | Arm | Instanzen | Zyklen C / K | C weniger / mehr / gleich | p |",
          "|---|---|---|---|---|---|"]
    for variant, rv in res.items():
      for arm in rv["per"]:
        lu = rv["ct"][arm].get("low_cyc_unsolved")
        if lu:
            a.append(f"| {variant} | {LABEL[arm]} | {lu['n']} | {fmt(lu['mean_x'], 2)} / "
                     f"{fmt(lu['mean_y'], 2)} | {lu['x_better']} / {lu['y_better']} / {lu['ties']} | "
                     f"{fp(lu['p'])} |")
    a += ["", "Unterschied der Gewinne zwischen den Encodings (Erfolgsrate CEGAR - Kontrolle, cell minus "
          "edge, in Prozentpunkten): gepaart ueber die Instanzen, die in beiden Encodings vorkommen; "
          "95-%-Bootstrap-Intervall (20000 Resamples, Seed 0).", "",
          "| Variante | Solver | Instanzen | cell - edge [Punkte] | 95-%-Intervall | cell groesser / "
          "edge groesser / gleich |", "|---|---|---|---|---|---|"]
    for variant, rv in res.items():
      for solver, g in rv.get("gain_diff", {}).items():
        a.append(f"| {variant} | {solver.upper()} | {g['n']} | {g['mean_points']:+.1f} | "
                 f"[{g['ci95_low']:.1f}, {g['ci95_high']:.1f}] | {g['cell_larger']} / "
                 f"{g['edge_larger']} / {g['equal']} |")
    a += ["", f"Plots ({len(files)}): `<variante>/<arm>/1_zyklen.png`, `2_erfolgsrate.png`, "
          "`3_arpd.png`, `4_tts99.png`, `5_erfolgsrate_vs_iteration.png`, "
          "`6_zyklen_vs_iteration.png`, `7_verletzungen_vs_iteration.png`; "
          "`cegar_variants/erfolgsrate_vs_iteration_<arm>.png`", ""]
    a += ["## RQ1-RQ3 und Preprocessing", "",
          "Plots und Tabellen (Markdown, CSV, LaTeX) in `RQ1/`, `RQ2/`, `limitations/` und `preprocessing/`; "
          "die vorab festgelegten Tests sind dort identisch zu src/final_experiment/analyze.py "
          "(siehe Pruefungen).", ""]
    a += ["## Pruefungen", "", "| Pruefung | Ergebnis |", "|---|---|"]
    for name, ok, det in CHECKS:
        a.append(f"| {name} | {'ok' if ok else 'FEHLER'}{(' - ' + det) if det and not ok else ''} |")
    if SKIPPED:
        a += ["", f"Uebersprungen, weil der Laufordner des Hauptlaufs fehlt (`{MAIN_RUN.relative_to(ROOT)}`, "
              "nicht Teil des Zenodo-Datensatzes):", ""] + [f"- {s}" for s in SKIPPED]
    (OUT / "report.md").write_text("\n".join(a) + "\n", encoding="utf-8")


def rq_folders(T, rm, best):
    """RQ1/, RQ2/, limitations/, preprocessing/ mit Plots und Tabellen (analysis_rq.py);
    vorab festgelegte Tests muessen exakt der bisherigen Auswertung entsprechen."""
    import analysis_rq as AR
    Q, insts, ids = AR.build(T, rm)
    R, both_emb = AR.preregistered(Q, insts, ids)
    a = json.loads(MAIN_ANALYSIS.read_text(encoding="utf-8")) if MAIN_ANALYSIS.exists() else None
    for k in ("rq1", "rq2", "rq3"):
        name = (f"{k.upper()}: alle vorab festgelegten Tests (p, Holm, Mittel, Zaehlungen, Fits, "
                "Grenzen) = bisherige Auswertung (analysis.json)")
        if a is None:
            skip(name)
            continue
        diff = AR.compare(AR.clean(R[k]), {kk: a[k][kk] for kk in R[k]})
        check(name, not diff, f"{len(diff)} Abweichungen, z. B. {diff[:3]}")
    ia = T["instance_arm"].set_index(["instance", "arm"])
    bad = []
    for arm, D in Q.items():
        reads = 1000 if arm.startswith("qa_") else 100
        k = "qpu_s" if arm.startswith("qa_") else "cpu_s"
        t = ia.xs(arm, level="arm")
        t = t[t.annealing_time_us == AR.QA_T] if arm.startswith("qa_") else t
        for i, v in D.items():
            if v[k] is not None and not math.isclose(v[k], t.loc[i, "t_read_s"] * reads, rel_tol=1e-9):
                bad.append((arm, i))
    check("Zeit pro Aufruf (aus den Iterationen) = t_read * Reads (aus instance_arm)", not bad, str(bad[:3]))
    x = T["instance_arm"]
    red = (1 - x.qubo_after_variables / x.qubo_before_variables) * 100
    check("Preprocessing: Variablen-Reduktion = 1 - nachher/vorher",
          np.allclose(red, x.qubo_variable_reduction_pct))
    AR.rq1(Q, insts, ids, R, both_emb, OUT)
    rob = AR.rq1_without_training(Q, insts, ids, R, both_emb, OUT)
    chg = [f"{s} {k}" for s, m in rob["table3"].items() for k, r in m.items()
           if not (r["same_winner"] and r["same_significance"])]
    check(f"RQ1 ohne die {len(AR.TRAINING)} Trainingsinstanzen ({rob['n_instances']} Instanzen): jede Zeile "
          "von Table 3 (cell vs. edge) behaelt Gewinner und Signifikanz (p < 0.05)", not chg,
          ("geaendert: " + ", ".join(chg)) if chg else "")
    AR.rq2(Q, insts, ids, R, OUT)
    AR.rq3(Q, insts, ids, R, OUT)
    AR.preprocessing(T, insts, ids, OUT)
    an_checks, summary = AR.annealing(T, best, OUT)
    for name, ok, det in an_checks:
        check(name, ok, det)
    for enc, sm in summary.items():
        if a is None:
            skip(f"Annealing {enc}: TTS99 je Zeit und Erfolgsrate je Zeit = bisherige Auswertung")
            continue
        sel = a["anneal_selection"][enc]
        ok_t = sm["common"] == sel["common_n"] and all(
            math.isclose(sm["tts_read"][t], sel["geomean_common"][str(t)], rel_tol=1e-9) for t in AR.TIMES)
        ok_s = all(math.isclose(sm["success_all"][t], a["overview_all_times"][f"qa_{enc}@{t}"]["success_mean"],
                                rel_tol=1e-12) for t in AR.TIMES)
        check(f"Annealing {enc}: TTS99 je Zeit (geom. Mittel, {sm['common']} ueberall loesbare) und "
              "Erfolgsrate je Zeit = bisherige Auswertung", ok_t and ok_s,
              f"TTS {'ok' if ok_t else 'ABWEICHUNG'}, Erfolg {'ok' if ok_s else 'ABWEICHUNG'}")
    return rob


def main():
    d = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "results" / "dataset"
    OUT.mkdir(parents=True, exist_ok=True)
    T = load(d)
    res, files = {}, []
    for v in [v for v in VARIANTS if (T["cycle_runs"].cycle_variant == v).any()]:
        best = best_reads(T, v)
        per, best = cegar_vs_control(T, best, v)
        verify_cegar(T, per, best, d, v)
        ct = cegar_tests(per)
        curves, tts_inst = iteration_curves(T, per, v, ct)
        files += plot_cegar(per, ct, curves, v)
        res[v] = {"per": per, "ct": ct, "curves": curves, "best": best, "tts_inst": tts_inst,
                  "gain_diff": gain_differences(per)}
    files += plot_variants(res)
    rm, _ = read_metrics(T)
    verify_rq(T, rm, d)
    rob = rq_folders(T, rm, res["cascade"]["best"])
    report(res, files)

    def dump(r):
        return {"cegar_vs_control": r["ct"],
                "gain_difference_cell_minus_edge": r["gain_diff"],
                "iteration_curves": {a: json.loads(c.reset_index().to_json(orient="records", double_precision=15))
                                     for a, c in r["curves"].items()},       # NaN -> null
                "per_instance": {a: df.replace(np.inf, None).to_dict("records")
                                 for a, df in r["per"].items()}}
    # Paper-Variante (cascade) auf oberster Ebene wie bisher (paper_figures.py), alle unter variants
    (OUT / "results.json").write_text(json.dumps(
        {**dump(res["cascade"]), "checks": CHECKS,
         "variants": {v: dump(r) for v, r in res.items()},
         "robustness_without_training": rob},
        indent=1, default=float), encoding="utf-8")
    for name, ok, det in CHECKS:
        print(("ok     " if ok else "FEHLER ") + name + (f" ({det})" if det else ""))
    for name in SKIPPED:
        print("uebersprungen (Laufordner des Hauptlaufs fehlt) " + name)
    print(f"\n{sum(ok for _, ok, _ in CHECKS)}/{len(CHECKS)} Pruefungen ok -> {OUT}")
    return 0 if all(ok for _, ok, _ in CHECKS) else 1


if __name__ == "__main__":
    sys.exit(main())

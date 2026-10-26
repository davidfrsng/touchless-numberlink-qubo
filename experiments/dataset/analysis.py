"""Auswertung auf dem gemeinsamen Datensatz, mit unabhaengiger Nachrechnung.

Aufruf (Repo-Root): python experiments/dataset/analysis.py [<datensatz_dir>]
Schreibt nach results/final_dataset_analysis/:
  cegar_vs_control/<arm>/      je Arm 6 quadratische Plots (1_zyklen, 2_erfolgsrate,
                               3_arpd, 4_tts99): CEGAR und Kontrolle als Kurven,
                               jede fuer sich aufsteigend sortiert (Cactus-Plot);
                               TTS99 nur geloeste Instanzen (Kurvenlaenge =
                               Anzahl geloester); Paarvergleich pro Instanz im Titel;
                               5_erfolgsrate_vs_iteration, 6_zyklen_vs_iteration:
                               je Iteration Mittel ueber die Instanzen (pro Instanz
                               ueber ihre Runs), letzte Iteration = Plot 2 bzw. 1
  report.md, results.json      Kennzahlen, Tests, RQ1-RQ3, Pruefungen

CEGAR gegen Kontrolle (gueltige Zyklus-Laeufe, primary, Runs mit Ausloeser):
  bester Read eines Runs = Read mit der niedrigsten Basis-Energie ueber
  Iteration 1 und alle Iterationen des Zweigs (erster bei Gleichstand)
  Zyklen = echte Zyklen dieses Reads; ARPD = (E - E_min)/|E_min|*100;
  Erfolgsrate = geloeste Runs / Runs; TTS99 = t_run*ln(0.01)/ln(1 - Erfolgsrate)
  mit t_run = mittlere Rechenzeit der Zusatziterationen (SA CPU, QA QPU).
  Pro Instanz Mittel ueber die Runs, Test gepaart ueber Instanzen (Wilcoxon).
RQ1-RQ3: Hauptlauf, QA bei der fest gewaehlten Zeit 400 µs (METHODS.md, Abschnitt 13); Read-Metriken
  nur auf beidseitig vorhandenen (eingebetteten) Instanzen.
"""
import json
import math
import random
import sys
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


def check(name, ok, detail=""):
    CHECKS.append((name, bool(ok), detail))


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
        "n_cycles", "disconnected_cells", "correct_cells", "chain_break_fraction"])
    return T


# ------------------------------------------------------------ CEGAR gegen Kontrolle

def best_reads(T):
    """Pro (Zyklus-Run, Zweig): bester Read ueber Iteration 1 + Zweig-Iterationen."""
    it, cr, reads = T["iterations"], T["cycle_runs"], T["reads"]
    done = cr[(cr.status == "done") & cr.primary]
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


def cegar_vs_control(T, best):
    inst = T["instances"].set_index("instance")
    arm_t = T["instance_arm"]
    emin = {(i, e): v for i, e, v in zip(arm_t.instance, arm_t.encoding, arm_t.E_min)}
    cr = T["cycle_runs"]
    done = cr[(cr.status == "done") & cr.primary].set_index(["run_uid", "cycle_run"])
    best = best.join(done[["instance", "arm", "encoding", "solver"]],
                     on=["run_uid", "cycle_run"])
    best["E_min"] = [emin[(i, e)] for i, e in zip(best.instance, best.encoding)]
    best["arpd"] = (best.base_energy - best.E_min) / best.E_min.abs() * 100
    per = {}
    for arm in ARMS:
        rows = []
        for i, g in done[done.arm == arm].groupby("instance"):
            row = {"instance": i, "L": inst.loc[i, "L"], "N": inst.loc[i, "N"], "n_runs": len(g)}
            for b in ("cegar", "control"):
                bb = best[(best.instance == i) & (best.arm == arm) & (best.branch == b)]
                qa = arm.startswith("qa_")
                t = (g[f"{b}_qpu_access_time_us_total"] / 1e6 if qa else g[f"{b}_cpu_time_s_total"])
                s = g[f"{b}_success"].astype(bool).mean()
                row.update({f"cycles_{b}": bb.n_cycles.mean(),
                            f"cycle_share_{b}": (bb.n_cycles > 0).mean(),
                            f"success_{b}": s, f"arpd_{b}": bb.arpd.mean(),
                            f"t_run_{b}": t.mean(), f"tts_{b}": tts99(t.mean(), s)})
            rows.append(row)
        df = pd.DataFrame(rows).sort_values(["L", "instance"]).reset_index(drop=True)
        per[arm] = df
    return per, best


def iteration_curves(T, per):
    """Pro Arm und Iteration t (1 = gescheiterter Basis-Run): Anteil geloester Runs
    bis t und echte Zyklen im besten Read bis t (niedrigste Basis-Energie ueber die
    Iterationen 1..t, erster bei Gleichstand wie in best_reads). Je Instanz ueber
    ihre Runs gemittelt, dann ueber die Instanzen; nach dem Ende eines Zweigs bleibt
    der Stand. Bei der letzten Iteration gleich success_* bzw. cycles_* aus per."""
    it, cr, reads = T["iterations"], T["cycle_runs"], T["reads"]
    done = cr[(cr.status == "done") & cr.primary]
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
                                                                 "n_cycles"]]
    j = m.merge(sub, on="iteration_uid").sort_values(["run_uid", "cycle_run", "branch", "it", "read"])
    k = j.loc[j.groupby(["run_uid", "cycle_run", "branch", "it"]).base_energy.idxmin()]
    cyc = {}                                           # (run_uid, cycle_run, branch) -> Zyklen je t
    for key, g in k.sort_values("it").groupby(["run_uid", "cycle_run", "branch"]):
        best_e, best_c, cur, out = np.inf, np.nan, {}, []
        for e, c, tt in zip(g.base_energy, g.n_cycles, g.it):
            if e < best_e:                             # Gleichstand: frueherer Read bleibt
                best_e, best_c = e, c
            cur[tt] = best_c
        last = np.nan
        for tt in range(1, t_max + 1):
            last = cur.get(tt, last)
            out.append(last)
        cyc[key] = out
    curves = {}
    for arm in ARMS:
        x = done[done.arm == arm]
        res = {}
        for b in ("cegar", "control"):
            sit = x[f"{b}_solved_it"].fillna(np.inf).values
            s = pd.DataFrame([(sit <= tt).astype(float) for tt in range(1, t_max + 1)],
                             columns=x.instance.values).T.groupby(level=0).mean().mean()
            c = pd.DataFrame([cyc[(u, cid, b)] for u, cid in zip(x.run_uid, x.cycle_run)],
                             index=x.instance.values).groupby(level=0).mean().mean()
            res[f"success_{b}"] = s.values
            res[f"cycles_{b}"] = c.values
            check(f"{LABEL[arm]} {b}: Iterationskurven bei Iteration {t_max} = Erfolgsrate und Zyklen "
                  "bester Read (Mittel ueber die Instanzen)",
                  np.isclose(s.values[-1], per[arm][f"success_{b}"].mean())
                  and np.isclose(c.values[-1], per[arm][f"cycles_{b}"].mean()),
                  f"{s.values[-1]} / {per[arm][f'success_{b}'].mean()}, "
                  f"{c.values[-1]} / {per[arm][f'cycles_{b}'].mean()}")
        curves[arm] = pd.DataFrame(res, index=pd.Index(range(1, t_max + 1), name="it"))
    return curves


def verify_cegar(T, per, best, d):
    cia = T["cycle_instance_arm"]
    cia = cia[cia.primary].set_index(["instance", "arm"])
    for arm, df in per.items():
        x = cia.loc[[(i, arm) for i in df.instance]]
        for b in ("cegar", "control"):
            check(f"{LABEL[arm]} {b}: Erfolgsrate = cycle_instance_arm",
                  np.allclose(df[f"success_{b}"], x[f"success_{b}"]))
            check(f"{LABEL[arm]} {b}: ARPD = cycle_instance_arm (andere Herleitung: "
                  "beste Basis-Energie der Zyklus-Runs)",
                  np.allclose(df[f"arpd_{b}"], x[f"arpd_best_{b}_pct"]))
            a, c = df[f"tts_{b}"].values, x[f"tts99_{b}_s"].values
            check(f"{LABEL[arm]} {b}: TTS99 = cycle_instance_arm",
                  np.all((np.isinf(a) & np.isinf(c)) | np.isclose(a, c)))
    # Erfolg gegen die Original-Records (nicht aus dem Datensatz abgeleitet)
    for cr_id in T["cycle_runs"][T["cycle_runs"].primary].cycle_run.unique():
        for f in sorted((d / "meta" / "cycle_static_local" / cr_id).glob("runs_*.jsonl")):
            arm = f.stem.replace("runs_", "")
            if arm not in per or not T["cycle_runs"][(T["cycle_runs"].cycle_run == cr_id)
                                                     & (T["cycle_runs"].arm == arm)].primary.all():
                continue
            recs = [json.loads(l) for l in open(f, encoding="utf-8")]
            done = [r for r in recs if r["status"] == "done"]
            for b in ("cegar", "control"):
                s = pd.Series([r[b]["success"] for r in done],
                              index=[r["instance"] for r in done]).groupby(level=0).mean()
                df = per[arm].set_index("instance")
                check(f"{LABEL[arm]} {b}: Erfolgsrate = Original-Records ({cr_id})",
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
    check(f"beste Reads ({len(best)}): Basis-Energie aus dem Bitstring neu berechnet", bad_e == 0,
          f"{bad_e} Abweichungen")
    check(f"beste Reads ({len(best)}): echte Zyklen aus dem Bitstring neu berechnet", bad_c == 0,
          f"{bad_c} Abweichungen")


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
    ax.set_title(f"{title}\n{sub}", fontsize=10)
    ax.grid(alpha=0.3)
    # TTS-Kurven enden oben links/mittig, unten rechts ist frei
    ax.legend(loc="lower right" if m == "tts" else "upper left", frameon=True, framealpha=0.9,
              fontsize=9)
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)


def _plot_iter(cv, m, title, ylab, sub, path):
    """Quadratischer Plot: CEGAR und Kontrolle je Iteration (Mittel ueber die Instanzen)."""
    fig, ax = plt.subplots(figsize=(6.4, 6.4))
    for b, col, mk, name in CURVES:
        ax.plot(cv.index, cv[f"{m}_{b}"], "-" + mk, color=col, ms=4.5, lw=1.6, label=name)
    ax.set_xlabel("Iteration (1 = gescheiterter Basis-Run)")
    ax.set_xticks(cv.index)
    ax.set_xlim(cv.index.min() - 0.3, cv.index.max() + 0.3)
    ax.set_ylim(bottom=0)
    ax.set_ylabel(ylab)
    ax.set_title(f"{title}\n{sub}", fontsize=10)
    ax.grid(alpha=0.3)
    # Erfolg steigt (links oben frei), Zyklen fallen bzw. bleiben (links unten frei)
    ax.legend(loc="upper left" if m == "success" else "lower left", frameon=True, framealpha=0.9,
              fontsize=9)
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)


def plot_cegar(per, ct, curves):
    """cegar_vs_control/<arm>/<metrik>.png: 4 Arme x 6 Plots = 24 Plots."""
    d = OUT / "cegar_vs_control"
    for old in list(OUT.glob("cegar_vs_control_*.png")) + list(d.glob("*.png")):
        old.unlink()                                  # fruehere Plot-Varianten ersetzen
    files = []
    for arm, df in per.items():
        (d / arm).mkdir(parents=True, exist_ok=True)
        r = ct[arm]
        head = f"{LABEL[arm]}, {int(df.n_runs.sum())} Runs mit Auslöser"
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
            _plot_metric(df, m, f"{head}: {title}", ylab, sub, p)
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
            _plot_iter(cv, m, f"{head}: {title}", ylab, sub, p)
            files.append(p)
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
    rel = Path("final_experiment") / "2026-10-18_17-59-00" / "analysis" / "analysis.json"
    # aktuelle Auswertung (QA_T = 400), nicht die 20-us-Kopie in <datensatz>/meta
    a = json.loads((ROOT / "results" / rel).read_text(encoding="utf-8"))
    ia = T["instance_arm"]
    for arm in ARMS:
        t = QA_T if arm.startswith("qa_") else None
        x = ia[(ia.arm == arm) & ((ia.annealing_time_us == t) if t else ia.annealing_time_us.isna())]
        x = x.set_index("instance")
        diff_s = max(abs(x.loc[i, "success_rate"] - v[arm]["success"]) for i, v in a["per_instance"].items())
        diff_p = max(abs(x.loc[i, "p_gs"] - v[arm]["p_gs"]) for i, v in a["per_instance"].items())
        tts_ok = all((math.isinf(x.loc[i, "tts99_s"]) and v[arm]["tts_qpu"] in (None, float("inf")))
                     or (v[arm]["tts_qpu"] is not None and math.isclose(x.loc[i, "tts99_s"],
                                                                         v[arm]["tts_qpu"]))
                     for i, v in a["per_instance"].items())
        check(f"{LABEL[arm]}: Erfolgsrate, p_gs, TTS99 = bisherige Auswertung (analysis.json)",
              diff_s < 1e-12 and diff_p < 1e-12 and tts_ok,
              f"max. Abweichung Erfolg {diff_s:.1e}, p_gs {diff_p:.1e}")
        solved = int(T["runs"][(T["runs"].arm == arm)].success.sum())
        check(f"{LABEL[arm]}: geloeste Runs aller Zeiten = Records",
              solved == sum(int(json.loads(l)["success"]) for l in open(
                  d / "meta" / "final_experiment" / "2026-10-18_17-59-00" / f"runs_{arm}.jsonl",
                  encoding="utf-8")))
    # Read-Metriken direkt aus den Rohdaten (unabhaengig vom Datensatz), Stichprobe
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


def report(per, ct, files):
    a = ["# Auswertung auf dem Datensatz", ""]
    a += ["## CEGAR gegen Kontrolle (gueltige Laeufe, Instanzen gepaart)", "",
          "| Arm | Instanzen | Runs | Zyklen bester Read C / K | p | Erfolgsrate C / K | p | "
          "ARPD C / K [%] | p | TTS beide endlich: C schneller / langsamer, p | nur C / nur K endlich, p |",
          "|---|---|---|---|---|---|---|---|---|---|---|"]
    for arm, df in per.items():
        r = ct[arm]
        tb, to = r["tts_both_finite"], r["tts_only_finite"]
        a.append(f"| {LABEL[arm]} | {len(df)} | {int(df.n_runs.sum())} | "
                 f"{fmt(r['cycles']['mean_x'], 2)} / {fmt(r['cycles']['mean_y'], 2)} | {fp(r['cycles']['p'])} | "
                 f"{fmt(r['success']['mean_x'])} / {fmt(r['success']['mean_y'])} | {fp(r['success']['p'])} | "
                 f"{fmt(r['arpd']['mean_x'], 2)} / {fmt(r['arpd']['mean_y'], 2)} | {fp(r['arpd']['p'])} | "
                 f"{tb['x_better']} / {tb['y_better']} (n={tb['n']}), {fp(tb['p'])} | "
                 f"{to['cegar']} / {to['control']}, {fp(to['p'])} |")
    a += ["", f"Plots ({len(files)}): `cegar_vs_control/<arm>/1_zyklen.png`, `2_erfolgsrate.png`, "
          "`3_arpd.png`, `4_tts99.png`, `5_erfolgsrate_vs_iteration.png`, "
          "`6_zyklen_vs_iteration.png`", ""]
    a += ["## RQ1-RQ3 und Preprocessing", "",
          "Plots und Tabellen (Markdown, CSV, LaTeX) in `RQ1/`, `RQ2/`, `limitations/` und `preprocessing/`; "
          "die vorab festgelegten Tests sind dort identisch zu src/final_experiment/analyze.py "
          "(siehe Pruefungen).", ""]
    a += ["## Pruefungen", "", "| Pruefung | Ergebnis |", "|---|---|"]
    for name, ok, det in CHECKS:
        a.append(f"| {name} | {'ok' if ok else 'FEHLER'}{(' - ' + det) if det and not ok else ''} |")
    (OUT / "report.md").write_text("\n".join(a) + "\n", encoding="utf-8")


def rq_folders(T, rm, best):
    """RQ1/, RQ2/, limitations/, preprocessing/ mit Plots und Tabellen (analysis_rq.py);
    vorab festgelegte Tests muessen exakt der bisherigen Auswertung entsprechen."""
    import analysis_rq as AR
    Q, insts, ids = AR.build(T, rm)
    R, both_emb = AR.preregistered(Q, insts, ids)
    rel = Path("final_experiment") / "2026-10-18_17-59-00" / "analysis" / "analysis.json"
    a = json.loads((ROOT / "results" / rel).read_text(encoding="utf-8"))
    for k in ("rq1", "rq2", "rq3"):
        diff = AR.compare(AR.clean(R[k]), {kk: a[k][kk] for kk in R[k]})
        check(f"{k.upper()}: alle vorab festgelegten Tests (p, Holm, Mittel, Zaehlungen, Fits, "
              "Grenzen) = bisherige Auswertung (analysis.json)", not diff,
              f"{len(diff)} Abweichungen, z. B. {diff[:3]}")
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
    AR.rq2(Q, insts, ids, R, OUT)
    AR.rq3(Q, insts, ids, R, OUT)
    AR.preprocessing(T, insts, ids, OUT)
    an_checks, summary = AR.annealing(T, best, OUT)
    for name, ok, det in an_checks:
        check(name, ok, det)
    for enc, sm in summary.items():
        sel = a["anneal_selection"][enc]
        ok_t = sm["common"] == sel["common_n"] and all(
            math.isclose(sm["tts_read"][t], sel["geomean_common"][str(t)], rel_tol=1e-9) for t in AR.TIMES)
        ok_s = all(math.isclose(sm["success_all"][t], a["overview_all_times"][f"qa_{enc}@{t}"]["success_mean"],
                                rel_tol=1e-12) for t in AR.TIMES)
        check(f"Annealing {enc}: TTS99 je Zeit (geom. Mittel, {sm['common']} ueberall loesbare) und "
              "Erfolgsrate je Zeit = bisherige Auswertung", ok_t and ok_s,
              f"TTS {'ok' if ok_t else 'ABWEICHUNG'}, Erfolg {'ok' if ok_s else 'ABWEICHUNG'}")


def main():
    d = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "results" / "dataset"
    OUT.mkdir(parents=True, exist_ok=True)
    T = load(d)
    best = best_reads(T)
    per, best = cegar_vs_control(T, best)
    verify_cegar(T, per, best, d)
    ct = cegar_tests(per)
    curves = iteration_curves(T, per)
    files = plot_cegar(per, ct, curves)
    rm, _ = read_metrics(T)
    verify_rq(T, rm, d)
    rq_folders(T, rm, best)
    report(per, ct, files)
    (OUT / "results.json").write_text(json.dumps(
        {"cegar_vs_control": ct, "checks": CHECKS,
         "iteration_curves": {a: c.reset_index().to_dict("records") for a, c in curves.items()},
         "per_instance": {a: df.replace(np.inf, None).to_dict("records") for a, df in per.items()}},
        indent=1, default=float), encoding="utf-8")
    for name, ok, det in CHECKS:
        print(("ok     " if ok else "FEHLER ") + name + (f" ({det})" if det else ""))
    print(f"\n{sum(ok for _, ok, _ in CHECKS)}/{len(CHECKS)} Pruefungen ok -> {OUT}")
    return 0 if all(ok for _, ok, _ in CHECKS) else 1


if __name__ == "__main__":
    sys.exit(main())

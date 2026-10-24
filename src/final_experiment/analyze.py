"""Auswertung des finalen Experiments (Abschnitt 13 in METHODS.md).

Liest nur die gespeicherten Dateien eines Run-Verzeichnisses (runs_*.jsonl,
manifest.json, config.json) und rechnet alle Aggregate, Tests und Tabellen.
Schreibt nach <run_dir>/analysis/:
  analysis.json   alle Kennzahlen maschinenlesbar (unendlich -> null)
  report.md       Tabellen fuer RQ1-RQ3

Definitionen:
  p_gs          gepoolt ueber alle Reads aller gueltigen Runs (Iteration 1)
  t_read        QA: qpu_access_time / num_reads; SA: cpu_time / num_reads
                (Wall-Variante: wall_time / num_reads)
  TTS99         t_read * ln(0.01) / ln(1 - p_gs); p_gs = 0 -> unendlich
  Erfolgsrate   geloeste Runs / gueltige Runs (error ausgeschlossen)
  nicht einbettbar -> Erfolgsrate 0, p_gs 0, TTS unendlich (primaer);
                sekundaer nur beidseitig einbettbare Instanzen
  QA-Zeit pro Encoding: niedrigste Median-TTS99 (QPU) ueber alle Instanzen,
                bei Gleichstand die kuerzere Zeit
  --qa-time=T   feste QA-Zeit fuer die Vergleiche (Paper: 400 µs). Die Vorab-Regel
                ist im Hauptlauf nicht definiert (Median-TTS99 = unendlich bei allen
                Zeiten); sie wird weiter berechnet und im Report dokumentiert.

Tests gepaart: Wilcoxon signed-rank (stetig, TTS auf log10), McNemar exakt
(geloest bei > 0 %, >= 50 %, 100 %), Holm innerhalb jeder RQ, Wilson-95-%-KI.

Aufruf: python src/final_experiment/analyze.py <run_dir>
"""
import json
import math
import sys
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
from scipy import optimize, stats

INF = float("inf")
LN01 = math.log(0.01)
THRESHOLDS = {"gt0": lambda s: s > 0, "ge50": lambda s: s >= 0.5, "all": lambda s: s >= 1.0}


# ---------------------------------------------------------------- Laden

def jl(p):
    return [json.loads(l) for l in open(p, encoding="utf-8") if l.strip()] if p.exists() else []


def tts99(t_read, p):
    if p <= 0:
        return INF
    if p >= 1:
        return t_read
    return t_read * LN01 / math.log1p(-p)


def aggregate_cell(recs, solver):
    """Kennzahlen einer (Instanz, Arm[, Zeit]) aus ihren gueltigen Runs."""
    n = len(recs)
    if any(r["status"] == "not_embeddable" for r in recs):
        return dict(n_runs=n, n_solved=0, success=0.0, p_gs=0.0, p_gs_runs=[0.0] * n,
                    tts_qpu=INF, tts_wall=INF, t_read=None, embeddable=False,
                    arpd=None, cbf=None, qpu_us=0, failed_violations=Counter())
    its = [r["iterations"][0] for r in recs]
    reads = sum(it["num_reads"] for it in its)
    hits = sum(it["n_reads_at_E_min"] for it in its)
    p = hits / reads
    if solver == "QA":
        t = float(np.mean([it["qpu_access_time_us"] / it["num_reads"] for it in its])) * 1e-6
    else:
        t = float(np.mean([it["cpu_time_s"] / it["num_reads"] for it in its]))
    tw = float(np.mean([it["wall_time_s"] / it["num_reads"] for it in its]))
    viol = Counter()
    for r, it in zip(recs, its):
        if not r["success"]:
            for cat, c in it["best_read_violations"].items():
                viol[cat] += c > 0
    return dict(
        n_runs=n, n_solved=sum(r["success"] for r in recs),
        success=sum(r["success"] for r in recs) / n, p_gs=p,
        p_gs_runs=[it["p_gs"] for it in its], tts_qpu=tts99(t, p), tts_wall=tts99(tw, p),
        t_read=t, embeddable=True,
        arpd=float(np.mean([(it["E_best"] - r["E_min"]) / abs(r["E_min"]) * 100
                            for r, it in zip(recs, its)])),
        cbf=(float(np.mean([it["chain_break_fraction_mean"] for it in its]))
             if solver == "QA" else None),
        qpu_us=sum(it.get("qpu_access_time_us", 0) for it in its),
        failed_violations=viol)


def load(rd, cfg, insts):
    """A[arm][zeit][instanz] -> Kennzahlen (SA: zeit None) und Plausibilitaetschecks."""
    A, checks = {}, defaultdict(Counter)
    for arm in cfg["arms"]:
        solver = "QA" if arm.startswith("qa_") else "SA"
        latest = {}
        for r in jl(rd / f"runs_{arm}.jsonl"):
            k = (r["instance"], r["run_index"], r.get("annealing_time_us"))
            if k not in latest or r["status"] != "error" or latest[k]["status"] == "error":
                latest[k] = r
        times = cfg["annealing_times_us"] if solver == "QA" else [None]
        want = {(i, r, t) for i in insts for r in range(cfg["num_runs"]) for t in times}
        checks[arm]["missing"] = len(want - set(latest))
        groups = defaultdict(list)
        for (i, _, t), r in latest.items():
            checks[arm]["status_" + r["status"]] += 1
            if r["status"] == "error":
                continue
            groups[(i, t)].append(r)
            if len(r["iterations"]) > 1 or r.get("cycle_terms_added"):
                checks[arm]["cegar_triggered"] += 1
            for it in r["iterations"]:
                if it["n_reads_at_E_min"] != it["reads_at_E_min_by_class"]["valid"]:
                    checks[arm]["gs_read_not_valid"] += 1
        A[arm] = {t: {i: aggregate_cell(groups[(i, t)], solver) for i in insts} for t in times}
    return A, checks


# ---------------------------------------------------------------- Statistik

def wilson(k, n, z=1.959964):
    if n == 0:
        return (None, None)
    ph = k / n
    den = 1 + z * z / n
    c = (ph + z * z / (2 * n)) / den
    h = z * math.sqrt(ph * (1 - ph) / n + z * z / (4 * n * n)) / den
    return (c - h, c + h)


def wilcoxon(x, y):
    """Gepaart, Nulldifferenzen verworfen (zero_method wilcox). Die Differenzen
    werden auf 12 Nachkommastellen gerundet: ohne das zerlegt Gleitkomma-Rauschen
    echte Gleichstaende (0.3 - 0.2 != 0.1) und verfaelscht die Raenge."""
    x, y = np.asarray(x, float), np.asarray(y, float)
    d = np.round(x - y, 12)
    nz = d[d != 0]
    out = dict(n=len(d), n_nonzero=int(len(nz)), mean_x=float(np.mean(x)) if len(x) else None,
               mean_y=float(np.mean(y)) if len(y) else None,
               median_diff=float(np.median(d)) if len(d) else None,
               n_x_greater=int((d > 0).sum()), n_y_greater=int((d < 0).sum()))
    out["p"] = float(stats.wilcoxon(nz).pvalue) if len(nz) else 1.0
    return out


def mcnemar(a, b):
    a, b = np.asarray(a, bool), np.asarray(b, bool)
    only_a, only_b = int((a & ~b).sum()), int((~a & b).sum())
    n = only_a + only_b
    p = float(stats.binomtest(min(only_a, only_b), n, 0.5).pvalue) if n else 1.0
    return dict(n=len(a), x_yes=int(a.sum()), y_yes=int(b.sum()), only_x=only_a, only_y=only_b, p=p)


def spearman(x, y):
    # auf 12 Nachkommastellen runden, damit Gleichstaende (z. B. Differenzen) exakt bleiben
    x, y = np.round(np.asarray(x, float), 12), np.round(np.asarray(y, float), 12)
    if len(x) < 3 or len(set(x)) < 2 or len(set(y)) < 2:
        return dict(n=len(x), rho=None, p=None)
    r = stats.spearmanr(x, y)
    return dict(n=len(x), rho=float(r.statistic), p=float(r.pvalue))


def logit_fit(x, k, n):
    """Binomiale logistische Regression success ~ x (Runs je Instanz)."""
    x, k, n = (np.asarray(v, float) for v in (x, k, n))
    mu, sd = x.mean(), x.std() or 1.0
    z = (x - mu) / sd

    def nll(b):
        eta = b[0] + b[1] * z
        return -np.sum(k * eta - n * np.logaddexp(0, eta))

    res = optimize.minimize(nll, [0.0, 0.0], method="BFGS")
    ll = -res.fun
    p0 = k.sum() / n.sum()
    ll0 = float(np.sum(k * np.log(p0) + (n - k) * np.log1p(-p0))) if 0 < p0 < 1 else 0.0
    slope = res.x[1] / sd
    intercept = res.x[0] - res.x[1] * mu / sd
    return dict(n=len(x), slope=float(slope), intercept=float(intercept),
                x50=float(-intercept / slope) if slope else None,
                aic=float(4 - 2 * ll), mcfadden_r2=float(1 - ll / ll0) if ll0 else None,
                converged=bool(res.success))


def auc_lower_is_better(x, solved):
    """P(Merkmal einer ungeloesten Instanz > Merkmal einer geloesten), Ties halb."""
    xs = [v for v, s in zip(x, solved) if s]
    xu = [v for v, s in zip(x, solved) if not s]
    if not xs or not xu:
        return None
    return float(stats.mannwhitneyu(xu, xs).statistic / (len(xs) * len(xu)))


def holm(tests):
    """tests: {name: dict mit 'p'} -> setzt 'p_holm' in jedem dict."""
    items = sorted(((n, t) for n, t in tests.items() if t.get("p") is not None),
                   key=lambda kv: kv[1]["p"])
    m, run = len(items), 0.0
    for k, (_, t) in enumerate(items):
        run = max(run, min(1.0, (m - k) * t["p"]))
        t["p_holm"] = run
    return tests


def median(xs):
    return float(np.median(xs)) if len(xs) else None


def finite(*vals):
    return all(v is not None and math.isfinite(v) for v in vals)


# ---------------------------------------------------------------- Bausteine

def overview(D, ids):
    k = sum(D[i]["n_solved"] for i in ids)
    n = sum(D[i]["n_runs"] for i in ids)
    p = [D[i]["p_gs"] for i in ids]
    s = [D[i]["success"] for i in ids]
    return dict(n_inst=len(ids), runs=n, solved=k, rate=k / n if n else None,
                wilson=wilson(k, n), p_gs_mean=float(np.mean(p)), p_gs_std=float(np.std(p, ddof=1)),
                success_mean=float(np.mean(s)), success_std=float(np.std(s, ddof=1)),
                inst_gt0=sum(x > 0 for x in s), inst_ge50=sum(x >= 0.5 for x in s),
                inst_all=sum(x >= 1 for x in s),
                embeddable=sum(D[i]["embeddable"] for i in ids),
                tts_qpu_median=median([D[i]["tts_qpu"] for i in ids]),
                tts_wall_median=median([D[i]["tts_wall"] for i in ids]),
                qpu_s=sum(D[i]["qpu_us"] for i in ids) * 1e-6)


def paired(DX, DY, ids):
    """Alle gepaarten Vergleiche X gegen Y auf denselben Instanzen."""
    both = [i for i in ids if finite(DX[i]["tts_qpu"], DY[i]["tts_qpu"])]
    out = dict(
        success=wilcoxon([DX[i]["success"] for i in ids], [DY[i]["success"] for i in ids]),
        p_gs=wilcoxon([DX[i]["p_gs"] for i in ids], [DY[i]["p_gs"] for i in ids]),
        log10_tts_qpu=wilcoxon([math.log10(DX[i]["tts_qpu"]) for i in both],
                               [math.log10(DY[i]["tts_qpu"]) for i in both]),
        tts_both_solved=len(both),
        tts_ratio_median=(median([DX[i]["tts_qpu"] / DY[i]["tts_qpu"] for i in both])
                          if both else None))
    for name, f in THRESHOLDS.items():
        out[f"mcnemar_{name}"] = mcnemar([f(DX[i]["success"]) for i in ids],
                                         [f(DY[i]["success"]) for i in ids])
    return out


def strata_table(Q, ids, insts, key):
    rows = []
    for g in sorted({key(insts[i]) for i in ids}, key=lambda v: (isinstance(v, str), v)):
        sub = [i for i in ids if key(insts[i]) == g]
        row = dict(group=g, n=len(sub))
        for arm, D in Q.items():
            s = [D[i]["success"] for i in sub]
            row[arm] = dict(success_mean=float(np.mean(s)),
                            success_std=float(np.std(s, ddof=1)) if len(s) > 1 else 0.0,
                            p_gs_mean=float(np.mean([D[i]["p_gs"] for i in sub])),
                            inst_gt0=sum(x > 0 for x in s),
                            tts_qpu_median=median([D[i]["tts_qpu"] for i in sub]))
        rows.append(row)
    return rows


def rq3_for(D, ids, insts, enc):
    E = [i for i in ids if D[i]["embeddable"]]
    feats = {"max_chain": lambda i: insts[i]["embedding"][enc]["max_chain_length"],
             "L": lambda i: insts[i]["L"], "N": lambda i: insts[i]["N"],
             "physical_qubits": lambda i: insts[i]["embedding"][enc]["physical_qubits"]}
    k = [D[i]["n_solved"] for i in E]
    n = [D[i]["n_runs"] for i in E]
    solved = [D[i]["n_solved"] > 0 for i in E]
    out = dict(n_embeddable=len(E), predictors={}, predictors_all_instances={},
               by_max_chain=[], extremes={})
    for name, f in feats.items():
        x = [f(i) for i in E]
        out["predictors"][name] = dict(
            spearman_success=spearman(x, [D[i]["success"] for i in E]),
            logit=logit_fit(x, k, n), auc_ever_solved=auc_lower_is_better(x, solved))
    for name in ("L", "N"):  # alle Instanzen, nicht einbettbar = 0
        x = [feats[name](i) for i in ids]
        out["predictors_all_instances"][name] = dict(
            spearman_success=spearman(x, [D[i]["success"] for i in ids]),
            logit=logit_fit(x, [D[i]["n_solved"] for i in ids], [D[i]["n_runs"] for i in ids]),
            auc_ever_solved=auc_lower_is_better(x, [D[i]["n_solved"] > 0 for i in ids]))
    for c in sorted({feats["max_chain"](i) for i in E}):
        sub = [i for i in E if feats["max_chain"](i) == c]
        kk, nn = sum(D[i]["n_solved"] for i in sub), sum(D[i]["n_runs"] for i in sub)
        out["by_max_chain"].append(dict(
            max_chain=c, n_inst=len(sub), solved=kk, runs=nn, rate=kk / nn, wilson=wilson(kk, nn),
            p_gs_mean=float(np.mean([D[i]["p_gs"] for i in sub])),
            inst_gt0=sum(D[i]["n_solved"] > 0 for i in sub)))
    ever = [i for i in ids if D[i]["n_solved"] > 0]
    never = [i for i in ids if D[i]["n_solved"] == 0]
    for name in ("N", "L", "max_chain"):
        f = feats[name]
        pool_n = [i for i in never if D[i]["embeddable"] or name != "max_chain"]
        pool_e = E if name == "max_chain" else ids
        best = max(ever, key=f, default=None)
        first = min(pool_n, key=f, default=None)
        emb = max(E, key=f, default=None)
        out["extremes"][name] = dict(
            largest_solved=(best, f(best)) if best else None,
            first_unsolved=(first, f(first)) if first else None,
            largest_embeddable=(emb, f(emb)) if emb and pool_e else None)
    return out


# ---------------------------------------------------------------- Bericht

def fm(x, d=3):
    if x is None:
        return "–"
    if isinstance(x, float) and math.isinf(x):
        return "∞"
    if isinstance(x, float) and math.isnan(x):
        return "–"
    if isinstance(x, int):
        return str(x)
    return f"{x:.{d}f}"


def fs(x):
    """Zeit in s mit 3 signifikanten Stellen."""
    if x is None:
        return "–"
    return "∞" if math.isinf(x) else f"{x:.3g}"


def fp(t):
    p, ph = t.get("p"), t.get("p_holm")
    s = "–" if p is None else (f"{p:.1e}" if p < 1e-3 else f"{p:.3f}")
    if ph is not None:
        s += f" (Holm {ph:.1e})" if ph < 1e-3 else f" (Holm {ph:.3f})"
    return s


def ms(m, s, d=3):
    return f"{m:.{d}f} ± {s:.{d}f}"


def paired_rows(name, r, lx, ly):
    w = r["success"]
    rows = [
        f"| {name}: Erfolgsrate | {fm(w['mean_x'])} | {fm(w['mean_y'])} | "
        f"{w['n_x_greater']} / {w['n_y_greater']} / {w['n'] - w['n_nonzero']} | {fp(w)} |",
        f"| {name}: p_gs | {fm(r['p_gs']['mean_x'])} | {fm(r['p_gs']['mean_y'])} | "
        f"{r['p_gs']['n_x_greater']} / {r['p_gs']['n_y_greater']} / "
        f"{r['p_gs']['n'] - r['p_gs']['n_nonzero']} | {fp(r['p_gs'])} |",
        f"| {name}: TTS99 {lx}/{ly} (Median-Verhältnis, n={r['tts_both_solved']}) | | "
        f"{fs(r['tts_ratio_median'])} | {r['log10_tts_qpu']['n_y_greater']} / "
        f"{r['log10_tts_qpu']['n_x_greater']} / – | {fp(r['log10_tts_qpu'])} |"]
    for name_t, lab in (("gt0", "> 0 %"), ("ge50", "≥ 50 %"), ("all", "100 %")):
        m = r[f"mcnemar_{name_t}"]
        rows.append(f"| {name}: gelöst {lab} (Instanzen) | {m['x_yes']} | {m['y_yes']} | "
                    f"{m['only_x']} / {m['only_y']} / – | {fp(m)} |")
    return rows


def report(R):
    L = []
    a = L.append
    a(f"# Auswertung finales Experiment `{R['run_dir_name']}`\n")
    a("Erzeugt von `src/final_experiment/analyze.py` nach METHODS.md Abschnitt 13. "
      "Mittelwerte ± Standardabweichung über Instanzen. TTS99 pro Read "
      "(QA: QPU-Access-Zeit, SA: CPU-Zeit), unlösbar = ∞.\n")

    a("## Plausibilität\n")
    a("| Arm | fehlende Runs | Status | CEGAR ausgelöst | Grundzustand ≠ gültig |")
    a("|---|---|---|---|---|")
    for arm, c in R["checks"].items():
        st = ", ".join(f"{k[7:]} {v}" for k, v in sorted(c.items()) if k.startswith("status_"))
        a(f"| {arm} | {c.get('missing', 0)} | {st} | {c.get('cegar_triggered', 0)} | "
          f"{c.get('gs_read_not_valid', 0)} |")
    a("")

    a("## Wahl der Annealing-Zeit (vorab festgelegte Regel)\n")
    a("| Encoding | " + " | ".join(f"{t} µs" for t in R["times"]) + " | gewählt |")
    a("|---|" + "---|" * (len(R["times"]) + 1))
    for enc, s in R["anneal_selection"].items():
        a(f"| {enc}: Median-TTS99 [s] | " + " | ".join(fs(s["median_tts"][str(t)]) for t in R["times"])
          + f" | **{s['chosen']} µs**"
          + (f" (fest gewählt; Regel: {s['rule_choice']} µs{', Gleichstand' if s['tie'] else ''})"
             if s.get("fixed") else (' (Gleichstand)' if s['tie'] else '')) + " |")
        a(f"| {enc}: Instanzen mit p_gs > 0 | " + " | ".join(str(s["inst_gt0"][str(t)]) for t in R["times"]) + " | |")
        a(f"| {enc}: geom. Mittel TTS99 auf {s['common_n']} überall lösbaren [s] | "
          + " | ".join(fs(s["geomean_common"][str(t)]) for t in R["times"]) + " | |")
    a("")
    for enc, s in R["anneal_selection"].items():
        if all(v is None or math.isinf(v) for v in s["median_tts"].values()):
            a(f"**Achtung {enc}:** Median-TTS99 ist bei allen Zeiten ∞ (weniger als die Hälfte der "
              f"Instanzen lösbar); die Regel entscheidet nur über den Gleichstand zugunsten der kürzesten Zeit.\n")

    a("## Überblick pro Arm\n")
    a("| Arm | Runs gelöst | Erfolgsrate [95 %-KI] | Erfolgsrate/Instanz | p_gs/Instanz | "
      "Inst. > 0 / ≥ 50 % / 100 % | einbettbar | Median-TTS99 QPU/CPU [s] | Median-TTS99 Wall [s] |")
    a("|---|---|---|---|---|---|---|---|---|")
    for arm, o in R["overview"].items():
        lo, hi = o["wilson"]
        a(f"| {arm} | {o['solved']}/{o['runs']} | {o['rate']:.3f} [{lo:.3f}, {hi:.3f}] | "
          f"{ms(o['success_mean'], o['success_std'])} | {ms(o['p_gs_mean'], o['p_gs_std'])} | "
          f"{o['inst_gt0']} / {o['inst_ge50']} / {o['inst_all']} | {o['embeddable']}/{o['n_inst']} | "
          f"{fs(o['tts_qpu_median'])} | {fs(o['tts_wall_median'])} |")
    a("")
    a("QA bei allen Zeiten:\n")
    a("| Arm | Zeit | Runs gelöst | Erfolgsrate | p_gs/Instanz | Inst. > 0 | Median-TTS99 [s] | QPU [s] |")
    a("|---|---|---|---|---|---|---|---|")
    for key, o in R["overview_all_times"].items():
        arm, t = key.split("@")
        a(f"| {arm} | {t} µs | {o['solved']}/{o['runs']} | {o['rate']:.3f} | "
          f"{ms(o['p_gs_mean'], o['p_gs_std'])} | {o['inst_gt0']} | {fs(o['tts_qpu_median'])} | "
          f"{o['qpu_s']:.0f} |")
    a("")

    hdr = ["| Vergleich | X | Y | X besser / Y besser / gleich | p |", "|---|---|---|---|---|"]
    a("## RQ1: Cell gegen Edge\n")
    a("### Struktur (X = cell, Y = edge)\n")
    a("| Größe | X | Y | X > Y / Y > X / gleich | p |")
    a("|---|---|---|---|---|")
    for k, t in R["rq1"]["structure"].items():
        a(f"| {k} (n={t['n']}) | {fm(t['mean_x'], 2)} | {fm(t['mean_y'], 2)} | "
          f"{t['n_x_greater']} / {t['n_y_greater']} / {t['n'] - t['n_nonzero']} | {fp(t)} |")
    a("")
    for key, title in (("qa", "Unter QA (primär: Erfolgsrate), X = cell, Y = edge, jeweils gewählte Zeit"),
                       ("qa_both_embeddable", "Unter QA, nur beidseitig einbettbar (sekundär)"),
                       ("sa", "Unter SA (primär: p_gs, TTS99), X = cell, Y = edge")):
        a(f"### {title}\n")
        L.extend(hdr)
        L.extend(paired_rows(key, R["rq1"][key], "cell", "edge"))
        a("")
    a("### Interaktion (Vorteil von Edge unter SA gegenüber unter QA)\n")
    it = R["rq1"]["interaction"]
    a("| Größe | unter SA | unter QA | n | p |")
    a("|---|---|---|---|---|")
    t = it["delta_p_gs"]
    a(f"| p_gs(edge) − p_gs(cell) | {fm(t['mean_y'])} | {fm(t['mean_x'])} | {t['n']} | {fp(t)} |")
    t = it["log10_tts_ratio"]
    a(f"| log10 TTS(cell)/TTS(edge), in allen 4 Armen lösbar | {fm(t['mean_y'])} | {fm(t['mean_x'])} | "
      f"{t['n']} | {fp(t)} |")
    a("")
    a("### Cell gegen Edge bei gleicher Annealing-Zeit (Sensitivität, ohne Holm)\n")
    a("| Zeit | Erfolgsrate cell | Erfolgsrate edge | cell > / edge > / gleich | p |")
    a("|---|---|---|---|---|")
    for t, r in R["rq1"]["equal_time"].items():
        w = r["success"]
        a(f"| {t} µs | {fm(w['mean_x'])} | {fm(w['mean_y'])} | {w['n_x_greater']} / "
          f"{w['n_y_greater']} / {w['n'] - w['n_nonzero']} | {fp(w)} |")
    a("")

    a("## RQ2: SA gegen QA (X = SA, Y = QA bei gewählter Zeit)\n")
    for enc in ("cell", "edge"):
        r = R["rq2"][enc]
        a(f"### {enc}\n")
        L.extend(hdr)
        L.extend(paired_rows(enc, r["paired"], "SA", "QA"))
        a("")
        g = r["gap_vs_L"]
        a(f"- Abstand wächst mit L? Spearman(L, log10 TTS_QA − log10 TTS_SA) auf beidseitig lösbaren: "
          f"ρ = {fm(g['tts']['rho'])}, n = {g['tts']['n']}, {fp(g['tts'])}")
        a(f"- Spearman(L, p_gs_SA − p_gs_QA) auf allen Instanzen: ρ = {fm(g['p_gs']['rho'])}, "
          f"n = {g['p_gs']['n']}, {fp(g['p_gs'])}")
        a("")
    a("### SA gegen QA bei allen Zeiten (p_gs, Sensitivität, ohne Holm)\n")
    a("| Encoding | Zeit | p_gs SA | p_gs QA | SA > / QA > / gleich | p |")
    a("|---|---|---|---|---|---|")
    for key, w in R["rq2"]["all_times"].items():
        enc, t = key.split("@")
        a(f"| {enc} | {t} µs | {fm(w['mean_x'])} | {fm(w['mean_y'])} | {w['n_x_greater']} / "
          f"{w['n_y_greater']} / {w['n'] - w['n_nonzero']} | {fp(w)} |")
    a("")

    a("## RQ3: Grenzen von QA (gewählte Zeit)\n")
    for enc in ("cell", "edge"):
        r = R["rq3"][enc]
        a(f"### {enc} ({r['n_embeddable']} einbettbare Instanzen)\n")
        a("| max. Chain | Instanzen | Runs gelöst | Erfolgsrate [95 %-KI] | p_gs | Inst. > 0 |")
        a("|---|---|---|---|---|---|")
        for b in r["by_max_chain"]:
            lo, hi = b["wilson"]
            a(f"| {b['max_chain']} | {b['n_inst']} | {b['solved']}/{b['runs']} | {b['rate']:.3f} "
              f"[{lo:.3f}, {hi:.3f}] | {b['p_gs_mean']:.3f} | {b['inst_gt0']} |")
        a("")
        a("| Prädiktor | Spearman ρ (Erfolgsrate) | p | AUC (je gelöst) | logit AIC | McFadden R² | x bei 50 % |")
        a("|---|---|---|---|---|---|---|")
        for name, p in r["predictors"].items():
            s = p["spearman_success"]
            a(f"| {name} (einbettbar) | {fm(s['rho'])} | {fp(s)} | {fm(p['auc_ever_solved'])} | "
              f"{fm(p['logit']['aic'], 1)} | {fm(p['logit']['mcfadden_r2'])} | {fm(p['logit']['x50'], 2)} |")
        for name, p in r["predictors_all_instances"].items():
            s = p["spearman_success"]
            a(f"| {name} (alle 103) | {fm(s['rho'])} | {fp(s)} | {fm(p['auc_ever_solved'])} | "
              f"{fm(p['logit']['aic'], 1)} | {fm(p['logit']['mcfadden_r2'])} | {fm(p['logit']['x50'], 2)} |")
        a("")
        a("| Achse | größte gelöste | erste ungelöste | größte einbettbare |")
        a("|---|---|---|---|")
        for name, e in r["extremes"].items():
            cell = lambda v: f"{v[0]} ({v[1]:.3g})" if v else "–"  # noqa: E731
            a(f"| {name} | {cell(e['largest_solved'])} | {cell(e['first_unsolved'])} | "
              f"{cell(e['largest_embeddable'])} |")
        a("")

    for key, title in (("by_stratum", "Pro Härte-Stratum L"), ("by_grid", "Pro Gittergröße")):
        a(f"## {title} (Erfolgsrate pro Instanz, Mittel ± Std; in Klammern Instanzen mit Erfolg > 0)\n")
        arms = list(R["overview"])
        a("| Gruppe | n | " + " | ".join(arms) + " |")
        a("|---|---|" + "---|" * len(arms))
        for row in R[key]:
            a(f"| {row['group']} | {row['n']} | " + " | ".join(
                f"{ms(row[x]['success_mean'], row[x]['success_std'], 2)} ({row[x]['inst_gt0']})"
                for x in arms) + " |")
        a("")

    a("## Sekundär\n")
    a("| Arm | ARPD [%] | Chain-Break-Anteil | Verstöße des besten Reads in gescheiterten Runs |")
    a("|---|---|---|---|")
    for arm, s in R["secondary"].items():
        v = ", ".join(f"{k} {c}" for k, c in s["failed_violations"].items() if c)
        a(f"| {arm} | {fm(s['arpd_mean'], 2)} ± {fm(s['arpd_std'], 2)} | {fm(s['cbf_mean'], 4)} | {v} |")
    a("")
    return "\n".join(L)


# ---------------------------------------------------------------- Hauptablauf

def clean(o):
    if isinstance(o, float):
        return None if not math.isfinite(o) else o
    if isinstance(o, dict):
        return {str(k): clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [clean(v) for v in o]
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating,)):
        return clean(float(o))
    return o


def main(rd, qa_time=None):
    rd = Path(rd)
    cfg = json.load(open(rd / "config.json", encoding="utf-8"))
    man = json.load(open(rd / "manifest.json", encoding="utf-8"))
    insts = {r["id"]: r for r in man["instances"]}
    ids = sorted(insts, key=lambda i: (insts[i]["N"], insts[i]["L"], i))
    times = cfg["annealing_times_us"]
    A, checks = load(rd, cfg, insts)
    R = dict(run_dir_name=rd.name, times=times, checks={k: dict(v) for k, v in checks.items()})

    # Annealing-Zeit pro Encoding
    sel = {}
    for enc in ("cell", "edge"):
        D = A[f"qa_{enc}"]
        med = {t: median([D[t][i]["tts_qpu"] for i in ids]) for t in times}
        rule = min(times, key=lambda t: (med[t], t))
        if qa_time is not None and qa_time not in times:
            raise SystemExit(f"--qa-time={qa_time} ist keine gemessene Zeit {times}")
        chosen = qa_time if qa_time is not None else rule
        common = [i for i in ids if all(finite(D[t][i]["tts_qpu"]) for t in times)]
        sel[enc] = dict(
            chosen=chosen, rule_choice=rule, fixed=qa_time is not None,
            tie=sum(med[t] == med[rule] for t in times) > 1,
            median_tts={str(t): med[t] for t in times},
            inst_gt0={str(t): sum(D[t][i]["p_gs"] > 0 for i in ids) for t in times},
            common_n=len(common),
            geomean_common={str(t): (float(10 ** np.mean([math.log10(D[t][i]["tts_qpu"]) for i in common]))
                                     if common else None) for t in times})
    R["anneal_selection"] = sel
    Q = {"sa_cell": A["sa_cell"][None], "sa_edge": A["sa_edge"][None],
         "qa_cell": A["qa_cell"][sel["cell"]["chosen"]], "qa_edge": A["qa_edge"][sel["edge"]["chosen"]]}
    R["overview"] = {arm: overview(D, ids) for arm, D in Q.items()}
    R["overview_all_times"] = {f"{arm}@{t}": overview(A[arm][t], ids)
                               for arm in ("qa_cell", "qa_edge") for t in times}

    # RQ1
    both_emb = [i for i in ids if all(insts[i]["embedding"][e]["embeddable"] for e in ("cell", "edge"))]
    qs = lambda i, e, k: insts[i]["qubo"][e]["after_preprocessing"][k]  # noqa: E731
    es = lambda i, e, k: insts[i]["embedding"][e][k]  # noqa: E731
    structure = {k: wilcoxon([qs(i, "cell", k) for i in ids], [qs(i, "edge", k) for i in ids])
                 for k in ("variables", "aux", "quadratic_terms", "coef_max_abs")}
    structure.update({k: wilcoxon([es(i, "cell", k) for i in both_emb], [es(i, "edge", k) for i in both_emb])
                      for k in ("physical_qubits", "max_chain_length", "mean_chain_length")})
    rq1 = dict(structure=structure,
               qa=paired(Q["qa_cell"], Q["qa_edge"], ids),
               qa_both_embeddable=paired(Q["qa_cell"], Q["qa_edge"], both_emb),
               sa=paired(Q["sa_cell"], Q["sa_edge"], ids))
    fin4 = [i for i in ids if finite(*(Q[a][i]["tts_qpu"] for a in Q))]
    rq1["interaction"] = dict(
        delta_p_gs=wilcoxon([Q["qa_edge"][i]["p_gs"] - Q["qa_cell"][i]["p_gs"] for i in ids],
                            [Q["sa_edge"][i]["p_gs"] - Q["sa_cell"][i]["p_gs"] for i in ids]),
        log10_tts_ratio=wilcoxon(
            [math.log10(Q["qa_cell"][i]["tts_qpu"] / Q["qa_edge"][i]["tts_qpu"]) for i in fin4],
            [math.log10(Q["sa_cell"][i]["tts_qpu"] / Q["sa_edge"][i]["tts_qpu"]) for i in fin4]))
    fam = {f"structure_{k}": v for k, v in structure.items()}
    for grp in ("qa", "sa"):
        for k, v in rq1[grp].items():
            if isinstance(v, dict) and "p" in v:
                fam[f"{grp}_{k}"] = v
    fam.update({f"interaction_{k}": v for k, v in rq1["interaction"].items()})
    holm(fam)
    rq1["equal_time"] = {str(t): paired(A["qa_cell"][t], A["qa_edge"][t], ids) for t in times}
    R["rq1"] = rq1

    # RQ2
    rq2, fam = {}, {}
    for enc in ("cell", "edge"):
        DS, DQ = Q[f"sa_{enc}"], Q[f"qa_{enc}"]
        pr = paired(DS, DQ, ids)
        both = [i for i in ids if finite(DS[i]["tts_qpu"], DQ[i]["tts_qpu"])]
        gap = dict(tts=spearman([insts[i]["L"] for i in both],
                                [math.log10(DQ[i]["tts_qpu"]) - math.log10(DS[i]["tts_qpu"]) for i in both]),
                   p_gs=spearman([insts[i]["L"] for i in ids], [DS[i]["p_gs"] - DQ[i]["p_gs"] for i in ids]))
        rq2[enc] = dict(paired=pr, gap_vs_L=gap)
        fam.update({f"{enc}_{k}": v for k, v in pr.items() if isinstance(v, dict) and "p" in v})
        fam.update({f"{enc}_gap_{k}": v for k, v in gap.items()})
    holm(fam)
    rq2["all_times"] = {f"{enc}@{t}": wilcoxon([Q[f"sa_{enc}"][i]["p_gs"] for i in ids],
                                               [A[f"qa_{enc}"][t][i]["p_gs"] for i in ids])
                        for enc in ("cell", "edge") for t in times}
    R["rq2"] = rq2

    # RQ3
    R["rq3"] = {enc: rq3_for(Q[f"qa_{enc}"], ids, insts, enc) for enc in ("cell", "edge")}
    holm({f"{enc}_{n}": p["spearman_success"] for enc in ("cell", "edge")
          for n, p in R["rq3"][enc]["predictors"].items()})

    # Strata
    bounds = man["strata"]
    lab = lambda s: f"L ∈ [{bounds[s][0]}, {bounds[s][1] if bounds[s][1] is not None else '∞'})"  # noqa: E731
    R["by_stratum"] = strata_table(Q, ids, insts, lambda r: lab(r["stratum"]))
    R["by_grid"] = strata_table(Q, ids, insts, lambda r: f"{r['width']}x{r['height']}")
    R["by_grid"].sort(key=lambda r: (int(r["group"].split("x")[0]) * int(r["group"].split("x")[1]), r["group"]))

    # Sekundaer
    sec = {}
    for arm, D in Q.items():
        ar = [D[i]["arpd"] for i in ids if D[i]["arpd"] is not None]
        cb = [D[i]["cbf"] for i in ids if D[i]["cbf"] is not None]
        viol = Counter()
        for i in ids:
            viol.update(D[i]["failed_violations"])
        sec[arm] = dict(arpd_mean=float(np.mean(ar)), arpd_std=float(np.std(ar, ddof=1)),
                        cbf_mean=float(np.mean(cb)) if cb else None, failed_violations=dict(viol))
    R["secondary"] = sec
    R["per_instance"] = {i: {arm: {k: v for k, v in Q[arm][i].items() if k != "failed_violations"}
                             for arm in Q} for i in ids}

    out = rd / "analysis"
    out.mkdir(exist_ok=True)
    (out / "analysis.json").write_text(json.dumps(clean(R), indent=1, ensure_ascii=False), encoding="utf-8")
    (out / "report.md").write_text(report(R), encoding="utf-8")
    print(f"geschrieben: {out / 'report.md'}")


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--qa-time=")]
    qt = next((int(a.split("=", 1)[1]) for a in sys.argv[1:] if a.startswith("--qa-time=")), None)
    main(args[0], qa_time=qt)

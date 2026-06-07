"""Penalty-Tuning fuer qa_tuning_cell (cell-Encoding) - rein klassisch, 0 QPU.

Zwei Stufen (Funktionen), beide mit Simulated Annealing + exaktem theo_min:

  F1  lucas_lower_bound(...)
      Leitet die Lucas-Untergrenzen der Strafgewichte ANALYTISCH her
      (A > 2B, M > 4B) und VERIFIZIERT sie empirisch per SA: bei der
      kleinsten regelkonformen Skala ist der Grundzustand die gueltige
      Loesung; eine Gegenprobe UNTERHALB der Grenze (A = 2B) bricht das.

  F2  tune_penalty_ratio(...)
      Testet regelkonforme VERHAELTNISSE ueber der Untergrenze und waehlt
      das mit dem groessten RELATIVEN Energie-Gap (in %, skaleninvariant):
        gap_rel = (E_beste_ungueltige - theo_min) / |theo_min|
      gemittelt ueber n_instances haerte-sortierte Instanzen. Groesser =
      der Annealer verwechselt gueltige/ungueltige Becken seltener.
      Schreibt best_penalty.json (von run.py als Penalty-Quelle gelesen).

Warum klassisch reicht: Der RELATIVE Gap ist eine Eigenschaft der QUBO-
Energielandschaft (= Verhaeltnis), unabhaengig von der Hardware. SA ist bei
fester Energielandschaft korrekt; die ABSOLUTE Skala (Hardware-Aufloesung)
ist von SA NICHT bewertbar (skaleninvariant) und wird daher bewusst klein
gehalten (B=1) - die Doku zeigt: kleine Absolutskala ist auf der QPU am besten.

F3 (cs/anneal-Tuning, QPU) ist run.py und liest best_penalty.json.
run_all.py fuehrt F1 -> F2 -> F3 nacheinander aus.

Aufruf:
  python tune_penalties.py [--n_instances=10] [--sa_reads=2000]
                           [--sa_sweeps=2000] [--no-filter]
"""
import sys
import json
import statistics
from datetime import datetime, date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent.parent
SRC = ROOT / "src"
sys.path.insert(0, str(SRC / "sa"))
sys.path.insert(0, str(SRC / "sat"))
sys.path.insert(0, str(SRC / "heuristics"))
sys.path.insert(0, str(SRC))
sys.path.insert(0, str(ROOT / "experiments" / "analyses" / "solution_verifier"))

import dimod  # noqa: E402
from dwave.samplers import SimulatedAnnealingSampler  # noqa: E402

from sa_solver_easy import load_instance  # noqa: E402
from sa_solver import find_cycles  # noqa: E402
from qubo import (  # noqa: E402
    build_bqm_fixed, build_qubo, reconstruct, theoretical_min_energy,
    reference_solution, qubo_cell)
from solution_verifier import verify  # noqa: E402
from preprocessing import (  # noqa: E402
    endpoint_color_filter, manhattan_distance_filter,
    degree_consistency_filter, filter_stats)
from experiment_utils import parse_cli  # noqa: E402

ENCODING = "cell"
GS_EPS = 0.5
OUT_FILE = Path(__file__).resolve().parent / "best_penalty.json"

# F2-Kandidaten: regelkonforme VERHAELTNISSE (B=1 fix = kleinste Skala).
# Alle erfuellen A > 2B und M > 4B strikt. Minimal gehalten: A variiert die
# Coverage-Dominanz, M die Rosenberg-Staerke.
RATIO_CANDIDATES = [
    (3.0, 1.0, 5.0),   # Untergrenze (knapp ueber A>2B, M>4B)
    (3.0, 1.0, 7.0),   # mehr Rosenberg-Puffer
    (4.0, 1.0, 5.0),   # mehr Coverage-Dominanz
    (4.0, 1.0, 7.0),
    (5.0, 1.0, 9.0),   # beides deutlich ueber der Grenze
]


# ---------------------------------------------------------------------------
# Gemeinsame Helfer
# ---------------------------------------------------------------------------

def _filtered(inst, use_filter):
    if not use_filter:
        return None
    allowed = endpoint_color_filter(inst)
    allowed = manhattan_distance_filter(inst, allowed)
    allowed = degree_consistency_filter(inst, allowed)
    return allowed


def discover_solvable(use_filter, n):
    """Alle data/<WxH>/normal/v*.py finden, nach Haerte (Flaeche, dann BQM-
    Variablen) aufsteigend sortieren, die ersten n SAT-loesbaren nehmen.
    'Haerte von klein an' = kleine Gitter/QUBOs zuerst (SA-relevante Groesse)."""
    # 1) leichte Metadaten sammeln + nach Haerte (Flaeche, BQM-Vars) sortieren
    #    OHNE die teure SAT/SA-Referenz (die kommt erst lazy fuer die Top-n).
    cands = []
    for p in sorted((ROOT / "data").glob("*/normal/v*.py")):
        size = p.parent.parent.name
        try:
            w, h = (int(t) for t in size.split("x"))
        except ValueError:
            continue
        inst = load_instance(str(p))
        allowed = _filtered(inst, use_filter)
        try:
            bqm = build_bqm_fixed(inst, encoding=ENCODING, A=3, B=1, M=5,
                                  allowed=allowed)
        except Exception:
            continue
        cands.append({
            "name": f"{size}_{p.stem}", "path": str(p), "inst": inst,
            "allowed": allowed, "area": w * h, "nvars": len(bqm.variables),
            "num_colors": inst.NUM_COLORS,
        })
    cands.sort(key=lambda c: (c["area"], c["nvars"]))
    # 2) lazy von klein nach gross: nur so lange Referenzen berechnen, bis n
    #    SAT-loesbare beisammen sind.
    out = []
    for c in cands:
        ref = reference_solution(c["inst"])
        if ref is None:
            continue
        c["ref_sol"] = ref
        out.append(c)
        if len(out) >= n:
            break
    return out


def _sa_sample_energies(inst, allowed, A, B, M, sa_reads, sa_sweeps, seed=42):
    """SA auf dem (Endpunkt-fixierten) cell-QUBO. Gibt (energies, occ, ss-
    samples, var_order) zurueck."""
    Q, _ = build_qubo(inst, encoding=ENCODING, A=A, B=B, M=M, allowed=allowed)
    bqm = dimod.BinaryQuadraticModel.from_qubo(Q)
    qubo_cell.fix_endpoints_cell(bqm, inst)
    ss = SimulatedAnnealingSampler().sample(
        bqm, num_reads=sa_reads, num_sweeps=sa_sweeps, seed=seed)
    return ss


def _coupling_range(bqm):
    """Groesster Absolutbetrag aller QUBO-Koeffizienten (linear + quadratisch).
    Das ist die Groesse, die die QPU auf 1 normalisiert -> Bezugsgroesse fuer
    den hardware-relevanten (ICE-relevanten) normierten Gap."""
    vals = [abs(bqm.get_linear(v)) for v in bqm.variables]
    vals += [abs(w) for w in bqm.quadratic.values()]
    return max(vals) if vals else 1.0


def _relative_gap(ctx, A, B, M, sa_reads, sa_sweeps):
    """Normierter Energie-Gap zwischen gueltigem Grundzustand und niedrigster
    UNGUELTIGER Beinahe-Loesung:
        gap_norm = (E_invalid_min - theo_min) / coupling_range
    coupling_range = max|QUBO-Koeffizient| = die Groesse, die die QPU auf 1
    normalisiert. gap_norm ist also der Gap NACH Hardware-Normalisierung und
    damit direkt ICE-relevant (liegt er unter ~0.02, kann die QPU gueltig/
    ungueltig nicht mehr trennen). Skaleninvariant (Skala k kuerzt sich raus),
    unterscheidet aber Verhaeltnisse korrekt. theo_min exakt aus SAT-Referenz."""
    inst, allowed, ref = ctx["inst"], ctx["allowed"], ctx["ref_sol"]
    bqm_fixed = build_bqm_fixed(inst, encoding=ENCODING, A=A, B=B, M=M,
                                allowed=allowed)
    theo_min = theoretical_min_energy(bqm_fixed, inst, ENCODING, ref, allowed)
    crange = _coupling_range(bqm_fixed)
    ss = _sa_sample_energies(inst, allowed, A, B, M, sa_reads, sa_sweeps)
    energies = [float(e) for e in ss.record.energy]
    occ = [int(n) for n in ss.record.num_occurrences]
    samples = ss.record.sample
    var_order = list(ss.variables)
    best_valid_e = None
    best_invalid_e = None
    valid_reads = 0
    seen = {}
    for i, e in enumerate(energies):
        key = round(e, 6)
        if key not in seen:
            smp = {var_order[j]: int(samples[i][j]) for j in range(len(var_order))}
            sol = reconstruct(inst, smp, encoding=ENCODING, allowed=allowed)
            ok = (len(verify(inst, sol)) == 0 and len(find_cycles(inst, sol)) == 0)
            seen[key] = ok
            if ok and (best_valid_e is None or e < best_valid_e):
                best_valid_e = e
            if (not ok) and (best_invalid_e is None or e < best_invalid_e):
                best_invalid_e = e
        if seen[key]:
            valid_reads += occ[i]
    sa_best = min(energies)
    hit_ground = sa_best <= theo_min + GS_EPS
    if best_invalid_e is not None and crange > 0:
        gap_rel = (best_invalid_e - theo_min) / crange
    else:
        gap_rel = None  # keine ungueltige Beinahe-Loesung gesampelt
    return {
        "theo_min": theo_min, "sa_best_energy": sa_best,
        "hit_ground": bool(hit_ground),
        "sa_success_rate": valid_reads / sum(occ) if occ else 0.0,
        "best_invalid_energy": best_invalid_e, "coupling_range": crange,
        "gap_rel": gap_rel,
    }


# ---------------------------------------------------------------------------
# F1: Lucas-Untergrenze
# ---------------------------------------------------------------------------

def lucas_lower_bound(ctx_list, sa_reads, sa_sweeps):
    """Analytische Lucas-Untergrenzen + empirische SA-Verifikation.

    Cell-Encoding (B = Grad-Einheit):
      - A > 2B : H_cover muss H_deg dominieren. Ein Knoten koennte sonst durch
        Weglassen/Doppeln einer Farbe Degree-Energie sparen; A>2B macht jede
        Coverage-Verletzung teurer als der maximale Degree-Gewinn (2B).
      - M > 4B : Rosenberg-Quadratisierung der kubischen Degree-Terme bleibt
        nur fuer M>4B exakt (sonst lohnt ein Aux-Bruch).
    Kleinste ganzzahlige regelkonforme Basis (B=1): A_min=3, M_min=5.
    """
    B = 1.0
    A_min = 2.0 * B + 1.0   # kleinste ganzzahlige > 2B
    M_min = 4.0 * B + 1.0   # kleinste ganzzahlige > 4B
    print(f"\n[F1] Lucas-Untergrenze (analytisch): B={B:.0f} -> "
          f"A_min={A_min:.0f} (>2B), M_min={M_min:.0f} (>4B)")
    print(f"     Verifiziere per SA ueber {len(ctx_list)} Instanzen "
          f"({sa_reads} reads x {sa_sweeps} sweeps)...")

    verified, ok_count = [], 0
    for c in ctx_list:
        r = _relative_gap(c, A_min, B, M_min, sa_reads, sa_sweeps)
        good = r["hit_ground"] and r["sa_success_rate"] > 0
        ok_count += 1 if good else 0
        gap_pct = None if r["gap_rel"] is None else round(r["gap_rel"] * 100, 1)
        verified.append({"instance": c["name"], "hit_ground": r["hit_ground"],
                         "sa_success_rate": round(r["sa_success_rate"], 3),
                         "gap_rel_pct": gap_pct})
        gap_str = "n/a" if gap_pct is None else f"{gap_pct:.1f}%"
        print(f"     {c['name']:<14} hit_ground={r['hit_ground']!s:<5} "
              f"SA-Erfolg={r['sa_success_rate']*100:5.1f}%  gap={gap_str}")

    # Gegenprobe UNTERHALB der Grenze: A=B (klar A<2B). Vergleich des relativen
    # Gaps mit der Untergrenze (A=3B). Bricht die Coverage-Dominanz, sollte der
    # Gap schrumpfen oder der Grundzustand ungueltig werden. Gemittelt ueber alle
    # Instanzen (mit Preprocessing-Filter kann der Effekt gedaempft sein, da der
    # Filter Coverage strukturell teilweise erzwingt - das ist selbst ein
    # Ergebnis und wird ehrlich berichtet).
    cp_at, cp_below, cp_ground = [], [], 0
    for c in ctx_list:
        rc = _relative_gap(c, B, B, M_min, sa_reads, sa_sweeps)  # A=B < 2B
        if rc["gap_rel"] is not None:
            cp_below.append(rc["gap_rel"])
        cp_ground += 1 if rc["hit_ground"] else 0
    bound_gap = statistics.mean(
        [v["gap_rel_pct"] for v in verified if v["gap_rel_pct"] is not None]) \
        if any(v["gap_rel_pct"] is not None for v in verified) else None
    below_gap = statistics.mean(cp_below) * 100 if cp_below else None
    print(f"     Gegenprobe A=B (<2B, Grenze verletzt): "
          f"mean_gap={('n/a' if below_gap is None else f'{below_gap:.1f}%')} "
          f"vs Untergrenze {('n/a' if bound_gap is None else f'{bound_gap:.1f}%')}, "
          f"hit_ground {cp_ground}/{len(ctx_list)}")

    return {
        "A_min": A_min, "B": B, "M_min": M_min,
        "rule": "A > 2B and M > 4B (Lucas-Untergrenzen, cell-Encoding)",
        "verified_instances": verified,
        "n_ok": ok_count, "n_total": len(ctx_list),
        "counterproof_A_below_2B": {
            "config": "A=B (< 2B, verletzt Untergrenze)",
            "mean_gap_rel_pct": (round(below_gap, 2) if below_gap is not None
                                 else None),
            "bound_mean_gap_rel_pct": (round(bound_gap, 2) if bound_gap is not None
                                       else None),
            "n_hit_ground": cp_ground, "n_total": len(ctx_list)},
    }


# ---------------------------------------------------------------------------
# F2: Verhaeltnis-Tuning (groesster relativer Gap)
# ---------------------------------------------------------------------------

def tune_penalty_ratio(ctx_list, lower_bound, sa_reads, sa_sweeps):
    """Waehlt unter den regelkonformen Kandidaten das Verhaeltnis mit dem
    groessten mittleren RELATIVEN Gap (%) ueber die Instanzen."""
    print(f"\n[F2] Verhaeltnis-Tuning ueber {len(ctx_list)} Instanzen "
          f"(normierter Gap = Gap/Coupling-Range in %, ICE-relevant)")
    results = []
    for (A, B, M) in RATIO_CANDIDATES:
        assert A > 2 * B and M > 4 * B, f"({A},{B},{M}) verletzt A>2B/M>4B"
        gaps, srs, ground = [], [], 0
        for c in ctx_list:
            r = _relative_gap(c, A, B, M, sa_reads, sa_sweeps)
            if r["gap_rel"] is not None:
                gaps.append(r["gap_rel"])
            srs.append(r["sa_success_rate"])
            ground += 1 if r["hit_ground"] else 0
        mean_gap = statistics.mean(gaps) if gaps else 0.0
        mean_sr = statistics.mean(srs) if srs else 0.0
        results.append({"A": A, "B": B, "M": M,
                        "mean_gap_rel_pct": round(mean_gap * 100, 2),
                        "mean_sa_success": round(mean_sr, 3),
                        "n_hit_ground": ground, "n_total": len(ctx_list)})
        print(f"     A={A:.0f} B={B:.0f} M={M:.0f}: "
              f"mean_gap={mean_gap*100:5.2f}%  "
              f"SA-Erfolg={mean_sr*100:5.1f}%  ground={ground}/{len(ctx_list)}")
    # Bestes Verhaeltnis = groesster mittlerer relativer Gap.
    best = max(results, key=lambda r: r["mean_gap_rel_pct"])
    print(f"\n[F2] Bestes Verhaeltnis: A={best['A']:.0f} B={best['B']:.0f} "
          f"M={best['M']:.0f} (mean_gap={best['mean_gap_rel_pct']}%)")
    return best, results


# ---------------------------------------------------------------------------
# main: F1 -> F2 -> best_penalty.json
# ---------------------------------------------------------------------------

def main():
    use_filter, overrides, _ = parse_cli(sys.argv[1:])
    n_instances = int(overrides.get("n_instances", 10))
    sa_reads = int(overrides.get("sa_reads", 2000))
    sa_sweeps = int(overrides.get("sa_sweeps", 2000))

    print("=" * 70)
    print("PENALTY-TUNING (klassisch / SA, 0 QPU) - cell-Encoding")
    print("=" * 70)
    print(f"Instanzen: {n_instances} (Haerte aufsteigend), Filter="
          f"{'an' if use_filter else 'aus'}, SA {sa_reads}x{sa_sweeps}")

    ctx_list = discover_solvable(use_filter, n_instances)
    if not ctx_list:
        print("[X] Keine loesbaren Instanzen gefunden.")
        sys.exit(1)
    print("Gewaehlte Instanzen (klein -> gross): "
          f"{[c['name'] for c in ctx_list]}")

    lb = lucas_lower_bound(ctx_list, sa_reads, sa_sweeps)
    best, ratio_results = tune_penalty_ratio(ctx_list, lb, sa_reads, sa_sweeps)

    out = {
        "metadata": {
            "experiment": "qa_tuning_cell / penalty stage (F1+F2)",
            "date": str(date.today()),
            "timestamp": datetime.now().isoformat(timespec="seconds"),
            "encoding": ENCODING, "method": "classical SA, 0 QPU",
            "objective": "max mean NORMALIZED energy gap (Gap/coupling_range, "
                         "ICE-relevant) over instances",
            "instances": [c["name"] for c in ctx_list],
            "filter_used": use_filter,
            "sa_reads": sa_reads, "sa_sweeps": sa_sweeps,
        },
        "best_penalty": {"A": best["A"], "B": best["B"], "M": best["M"]},
        "lucas_lower_bound": lb,
        "ratio_scan": ratio_results,
    }
    OUT_FILE.write_text(json.dumps(out, indent=2), encoding="utf-8")
    print(f"\nGeschrieben: {OUT_FILE}")
    print(f"  -> run.py nutzt diese Penalty automatisch (A={best['A']:.0f} "
          f"B={best['B']:.0f} M={best['M']:.0f}).")


if __name__ == "__main__":
    main()

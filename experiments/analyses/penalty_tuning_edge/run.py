"""Penalty-Tuning (edge-Encoding) - rein klassisch, 0 QPU. Eigenstaendiges
Experiment (frueher qa_tuning_edge/tune_penalties.py).

GRID-SWEEP mit Simulated Annealing. Edge-Pendant zu penalty_tuning_cell.

UNTERSCHIED zur Cell-Variante: das Edge-Encoding hat KEIN M (keinen
Rosenberg-Term). H_deg (A) + H_col (B), beide nicht-negativ und =0 genau an
einer gueltigen Loesung -> die gueltige Loesung ist fuer JEDE A,B>0 der
Grundzustand. Es gibt also keine Untergrenze; nur das VERHAELTNIS A:B formt die
Energielandschaft (Gap zur naechsten ungueltigen Beinahe-Loesung).

Die ermittelte Penalty gilt encoding-weit fuer BEIDE Solver (QA und SA) - das
Penalty-Tuning ist klassisch und solver-unabhaengig.

Raster (M entfaellt):
  A in {0.5, 1, 2, 3, 4, 6, 8, 12}
  B in {1, 2, 4}
  -> 8 x 3 = 24 Kombinationen.

Pro (A,B) und Instanz wird per SA gemessen:
  - hit_ground: findet SA eine ECHT GUELTIGE Loesung auf theo_min-Niveau?
  - gap_rel = (E_beste_ungueltige - theo_min) / coupling_range  (skaleninvariant).
  - sa_success_rate: Anteil gueltiger reads.

AUSWAHL:
  1. nur Combos mit hit_ground=True auf ALLEN Instanzen,
  2. darunter der mit dem groessten mittleren normierten Gap.

Outputs (results/penalty_tuning_edge/<timestamp>/):
  - summary.json       (Metadaten, Grid-Tabelle, best_penalty)
  - best_penalty.json  (kompakte best_penalty, M=0 - von qa_tuning/sa_tuning/
                        cell_vs_edge automatisch als NEUESTER Lauf gelesen)

Aufruf:
  python run.py [--sa_reads=1000] [--sa_sweeps=1000] [--no-filter]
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
    reference_solution, qubo_edge)
from solution_verifier import verify  # noqa: E402
from preprocessing import (  # noqa: E402
    endpoint_color_filter, manhattan_distance_filter,
    degree_consistency_filter)
from experiment_utils import parse_cli  # noqa: E402

ENCODING = "edge"
GS_EPS = 0.5

# Festes Penalty-Raster (Grid-Sweep). Edge hat KEIN M (kein Rosenberg).
A_GRID = [0.5, 1.0, 2.0, 3.0, 4.0, 6.0, 8.0, 12.0]
B_GRID = [1.0, 2.0, 4.0]

# Penalty ist instanz-UNABHAENGIG -> wenige kleine Instanzen genuegen, gemittelt.
TUNE_INSTANCES = [
    ("4x4_v1", "data/4x4/normal/v1.py"),
    ("5x5_v1", "data/5x5/normal/v1.py"),
    ("6x6_v6", "data/6x6/normal/v6.py"),
]


def _filtered(inst, use_filter):
    if not use_filter:
        return None
    allowed = endpoint_color_filter(inst)
    allowed = manhattan_distance_filter(inst, allowed)
    allowed = degree_consistency_filter(inst, allowed)
    return allowed


def build_ctx_list(use_filter):
    out = []
    for name, rel in TUNE_INSTANCES:
        inst = load_instance(str(ROOT / rel))
        allowed = _filtered(inst, use_filter)
        ref = reference_solution(inst)
        if ref is None:
            print(f"[!] {name}: keine Referenzloesung - uebersprungen")
            continue
        out.append({"name": name, "inst": inst, "allowed": allowed,
                    "ref_sol": ref})
    return out


def _sa_sample(inst, allowed, A, B, sa_reads, sa_sweeps, seed=42):
    """SA auf dem Edge-QUBO (M=0)."""
    Q, _ = build_qubo(inst, encoding=ENCODING, A=A, B=B, M=0, allowed=allowed)
    bqm = dimod.BinaryQuadraticModel.from_qubo(Q)
    qubo_edge.fix_endpoints_edge(bqm, inst)   # no-op (API-Symmetrie zu Cell)
    return SimulatedAnnealingSampler().sample(
        bqm, num_reads=sa_reads, num_sweeps=sa_sweeps, seed=seed)


def _coupling_range(bqm):
    vals = [abs(bqm.get_linear(v)) for v in bqm.variables]
    vals += [abs(w) for w in bqm.quadratic.values()]
    return max(vals) if vals else 1.0


def measure(ctx, A, B, sa_reads, sa_sweeps):
    """Eine (A,B)-Kombination auf EINER Instanz per SA messen (Edge, M=0)."""
    inst, allowed, ref = ctx["inst"], ctx["allowed"], ctx["ref_sol"]
    bqm_fixed = build_bqm_fixed(inst, encoding=ENCODING, A=A, B=B, M=0,
                                allowed=allowed)
    theo_min = theoretical_min_energy(bqm_fixed, inst, ENCODING, ref, allowed)
    crange = _coupling_range(bqm_fixed)
    ss = _sa_sample(inst, allowed, A, B, sa_reads, sa_sweeps)
    energies = [float(e) for e in ss.record.energy]
    occ = [int(n) for n in ss.record.num_occurrences]
    samples = ss.record.sample
    var_order = list(ss.variables)
    best_valid_e = best_invalid_e = None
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
    hit_ground = (best_valid_e is not None
                  and best_valid_e <= theo_min + GS_EPS)
    gap_rel = ((best_invalid_e - theo_min) / crange
               if (best_invalid_e is not None and crange > 0) else None)
    return {
        "hit_ground": bool(hit_ground),
        "sa_success_rate": valid_reads / sum(occ) if occ else 0.0,
        "gap_rel": gap_rel, "theo_min": theo_min, "coupling_range": crange,
    }


def grid_sweep(ctx_list, sa_reads, sa_sweeps):
    """Sweept das (A,B)-Raster (M=0), mittelt ueber die Instanzen, waehlt den
    besten Combo (hit_ground auf ALLEN -> groesster mittlerer Gap)."""
    n = len(ctx_list)
    print(f"\nGrid-Sweep: {len(A_GRID)}x{len(B_GRID)} = "
          f"{len(A_GRID)*len(B_GRID)} Combos x {n} Instanzen "
          f"(SA {sa_reads}x{sa_sweeps}); Edge hat kein M")
    print(f"{'A':>4} {'B':>4} | {'hit_ground':>10} {'mean_gap%':>9} "
          f"{'SA-Erfolg%':>10} {'A:B':>6}")
    print("-" * 54)
    results = []
    for A in A_GRID:
        for B in B_GRID:
            gaps, srs, n_hit = [], [], 0
            per_inst = {}
            for c in ctx_list:
                r = measure(c, A, B, sa_reads, sa_sweeps)
                if r["gap_rel"] is not None:
                    gaps.append(r["gap_rel"])
                srs.append(r["sa_success_rate"])
                n_hit += 1 if r["hit_ground"] else 0
                per_inst[c["name"]] = {
                    "gap_rel_pct": (round(r["gap_rel"] * 100, 2)
                                    if r["gap_rel"] is not None else None),
                    "hit_ground": r["hit_ground"],
                    "sa_success": round(r["sa_success_rate"], 3)}
            mean_gap = statistics.mean(gaps) if gaps else None
            mean_sr = statistics.mean(srs) if srs else 0.0
            valid = (n_hit == n)
            rec = {"A": A, "B": B, "M": 0.0, "n_hit_ground": n_hit,
                   "n_total": n, "valid_all": valid,
                   "mean_gap_rel_pct": (round(mean_gap * 100, 2)
                                        if mean_gap is not None else None),
                   "mean_sa_success": round(mean_sr, 3),
                   "per_instance": per_inst}
            results.append(rec)
            gap_str = ("n/a" if rec["mean_gap_rel_pct"] is None
                       else f"{rec['mean_gap_rel_pct']:.2f}")
            print(f"{A:>4.1f} {B:>4.1f} | {n_hit:>4}/{n:<5} "
                  f"{gap_str:>9} {mean_sr*100:>9.1f}% {A/B:>6.2f}", flush=True)
    valid = [r for r in results
             if r["valid_all"] and r["mean_gap_rel_pct"] is not None]
    if valid:
        best = max(valid, key=lambda r: r["mean_gap_rel_pct"])
    else:
        print("\n[!] KEIN Combo war auf allen Instanzen gueltig - Fallback: "
              "max(n_hit_ground), dann max Gap.")
        best = max(results, key=lambda r: (r["n_hit_ground"],
                                           r["mean_gap_rel_pct"] or -1))
    print(f"\n[BEST] A={best['A']:.1f} B={best['B']:.0f} (M=0)  "
          f"(gueltig {best['n_hit_ground']}/{best['n_total']}, "
          f"mean_gap={best['mean_gap_rel_pct']}%)")
    # Per-Instanz-Bestaetigung der Instanz-Unabhaengigkeit.
    print("\n[Per-Instanz] individuell bester Combo vs. globaler Gewinner:")
    for c in ctx_list:
        nm = c["name"]
        cand = [r for r in results if r["per_instance"][nm]["hit_ground"]
                and r["per_instance"][nm]["gap_rel_pct"] is not None]
        if not cand:
            print(f"    {nm:<8} kein gueltiger Combo")
            continue
        top = max(cand, key=lambda r: r["per_instance"][nm]["gap_rel_pct"])
        tg = top["per_instance"][nm]["gap_rel_pct"]
        wg = best["per_instance"][nm]["gap_rel_pct"]
        print(f"    {nm:<8} best: A={top['A']:.1f}/B={top['B']:.0f}"
              f" (gap={tg}%)  |  globaler Gewinner hier: gap={wg}%")
    return best, results


def main():
    use_filter, overrides, _ = parse_cli(sys.argv[1:])
    sa_reads = int(overrides.get("sa_reads", 1000))
    sa_sweeps = int(overrides.get("sa_sweeps", 1000))

    print("=" * 70)
    print("PENALTY-TUNING (klassisch / SA Grid-Sweep, 0 QPU) - edge-Encoding")
    print("=" * 70)
    print(f"Filter={'an' if use_filter else 'aus'}, SA {sa_reads}x{sa_sweeps}")

    ctx_list = build_ctx_list(use_filter)
    if not ctx_list:
        print("[X] Keine loesbaren Instanzen gefunden.")
        sys.exit(1)
    print(f"Instanzen: {[c['name'] for c in ctx_list]}")

    best, results = grid_sweep(ctx_list, sa_reads, sa_sweeps)

    ts = datetime.now().isoformat(timespec="seconds")
    out = {
        "metadata": {
            "experiment": "penalty_tuning_edge (SA grid-sweep)",
            "date": str(date.today()),
            "timestamp": ts,
            "encoding": ENCODING, "method": "classical SA grid-sweep, 0 QPU",
            "selection": "hit_ground auf allen Instanzen -> groesster mittlerer "
                         "normierter Gap (Gap/coupling_range)",
            "grid": {"A": A_GRID, "B": B_GRID, "M": [0.0]},
            "instances": [c["name"] for c in ctx_list],
            "filter_used": use_filter,
            "sa_reads": sa_reads, "sa_sweeps": sa_sweeps,
        },
        "best_penalty": {"A": best["A"], "B": best["B"], "M": 0.0},
        "grid_results": results,
    }
    # Ergebnis timestamped nach results/ (wie die anderen Experimente).
    run_dir = (ROOT / "results" / "penalty_tuning_edge" /
               datetime.now().strftime("%Y-%m-%d_%H-%M-%S"))
    run_dir.mkdir(parents=True, exist_ok=True)
    (run_dir / "summary.json").write_text(
        json.dumps(out, indent=2), encoding="utf-8")
    # Kompakte best_penalty.json - von qa_tuning/sa_tuning/cell_vs_edge als
    # NEUESTER penalty_tuning_edge-Lauf automatisch gelesen.
    (run_dir / "best_penalty.json").write_text(json.dumps({
        "best_penalty": out["best_penalty"],
        "encoding": ENCODING, "timestamp": ts,
        "source_experiment": "penalty_tuning_edge",
    }, indent=2), encoding="utf-8")
    print(f"\nGeschrieben: {run_dir}")
    print(f"  -> qa_tuning/sa_tuning nutzen diese Penalty automatisch "
          f"(A={best['A']:.1f} B={best['B']:.0f} M=0).")


if __name__ == "__main__":
    main()

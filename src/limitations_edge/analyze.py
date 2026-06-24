"""Auswertung fuer limitations_edge - 'Where is the wall?'.

Liest summary.json und bestimmt:
  - die 4 REKORD-Instanzen (jeweils das groesste noch GELOESTE bzw. embeddbare):
      1. groesstes Gitter (W x H / Zellen)         -> largest_grid_solved
      2. groesste max_chain                         -> largest_maxchain_solved
      3. meiste eingebettete phys. Qubits           -> most_qubits_solved
      4. groesste ueberhaupt EMBEDDBARE (bqm_vars)  -> largest_embeddable
  - je Rekord den 'geht-nicht-mehr'-NACHBARN (erste Instanz jenseits der Grenze):
      fuer 1-3 die kleinste NICHT-geloeste (embeddbar) jenseits des Rekordwerts,
      fuer 4 die kleinste NICHT-embeddbare (= die Wand selbst).
  - eine flache Tabelle aller Instanzen fuer die Plots (mit Wilson-/Bootstrap-CIs).

'Geloest' = success_rate >= --threshold (Default 0.5; 10%-Zufallstreffer zaehlen
nicht). Schreibt comparison.json + Tabelle.

Aufruf:  python analyze.py [run_dir] [--threshold=0.5]
"""
import sys
import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
RESULTS = ROOT / "results" / "limitations_edge"
DEFAULT_THRESHOLD = 0.5


def latest_run_dir():
    cands = [p for p in RESULTS.glob("*") if (p / "summary.json").exists()]
    return sorted(cands, key=lambda p: p.name)[-1] if cands else None


def _emb(blk, key):
    e = blk.get("embedding") or {}
    return e.get(key)


def rows_from_results(results):
    rows = []
    for name, blk in results.items():
        inst = blk["instance"]
        qa = blk.get("qa")
        agg = qa["aggregate"] if qa else None
        rows.append({
            "instance": name, "size": inst["size"], "area": inst["num_cells"],
            "width": inst["grid_width"], "height": inst["grid_height"],
            "num_colors": inst["num_colors"], "bqm_vars": blk.get("bqm_vars"),
            "embeddable": bool(blk.get("embeddable")),
            "sat_solvable": inst.get("sat_reference_found"),
            "max_chain": _emb(blk, "max_chain_length"),
            "phys_qubits": _emb(blk, "physical_qubits"),
            "mean_chain": _emb(blk, "mean_chain_length"),
            "success_rate": agg["success_rate"] if agg else None,
            "success_ci95": agg["success_rate_ci95_wilson"] if agg else None,
            "tts_99_qpu": agg["tts_99_to_solution_qpu_seconds"] if agg else None,
            "tts_99_qpu_ci95": agg.get("tts_99_qpu_ci95_boot") if agg else None,
            "tts_99_wall": agg["tts_99_to_solution_wall_seconds"] if agg else None,
            "tts_99_wall_ci95": agg.get("tts_99_wall_ci95_boot") if agg else None,
            "p_gs_read": agg["ground_state_probability_read_level"] if agg else None,
            "p_gs_read_ci95": agg.get(
                "ground_state_probability_read_level_ci95_boot") if agg else None,
            "energy_gap_to_min": agg["energy_gap_to_min"] if agg else None,
            "approx_ratio_best": agg["approximation_ratio_best"] if agg else None,
        })
    return rows


def _argmax(rows, key, where=lambda r: True):
    cand = [r for r in rows if where(r) and r.get(key) is not None]
    return max(cand, key=lambda r: r[key]) if cand else None


def _argmin(rows, key, where=lambda r: True):
    cand = [r for r in rows if where(r) and r.get(key) is not None]
    return min(cand, key=lambda r: r[key]) if cand else None


def analyze(run_dir, threshold=DEFAULT_THRESHOLD):
    summary = json.loads((run_dir / "summary.json").read_text(encoding="utf-8"))
    results = summary["results"]
    rows = rows_from_results(results)

    def solved(r):
        return r["success_rate"] is not None and r["success_rate"] >= threshold

    solved_rows = [r for r in rows if solved(r)]
    emb_rows = [r for r in rows if r["embeddable"]]
    # 'gescheitert' = embeddbar, SAT-loesbar, aber QA NICHT geloest (echter
    # QA-Limit-Punkt). Infeasible Instanzen sind KEIN QA-Versagen -> separat.
    failed_emb = [r for r in rows if r["embeddable"] and r["sat_solvable"]
                  and not solved(r)]
    infeasible = [r for r in rows if r["embeddable"] and not r["sat_solvable"]]
    not_emb = [r for r in rows if not r["embeddable"]]

    def light(r):  # kompakte Darstellung im JSON
        return None if r is None else {
            k: r[k] for k in ("instance", "size", "area", "num_colors",
                              "bqm_vars", "max_chain", "phys_qubits",
                              "success_rate", "success_ci95", "tts_99_qpu",
                              "tts_99_qpu_ci95", "embeddable")}

    # REKORDE
    rec_grid = _argmax(solved_rows, "area")
    rec_chain = _argmax(solved_rows, "max_chain")
    rec_qubits = _argmax(solved_rows, "phys_qubits")
    # 'groesste embeddbare' nur unter ECHTEN (SAT-loesbaren) Puzzles - eine
    # infeasible Instanz waere kein sinnvoller 'embeddbar-aber-zu-gross'-Beleg.
    rec_emb = _argmax(emb_rows, "bqm_vars", where=lambda r: r["sat_solvable"])

    # NACHBARN (erste Instanz jenseits der Grenze)
    # strikt GROESSER als der Rekord (>), nicht >= : ein Nachbar mit demselben
    # Wert wie der Rekord (Mischzone) wuerde die Wand-Linie auf den Rekord-Stern
    # legen und widerspruechlich wirken.
    nb_grid = _argmin(failed_emb, "area",
                      where=lambda r: rec_grid and r["area"] > rec_grid["area"]) \
        or _argmin(failed_emb, "area")
    nb_chain = _argmin(failed_emb, "max_chain",
                       where=lambda r: rec_chain and r["max_chain"]
                       and r["max_chain"] > rec_chain["max_chain"]) \
        or _argmin(failed_emb, "max_chain")
    nb_qubits = _argmin(failed_emb, "phys_qubits",
                        where=lambda r: rec_qubits and r["phys_qubits"]
                        and r["phys_qubits"] > rec_qubits["phys_qubits"]) \
        or _argmin(failed_emb, "phys_qubits")
    nb_emb = _argmin(not_emb, "bqm_vars")   # kleinste NICHT-embeddbare = die Wand

    out = {
        "run_dir": str(run_dir), "encoding": "edge", "threshold_solved": threshold,
        "n_instances": len(rows), "n_embeddable": len(emb_rows),
        "n_solved": len(solved_rows), "n_failed_embeddable": len(failed_emb),
        "n_infeasible_embeddable": len(infeasible),
        "n_not_embeddable": len(not_emb),
        "records": {
            "largest_grid_solved": {"record": light(rec_grid),
                                    "boundary_neighbor": light(nb_grid)},
            "largest_maxchain_solved": {"record": light(rec_chain),
                                        "boundary_neighbor": light(nb_chain)},
            "most_qubits_solved": {"record": light(rec_qubits),
                                   "boundary_neighbor": light(nb_qubits)},
            "largest_embeddable": {"record": light(rec_emb),
                                   "boundary_neighbor": light(nb_emb)},
        },
        "table": rows,
    }
    (run_dir / "comparison.json").write_text(json.dumps(out, indent=2),
                                             encoding="utf-8")
    _print(out)
    return out


def _f(v):
    if v is None:
        return "n/a"
    if isinstance(v, float):
        if not math.isfinite(v):
            return "inf"
        return f"{v:.3g}"
    return str(v)


def _rec_line(label, blk):
    r, n = blk["record"], blk["boundary_neighbor"]
    rs = (f"{r['instance']} ({r['size']}, mc={_f(r['max_chain'])}, "
          f"q={_f(r['phys_qubits'])}, succ={_f(r['success_rate'])})"
          if r else "n/a")
    ns = (f"{n['instance']} ({n['size']}, mc={_f(n['max_chain'])}, "
          f"q={_f(n['phys_qubits'])}, succ={_f(n['success_rate'])}, "
          f"emb={n['embeddable']})" if n else "n/a")
    print(f"  {label:<26} REKORD: {rs}")
    print(f"  {'':<26} Wand:   {ns}")


def _print(out):
    print("=" * 80)
    print(f"limitations_edge - Where is the wall?  ({Path(out['run_dir']).name})")
    print("=" * 80)
    print(f"Instanzen: {out['n_instances']}  embeddbar: {out['n_embeddable']}  "
          f"geloest(>= {out['threshold_solved']}): {out['n_solved']}  "
          f"embeddbar-aber-chancenlos: {out['n_failed_embeddable']}  "
          f"nicht-embeddbar: {out['n_not_embeddable']}\n")
    recs = out["records"]
    _rec_line("Groesstes Gitter geloest", recs["largest_grid_solved"])
    _rec_line("Groesste max_chain geloest", recs["largest_maxchain_solved"])
    _rec_line("Meiste Qubits geloest", recs["most_qubits_solved"])
    _rec_line("Groesste embeddbar", recs["largest_embeddable"])
    print(f"\ncomparison.json: {Path(out['run_dir']) / 'comparison.json'}")


def main():
    args = [a for a in sys.argv[1:]]
    threshold = DEFAULT_THRESHOLD
    pos = []
    for a in args:
        if a.startswith("--threshold="):
            threshold = float(a.split("=", 1)[1])
        else:
            pos.append(a)
    run_dir = Path(pos[0]) if pos else latest_run_dir()
    if run_dir is None or not (run_dir / "summary.json").exists():
        print("[X] keine summary.json. Aufruf: python analyze.py [run_dir]")
        sys.exit(1)
    analyze(run_dir, threshold)


if __name__ == "__main__":
    main()

"""Phase `dataset` (Abschnitt 4): Manifest bauen, validieren, einfrieren.

Pro Instanz: Validierung (4.2), SAT-Machbarkeit, Eindeutigkeit der Loesung (4.3),
alle Haerte-Features (4.4) und QUBO-Groessen vor/nach dem Preprocessing.
Duplikate werden ueber alle Kategorien mit einer kanonischen Signatur gesucht
(Minimum ueber die 8 Gitter-Symmetrien, farbunabhaengig); ein Duplikat innerhalb
der ausgewaehlten Instanzen bricht ab.
"""
import time
from pathlib import Path

from .config import (ROOT, ENCODINGS, EXCLUDE, SELF_CREATED, L_STRATA,
                     SMOKE_INSTANCES, EXCLUDED_CATEGORIES)
from .io import sha256_file, now_iso
from .model import (instance_id, load_instance, solve_sat_quiet, preprocess,
                    Model, board_to_grid)

GAME_HEADER = "# Flow Free instance, transcribed from the Flow Free app"


def discover(smoke=False, instances=None):
    """Ausgewaehlte Instanzen (relative Pfade) + Liste der Ausschluesse."""
    excluded = []
    if instances:
        return list(instances), excluded
    if smoke:
        return list(SMOKE_INSTANCES), excluded
    rels = sorted(str(p.relative_to(ROOT)).replace("\\", "/")
                  for p in (ROOT / "data").glob("*/normal/v*.py"))
    chosen = []
    for rel in rels:
        if rel in EXCLUDE:
            excluded.append({"path": rel, "reason": EXCLUDE[rel]})
        else:
            chosen.append(rel)
    for cat in EXCLUDED_CATEGORIES:
        for p in sorted((ROOT / "data").glob(f"*/{cat}/v*.py")):
            excluded.append({"path": str(p.relative_to(ROOT)).replace("\\", "/"),
                             "reason": f"category {cat}"})
    return chosen, excluded


def stratum_of(L):
    for i, (lo, hi) in enumerate(L_STRATA):
        if lo <= L < hi:
            return i
    return len(L_STRATA) - 1


def canonical_signature(w, h, endpoints):
    """Minimum ueber die 8 Symmetrien; Farben vertauschbar (Menge von Paaren)."""
    ts = [lambda x, y: (x, y, w, h), lambda x, y: (w - 1 - x, y, w, h),
          lambda x, y: (x, h - 1 - y, w, h), lambda x, y: (w - 1 - x, h - 1 - y, w, h),
          lambda x, y: (y, x, h, w), lambda x, y: (h - 1 - y, x, h, w),
          lambda x, y: (y, w - 1 - x, h, w), lambda x, y: (h - 1 - y, w - 1 - x, h, w)]
    return min((t(0, 0)[2:], tuple(sorted(tuple(sorted(t(*p)[:2] for p in pts))
                                          for pts in endpoints.values())))
               for t in ts)


def validate(inst, rel):
    """Abschnitt 4.2, Punkte 1-3. -> Liste von Problemen (leer = ok)."""
    problems = []
    try:
        w, h, k = int(inst.WIDTH), int(inst.HEIGHT), int(inst.NUM_COLORS)
        eps = {c: [tuple(p) for p in v] for c, v in inst.ENDPOINTS.items()}
    except Exception as e:      # fehlende Attribute
        return [f"unreadable: {e}"]
    folder = Path(rel).parts[1]
    if folder != f"{w}x{h}":
        problems.append(f"folder {folder} != WIDTHxHEIGHT {w}x{h}")
    if sorted(eps) != list(range(k)):
        problems.append(f"colour ids {sorted(eps)} != 0..{k - 1}")
    if any(len(v) != 2 for v in eps.values()):
        problems.append("a colour does not have exactly 2 terminals")
    cells = [p for v in eps.values() for p in v]
    if len(set(cells)) != len(cells):
        problems.append("terminals overlap")
    if any(not (0 <= x < w and 0 <= y < h) for x, y in cells):
        problems.append("terminal outside grid")
    return problems


def dataset_job(rel):
    """Ein Instanz-Record (laeuft in einem Worker-Prozess)."""
    t0 = time.perf_counter()
    inst = load_instance(rel)
    rec = {"id": instance_id(rel), "path": rel,
           "sha256": sha256_file(ROOT / rel),
           "category": Path(rel).parts[2],
           "provenance": "self" if rel in SELF_CREATED else "game"}
    problems = validate(inst, rel)
    rec["validation_problems"] = problems
    if problems:
        rec["excluded_reason"] = "; ".join(problems)
        return rec
    first = (ROOT / rel).read_text(encoding="utf-8").splitlines()[0]
    rec["header"] = first
    w, h, k = inst.WIDTH, inst.HEIGHT, inst.NUM_COLORS
    N = w * h
    L = (N - 2 * k) / k
    rec.update({"width": w, "height": h, "N": N, "k": k, "L": L,
                "color_density": 2 * k / N, "free_cells": N - 2 * k,
                "stratum": stratum_of(L),
                "color_hex": [getattr(inst, "COLOR_HEX", {}).get(c) for c in range(k)]})

    sol, wall, iters, stats = solve_sat_quiet(inst)
    rec["sat"] = {"feasible": sol is not None, "wall_s": wall,
                  "cegar_iterations": iters, **(stats or {})}
    if sol is None:
        rec["excluded_reason"] = "SAT-infeasible"
        return rec
    rec["reference_solution"] = board_to_grid(sol, inst)

    # Eindeutigkeit: die Farbe jeder freien Zelle verbieten; jede weitere
    # Loesung waere eine zweite Loesung.
    tu = time.perf_counter()
    terminals = {tuple(p) for v in inst.ENDPOINTS.values() for p in v}
    unique, witness = True, None
    for (x, y), col in sorted(sol.items()):
        if (x, y) in terminals:
            continue
        alt = solve_sat_quiet(inst, allowed={(x, y): set(range(k)) - {col}})[0]
        if alt is not None:
            unique, witness = False, [x, y]
            break
    rec["unique_solution"] = unique
    rec["uniqueness_witness_cell"] = witness
    rec["uniqueness_check_wall_s"] = time.perf_counter() - tu
    if not unique:
        rec["excluded_reason"] = "multiple solutions"
        return rec

    allowed, pstats, _ = preprocess(inst)
    rec["preprocessing"] = pstats
    rec["qubo"] = {}
    for enc in ENCODINGS:
        before = Model(inst, enc, None).size()
        after = Model(inst, enc, allowed).size()
        red = 100.0 * (1 - after["variables"] / before["variables"]) \
            if before["variables"] else 0.0
        rec["qubo"][enc] = {"before_preprocessing": before,
                            "after_preprocessing": after,
                            "variable_reduction_pct": red}
    rec["dataset_job_wall_s"] = time.perf_counter() - t0
    return rec


def duplicate_groups(chosen):
    """Signaturen ueber ALLE Kategorien. -> (dups_innerhalb_auswahl, info_je_id)"""
    groups = {}
    for p in sorted((ROOT / "data").glob("*/*/v*.py")):
        rel = str(p.relative_to(ROOT)).replace("\\", "/")
        try:
            inst = load_instance(rel)
            eps = {c: [tuple(q) for q in v] for c, v in inst.ENDPOINTS.items()}
            sig = canonical_signature(inst.WIDTH, inst.HEIGHT, eps)
        except Exception:
            continue
        groups.setdefault(sig, []).append(rel)
    chosen_set = set(chosen)
    inside, info = [], {}
    for rels in groups.values():
        if len(rels) < 2:
            continue
        sel = [r for r in rels if r in chosen_set]
        if len(sel) > 1:
            inside.append(sel)
        for r in sel:
            info[instance_id(r)] = [o for o in rels if o != r]
    return inside, info


def assemble_manifest(records, excluded, version):
    ok = [r for r in records if not r.get("excluded_reason")]
    bad = [{"path": r["path"], "reason": r["excluded_reason"]}
           for r in records if r.get("excluded_reason")]
    return {"version": version, "created": now_iso(),
            "n_instances": len(ok), "instances": ok,
            "excluded": excluded + bad,
            "strata": [[lo, hi if hi != float("inf") else None]
                       for lo, hi in L_STRATA]}

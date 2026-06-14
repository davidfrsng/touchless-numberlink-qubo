"""Encoding-unabhaengiges Haerte-Ranking aller data/-Instanzen via SAT-Laufzeit.

Die Haerte einer Instanz wird ueber die SAT-Such-ANSTRENGUNG des klassischen
SAT-Solvers (Glucose3 + CEGAR, src/sat/sat_solver.solve_sat) gemessen - BEWUSST
auf dem ORIGINAL-Flow-Free-Problem, nicht auf einem QUBO. Dadurch ist das Mass
ENCODING-UNABHAENGIG (identisch fuer cell und edge) und liefert eine gemeinsame
Haerte-Achse fuer den Cell-vs-Edge-Vergleich (QUBO-Groesse/Chains waeren
encoding-abhaengig und daher ungeeignet).

DETERMINISTISCH: gemessen wird NICHT die Wall-Zeit (schwankt mit CPU-Last,
Scheduling -> nicht reproduzierbar), sondern die akkumulierten Glucose3-Zaehler
(accum_stats: propagations/conflicts/decisions ueber alle CEGAR-Iterationen).
Diese sind bei festen Klauseln und Default-Solver exakt reproduzierbar -> ein
Lauf genuegt, jeder Aufruf liefert dieselben Zahlen.

Sortiert aufsteigend nach SAT-Propagations (primaeres Aufwandsmass); Tie-Break:
conflicts, CEGAR-Iterationen, dann Zellenzahl. Unloesbare Instanzen ans Ende.

Importierbar: rank_instances(data_dir) -> sortierte Liste von Records.
Standalone:
  python hardness.py [--data_dir=...] [--table]
Output:
  results/cell_vs_edge_qa/instance_hardness.json
"""
import sys
import io
import json
import glob
import contextlib
import importlib.util
from datetime import datetime, date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
SRC = ROOT / "src"
DATA = ROOT / "data"
OUT = ROOT / "results" / "cell_vs_edge_qa" / "instance_hardness.json"

sys.path.insert(0, str(SRC / "sat"))
sys.path.insert(0, str(SRC / "heuristics"))
from sat_solver import solve_sat  # noqa: E402
from preprocessing import (  # noqa: E402
    endpoint_color_filter, manhattan_distance_filter,
    degree_consistency_filter, filter_stats)


def _load(path):
    spec = importlib.util.spec_from_file_location("inst", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _filtered(mod):
    """Vollstaendiges Preprocessing (wie in der QA/SA-Pipeline) -> allowed.
    Gibt None, falls der Filter Infeasibility beweist (ValueError) - dann
    bestaetigt SAT die Unloesbarkeit ungefiltert."""
    try:
        a = endpoint_color_filter(mod)
        a = manhattan_distance_filter(mod, a)
        a = degree_consistency_filter(mod, a)
        return a
    except ValueError:
        return None


def _is_instance(mod):
    return all(hasattr(mod, a) for a in
               ("WIDTH", "HEIGHT", "NUM_COLORS", "ENDPOINTS", "neighbors",
                "is_endpoint"))


def _measure(inst, allowed):
    """EIN SAT-Lauf auf dem (per Preprocessing gefilterten) Problem. Liefert die
    DETERMINISTISCHE Such-Anstrengung (Glucose3-accum_stats: propagations/
    conflicts/decisions ueber alle CEGAR-Iterationen) + CEGAR-Iterationen. Da
    die Zaehler reproduzierbar sind, genuegt ein Lauf. solve_sat-Ausgabe wird
    unterdrueckt."""
    with contextlib.redirect_stdout(io.StringIO()):
        sol, _elapsed, it, stats = solve_sat(inst, allowed=allowed,
                                             return_stats=True)
    stats = stats or {}
    return {
        "sat_solvable": sol is not None,
        "sat_cegar_iterations": it,
        "sat_effort": {
            "propagations": stats.get("propagations"),
            "conflicts": stats.get("conflicts"),
            "decisions": stats.get("decisions"),
            "restarts": stats.get("restarts"),
        },
    }


def rank_instances(data_dir=DATA):
    """Misst alle Instanzen unter data_dir und gibt die nach SAT-Haerte
    sortierte Record-Liste zurueck (leichteste zuerst, unloesbare zuletzt).
    Deterministisch (SAT-Such-Anstrengung statt Wall-Zeit)."""
    records = []
    for p in sorted(glob.glob(str(Path(data_dir) / "**" / "*.py"),
                              recursive=True)):
        path = Path(p)
        try:
            mod = _load(path)
        except Exception as e:
            print(f"  [!] {path.name} nicht ladbar ({e}) - uebersprungen")
            continue
        if not _is_instance(mod):
            continue
        rel = path.relative_to(ROOT).as_posix()
        size = f"{mod.WIDTH}x{mod.HEIGHT}"
        # Benchmark-Konvention size_version (z.B. "5x5_v1") fuer normal/;
        # andere Kategorien (keine_loesung, mehrere_loesungen, ...) bekommen die
        # Kategorie in den Namen, damit er ueber Kategorien hinweg eindeutig ist.
        category = path.parent.name
        name = (f"{size}_{path.stem}" if category == "normal"
                else f"{size}_{category}_{path.stem}")
        # Vollstaendiges Preprocessing VOR dem SAT (wie in der QA/SA-Pipeline).
        allowed = _filtered(mod)
        n_after = None
        if allowed is not None:
            try:
                n_after = filter_stats(mod, allowed)["n_variables_after"]
            except Exception:
                n_after = None
        rec = {
            "name": name,
            "path": rel,
            "category": category,
            "grid_width": mod.WIDTH,
            "grid_height": mod.HEIGHT,
            "num_cells": mod.WIDTH * mod.HEIGHT,
            "num_colors": mod.NUM_COLORS,
            "num_endpoints": sum(len(v) for v in mod.ENDPOINTS.values()),
            "n_variables_after_filter": n_after,
        }
        print(f"  SAT: {rec['name']:<14} ...", end="", flush=True)
        rec.update(_measure(mod, allowed))
        prop = rec["sat_effort"]["propagations"]
        print(f" {prop:>9} prop, {rec['sat_effort']['conflicts']} confl, "
              f"{rec['sat_cegar_iterations']} iter, "
              f"{'loesbar' if rec['sat_solvable'] else 'UNLOESBAR'}")
        records.append(rec)

    # leichteste zuerst; unloesbare ans Ende; Tie-Break conflicts, iter, Zellen.
    records.sort(key=lambda r: (
        0 if r["sat_solvable"] else 1,
        r["sat_effort"]["propagations"] or 0,
        r["sat_effort"]["conflicts"] or 0,
        r["sat_cegar_iterations"] or 0,
        r["num_cells"]))
    for rank, r in enumerate(records):
        r["hardness_rank"] = rank
    return records


def _version_label(rec):
    stem = Path(rec["path"]).stem
    cat = rec.get("category", "normal")
    return stem if cat == "normal" else f"{stem} ({cat})"


def print_table(records):
    """Minimale, nach Glucose3-Laufzeit sortierte Tabelle."""
    print(f"\n{'#':>2}  {'Version':<24} {'Groesse':>8} {'Farben':>7} "
          f"{'SAT-Prop.':>12} {'iter':>5}")
    print("-" * 64)
    any_unsolvable = False
    for rec in records:
        size = f"{rec['grid_width']}x{rec['grid_height']}"
        prop = rec["sat_effort"]["propagations"]
        mark = "" if rec["sat_solvable"] else " !"
        any_unsolvable = any_unsolvable or not rec["sat_solvable"]
        print(f"{rec['hardness_rank']:>2}  {_version_label(rec):<24} "
              f"{size:>8} {rec['num_colors']:>7} {prop:>12} "
              f"{rec['sat_cegar_iterations']:>5}{mark}")
    if any_unsolvable:
        print("\n  ! = SAT unloesbar (ans Ende sortiert)")


def load_records():
    return json.loads(OUT.read_text(encoding="utf-8"))["instances"]


def main():
    if "--table" in sys.argv:
        if not OUT.exists():
            print(f"[X] {OUT} fehlt - erst ohne --table laufen lassen.")
            sys.exit(1)
        print_table(load_records())
        return

    data_dir = DATA
    for a in sys.argv[1:]:
        if a.startswith("--data_dir="):
            data_dir = Path(a.split("=", 1)[1])

    print("Haerte-Ranking via SAT-Such-Anstrengung (Glucose3-Propagations, "
          "deterministisch, encoding-unabhaengig)")
    records = rank_instances(data_dir)
    out = {
        "metadata": {
            "experiment": "cell_vs_edge_qa / instance hardness ranking",
            "date": str(date.today()),
            "timestamp": datetime.now().isoformat(timespec="seconds"),
            "measure": "SAT-Such-Anstrengung (Glucose3 accum_stats: "
                       "propagations/conflicts/decisions ueber alle CEGAR-"
                       "Iterationen) NACH vollstaendigem Preprocessing "
                       "(endpoint+manhattan+degree_consistency, wie in der "
                       "QA/SA-Pipeline) - ENCODING-UNABHAENGIG (cell == edge), "
                       "DETERMINISTISCH (reproduzierbar, keine Wall-Zeit); "
                       "Filter ist sound (Loesbarkeit unveraendert)",
            "sort": "aufsteigend nach SAT-Propagations; Tie: conflicts, iter, "
                    "Zellen; unloesbare zuletzt",
            "num_instances": len(records),
            "source_module": "src/cell_vs_edge_qa/hardness.py",
        },
        "instances_sorted_by_hardness": [r["name"] for r in records],
        "instances": records,
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(out, indent=2), encoding="utf-8")
    print(f"\nGeschrieben: {OUT}")
    print_table(records)


if __name__ == "__main__":
    main()

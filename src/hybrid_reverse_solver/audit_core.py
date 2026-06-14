"""Geteilter Audit-Kern fuer instance_audit_cell / instance_audit_edge.

ZWECK (encoding-SPEZIFISCHE Haerte fuer hybrid-vs-qa):
  Das hybrid_reverse_solver-Experiment vergleicht qa (forward) gegen hybrid
  (SA-Seed + Reverse Annealing) im SELBEN Encoding. Die passende Haerte-Achse
  ist daher NICHT die encoding-unabhaengige SAT-Effort (die ist fuer cell-vs-edge,
  src/cell_vs_edge_qa/hardness.py), sondern eine encoding-spezifische Groesse,
  die genau das misst, was den Hybrid vom reinen forward-QA unterscheidet:

    SA-SEED-DEFIZIT = wie weit die getunte SA-Startloesung (exakt der Seed, den
    der Hybrid benutzt) noch vom Ziel entfernt ist. Das ist die Strecke, die
    Reverse Annealing ueberbruecken MUSS. Seed-Defizit ~ 0 -> RA kann nichts mehr
    holen (leicht). Grosses Defizit -> hart.

  Primaerer Haerte-Schluessel (aufsteigend = leicht -> hart):
    1. seed_residual  = (sa_best_energy - theo_min)/|theo_min|   (cell; >=0)
                        bzw. rohe sa_best_energy (edge, theo_min=0)
    2. seed_violations (Tie)  - Verstoesse der SA-Seed-Loesung (verify+Zyklen)
    3. max_chain (Tie)        - Embedding-Engpass (Zephyr offline, 0 QPU)

  Sekundaer geloggt: max/mean_chain, phys. Qubits, BQM-Groesse, gap_distinct
  (Spektralgap-Proxy aus der SA-Read-Verteilung), Gitter/Farben/Filter.

Der SA-Seed wird mit EXAKT dem Generator des Hybrid-Experiments erzeugt
(src/sa/cegar_sa.solve_run_cegar_sa, getunte 125 reads x 16000 sweeps, CEGAR,
Penalties aus dem neuesten penalty_tuning_<enc>-Lauf) - damit ist die Haerte
deckungsgleich mit dem, was der Hybrid tatsaechlich als Startpunkt sieht.

Preprocessing (endpoint+manhattan+degree_consistency) laeuft VOR jedem Build/
Solve (Default an), identisch zur QA/SA/Hybrid-Pipeline.

Alles 0 QPU (rein klassisch, kein Token). Erwartet src, src/sa, src/sat,
src/heuristics auf sys.path (durch das aufrufende run.py gesetzt).
"""
import sys
import csv
import json
import time
import statistics
from datetime import datetime, date
from pathlib import Path

import networkx as nx
import dwave_networkx as dnx
from minorminer import find_embedding

from sa_solver_easy import load_instance
from sa_solver import find_cycles
from cegar_sa import solve_run_cegar_sa
from qubo import (
    build_bqm_fixed, qubo_stats, theoretical_min_energy, reference_solution)
from solution_verifier import verify
from preprocessing import (
    endpoint_color_filter, manhattan_distance_filter,
    degree_consistency_filter, filter_stats)
from experiment_utils import parse_cli, latest_best_penalty

ROOT = Path(__file__).resolve().parent.parent.parent
GS_EPS = 0.5

# Getuntes SA = exakt der Hybrid-Seed-Generator (sa_solver/run.py DEFAULT_PROFILE).
SA_NUM_READS = 125
SA_NUM_SWEEPS = 16000
SA_SEED = 42
CYCLE_MAX_ITER = 5


def discover_instances():
    """Alle data/<WxH>/normal/v*.py (nur Kategorie 'normal'), nach (Flaeche,
    Version) sortiert. Name = '<WxH>_<version>' (passt zu hardness.json)."""
    items = []
    for p in sorted((ROOT / "data").glob("*/normal/v*.py")):
        size = p.parent.parent.name
        version = p.stem
        try:
            w, h = (int(t) for t in size.split("x"))
        except ValueError:
            w = h = 0
        vnum = int("".join(ch for ch in version if ch.isdigit()) or 0)
        rel = str(p.relative_to(ROOT)).replace("\\", "/")
        items.append((w * h, w, h, vnum, f"{size}_{version}", rel, str(p)))
    items.sort(key=lambda t: (t[0], t[3]))
    return items


def best_embedding(bqm, chip_edges, seeds, emb_timeout):
    """Embedding mit kleinster max_chain ueber die Seeds (0 QPU). Hartes
    timeout pro Seed (minorminer-Default 1000s blockiert sonst dichte Instanzen)."""
    src = nx.Graph()
    src.add_nodes_from(bqm.variables)
    src.add_edges_from(bqm.quadratic.keys())
    best = None
    for seed in seeds:
        emb = find_embedding(src, chip_edges, tries=10, chainlength_patience=4,
                             timeout=emb_timeout, random_seed=seed)
        if not emb or (set(bqm.variables) - set(emb)):
            continue
        chains = [len(v) for v in emb.values()]
        mx, qb = max(chains), sum(chains)
        if best is None or (mx, qb) < (best["max_chain"], best["qubits"]):
            best = {"seed": seed, "max_chain": mx, "mean_chain": qb / len(chains),
                    "qubits": qb, "chains": len(chains)}
    return best


def seed_deficit(inst, encoding, allowed, A, B, M, theo_min):
    """Getunten SA-Seed erzeugen (wie der Hybrid) und das Defizit messen:
      - seed_solution -> seed_violations (verify + Zyklen)
      - seed_base_energy = min(first_iter_energies)  (Basis-QUBO, vgl. theo_min)
      - seed_residual    = (seed_base_energy - theo_min)/|theo_min|  (cell)
                           bzw. rohe seed_base_energy (edge: theo_min=0)
      - gap_distinct     = kleinste distinkte Luecke der Seed-Read-Verteilung."""
    res = solve_run_cegar_sa(inst, encoding, A, B, M, allowed,
                             SA_NUM_READS, SA_NUM_SWEEPS, SA_SEED, A, CYCLE_MAX_ITER)
    sol = res["solution"]
    n_viol = len(verify(inst, sol)) + len(find_cycles(inst, sol))

    fe = res.get("first_iter_energies") or []
    seed_base_e = min(fe) if fe else res["energy"]
    distinct = sorted(set(round(e, 6) for e in fe))
    gap_distinct = (distinct[1] - distinct[0]) if len(distinct) > 1 else None

    if theo_min is None:
        residual = None
    elif theo_min == 0:
        residual = seed_base_e                       # Edge: Grundzustand = 0
    else:
        residual = (seed_base_e - theo_min) / abs(theo_min)
    return {
        "seed_base_energy": seed_base_e,
        "seed_residual": residual,
        "seed_violations": n_viol,
        "seed_valid": n_viol == 0,
        "seed_cycle_iterations": res.get("cycle_iterations"),
        "gap_distinct": gap_distinct,
    }


def hardness_key(row):
    """Aufsteigend = leicht -> hart. None (kein theo_min / kein Embedding) ans Ende."""
    res = row["seed_residual"]
    return (res if res is not None else 1e18,
            row["seed_violations"] if row["seed_violations"] is not None else 1e9,
            row["max_chain"] if row["max_chain"] is not None else 1e9)


def run_audit(encoding, argv=None):
    use_filter, overrides, _ = parse_cli(sys.argv[1:] if argv is None else argv)
    seeds = [int(s) for s in overrides.get("seeds", "42,0,1").split(",")]
    emb_timeout = float(overrides.get("emb_timeout", 20.0))
    zephyr_m = int(overrides.get("zephyr_m", 6))

    best, psrc = latest_best_penalty(ROOT, encoding)
    if best is None:
        print(f"[X] keine Penalty fuer {encoding} (penalty_tuning_{encoding} fehlt). "
              f"Zuerst experiments/analyses/penalty_tuning_{encoding}/run.py.")
        sys.exit(1)
    A = float(overrides.get("A", best["A"]))
    B = float(overrides.get("B", best["B"]))
    M = float(overrides.get("M", best.get("M", 0.0)))

    run_dir = (ROOT / "results" / f"instance_audit_{encoding}" /
               datetime.now().strftime("%Y-%m-%d_%H-%M-%S"))
    run_dir.mkdir(parents=True, exist_ok=True)

    print("=" * 76)
    print(f"instance_audit_{encoding} - encoding-spezifische Haerte (SA-Seed-Defizit)")
    print("=" * 76)
    print(f"Output:   {run_dir}")
    print(f"Encoding: {encoding}  Penalty A={A:.0f}/B={B:.0f}/M={M:.0f}  "
          f"<- {Path(psrc).parent.name if psrc else 'CLI'}")
    print(f"SA-Seed:  {SA_NUM_READS} reads x {SA_NUM_SWEEPS} sweeps + CEGER "
          f"(wie der Hybrid)  Filter={'an' if use_filter else 'aus'}")
    print(f"Embedding: Zephyr(m={zephyr_m}) offline, Seeds {seeds}, "
          f"timeout={emb_timeout}s/Seed (Tertiaer-Tie)\n")

    chip = dnx.zephyr_graph(zephyr_m)
    chip_edges = list(chip.edges())

    rows = []
    t_start = time.time()
    for area, w, h, vnum, name, rel, path in discover_instances():
        inst = load_instance(path)
        if use_filter:
            allowed = endpoint_color_filter(inst)
            allowed = manhattan_distance_filter(inst, allowed)
            allowed = degree_consistency_filter(inst, allowed)
            fs = filter_stats(inst, allowed)
            vbefore, vafter = fs["n_variables_before"], fs["n_variables_after"]
        else:
            allowed, vbefore, vafter = None, None, None
        try:
            bqm = build_bqm_fixed(inst, encoding=encoding, A=A, B=B, M=M,
                                  allowed=allowed)
        except Exception as e:
            print(f"  {name}: BQM-Fehler ({e}) - uebersprungen")
            continue

        ref = reference_solution(inst)
        theo_min = (theoretical_min_energy(bqm, inst, encoding, ref, allowed)
                    if ref is not None else None)

        t_inst = time.time()
        emb = best_embedding(bqm, chip_edges, seeds, emb_timeout)
        mx = emb["max_chain"] if emb else None
        sd = seed_deficit(inst, encoding, allowed, A, B, M, theo_min)

        row = {
            "instance": name, "path": rel, "size": f"{w}x{h}", "area": area,
            "num_colors": inst.NUM_COLORS,
            "logical_vars_before_filter": vbefore,
            "logical_vars_after_filter": vafter,
            "bqm_vars": len(bqm.variables), "bqm_quad": len(bqm.quadratic),
            "max_chain": mx,
            "mean_chain": round(emb["mean_chain"], 2) if emb else None,
            "phys_qubits": emb["qubits"] if emb else None,
            "theo_min": theo_min,
            "sat_solvable": ref is not None,
            **sd,
        }
        rows.append(row)
        res_str = ("n/a" if sd["seed_residual"] is None
                   else f"{sd['seed_residual']:.3f}")
        print(f"  {name:<12} {w}x{h} {inst.NUM_COLORS}f  "
              f"bqm {len(bqm.variables):>3}/{len(bqm.quadratic):<4}  "
              f"chain={str(mx):>3}  seed_resid={res_str:>7} "
              f"seed_viol={sd['seed_violations']:>2}  "
              f"({time.time()-t_inst:.1f}s)", flush=True)

    total = time.time() - t_start
    rows.sort(key=hardness_key)
    for i, r in enumerate(rows):
        r["hardness_rank"] = i

    # Konsumierbares Ranking fuer hybrid_reverse_solver: nur loesbare Instanzen
    # (theo_min vorhanden) aufsteigend; ungeloeste/embedding-lose separat.
    solvable = [r for r in rows if r["sat_solvable"]]
    unsolvable = [r for r in rows if not r["sat_solvable"]]
    sorted_names = [r["instance"] for r in solvable]
    name_to_path = {r["instance"]: r["path"] for r in rows}

    # CSV
    if rows:
        with (run_dir / "audit.csv").open("w", newline="", encoding="utf-8") as f:
            wtr = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
            wtr.writeheader()
            wtr.writerows(rows)

    # Lesbare Tabelle (aufsteigend = leicht -> hart)
    hdr = (f"{'#':>3} {'Instanz':<12}{'Groesse':>8}{'Farben':>7}{'BQM V/Q':>11}"
           f"{'chain':>6}{'mchain':>7}{'qubits':>7}{'seed_resid':>11}"
           f"{'seed_viol':>10}{'gapDist':>9}")
    lines = [hdr, "-" * len(hdr)]
    for r in rows:
        res_str = "n/a" if r["seed_residual"] is None else f"{r['seed_residual']:.3f}"
        lines.append(
            f"{r['hardness_rank']:>3} {r['instance']:<12}{r['size']:>8}"
            f"{r['num_colors']:>7}{str(r['bqm_vars'])+'/'+str(r['bqm_quad']):>11}"
            f"{str(r['max_chain']):>6}{str(r['mean_chain']):>7}"
            f"{str(r['phys_qubits']):>7}{res_str:>11}{r['seed_violations']:>10}"
            f"{str(r['gap_distinct']):>9}")
    table = "\n".join(lines)
    (run_dir / "audit_table.txt").write_text(table, encoding="utf-8")

    audit = {
        "metadata": {
            "experiment_name": f"instance_audit_{encoding}",
            "date": str(date.today()),
            "timestamp": datetime.now().isoformat(timespec="seconds"),
            "encoding": encoding, "penalties": {"A": A, "B": B, "M": M},
            "penalty_source": Path(psrc).parent.name if psrc else "CLI",
            "filter_used": use_filter, "embedding_seeds": seeds,
            "zephyr_m": zephyr_m,
            "sa_seed_reads": SA_NUM_READS, "sa_seed_sweeps": SA_NUM_SWEEPS,
            "sa_cegar_max_iter": CYCLE_MAX_ITER,
            "source_module": f"src/hybrid_reverse_solver/audit_core.py "
                             f"(via instance_audit_{encoding}/run.py)",
            "hardness_axis": "encoding-spezifisch fuer hybrid-vs-qa "
                             "(SA-Seed-Defizit); NICHT die encoding-unabhaengige "
                             "SAT-Effort (die ist fuer cell-vs-edge).",
            "hardness_key": ["seed_residual (primaer)",
                             "seed_violations (tie)", "max_chain (tie)"],
            "wall_seconds": total,
        },
        "metric_notes": {
            "seed_residual": "(sa_best_energy - theo_min)/|theo_min| des getunten "
                             "SA-Seeds (edge: rohe Energie, Grundzustand=0). "
                             "Strecke, die Reverse Annealing ueberbruecken muss.",
            "seed_violations": "Verstoesse der SA-Seed-Loesung (verify + Zyklen).",
            "max_chain": "Embedding-Engpass (Zephyr offline) - Tertiaer-Tie.",
            "gap_distinct": "Kleinste distinkte SA-Energieluecke (Spektralgap-Proxy).",
        },
        "instances_sorted_by_hardness": sorted_names,
        "unsolvable_or_no_reference": [r["instance"] for r in unsolvable],
        "name_to_path": name_to_path,
        "instances": rows,
    }
    (run_dir / "audit.json").write_text(json.dumps(audit, indent=2),
                                        encoding="utf-8")

    print("\n" + table)
    print(f"\nRanking (leicht->hart, loesbar): {sorted_names}")
    if unsolvable:
        print(f"Ohne Referenz/unloesbar (ans Ende): "
              f"{[r['instance'] for r in unsolvable]}")
    print(f"\nGespeichert: {run_dir / 'audit.json'}")
    print(f"             {run_dir / 'audit.csv'}")
    print(f"             {run_dir / 'audit_table.txt'}")
    print(f"Dauer: {total:.1f}s (0 QPU)")
    return run_dir

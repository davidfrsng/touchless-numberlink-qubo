"""Instanz-Audit (Edge-Encoding): klassische Haerte-Analyse ALLER Flow-Free-
Instanzen (0 QPU).

Identisch zu instance_audit_cell, aber fuer das Edge-Color-Encoding
(e_{{u,v},c}, nativ quadratisch, KEINE Rosenberg-Aux). Edge-QUBOs sind
dichter als Cell -> andere max_chain-Laengen -> ein eigener Audit ist noetig,
um daraus den Edge-TRAIN/TEST-Satz fundiert zu waehlen.

Penalties (Edge): A = Gewicht H_deg (Gesamtgrad), B = Gewicht H_col
(Farb-Disjunktheit), M wird ignoriert. Es gibt KEINE Lucas-Untergrenze
(A>2B/M>4B) wie bei Cell: beide Penalty-Terme sind nicht-negativ und =0
genau an einer gueltigen Loesung -> jede A,B>0 macht die gueltige Loesung
zum Grundzustand. Default A=1/B=1.

Metriken pro Instanz:
  PRIMAER (Haertebereich):
   1. Embedding-Chain-Laenge max/mean nach minorminer auf der Zephyr-Topologie
      (Advantage2). Offline via dwave_networkx (idealer Chip). Seed-Sweep, es
      wird das Embedding mit kleinster max_chain genommen (wie im Tuning).
   2. Energie-Gap Grundzustand -> naechste Beinahe-Loesung, klassisch per SA
      geschaetzt (kleinste distinkte Energieluecke). Plus SA-Erfolgsrate.
  SEKUNDAER: Gittergroesse, Farben, logische/BQM-Variablen.

Aufruf:
  python run.py [--seeds=42,0,1,7,13] [--sa_reads=2000] [--sa_sweeps=2000]
                [--A=1 --B=1] [--no-filter] [--zephyr_m=6]

Outputs (results/instance_audit_edge/<timestamp>/):
  - audit.csv         (eine Zeile pro Instanz, sortiert nach Haerte)
  - audit.json        (alle Metriken + Klassifikations-Vorschlag)
  - audit_table.txt   (lesbare Tabelle, identisch zur Konsolenausgabe)
"""
import sys
import csv
import json
import time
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

import networkx as nx  # noqa: E402
import dwave_networkx as dnx  # noqa: E402
import dimod  # noqa: E402
from dwave.samplers import SimulatedAnnealingSampler  # noqa: E402
from minorminer import find_embedding  # noqa: E402

from sa_solver_easy import load_instance  # noqa: E402
from sa_solver import find_cycles  # noqa: E402
from qubo import (  # noqa: E402
    build_bqm_fixed, build_qubo, qubo_stats, reconstruct,
    theoretical_min_energy, reference_solution, qubo_edge)
from solution_verifier import verify  # noqa: E402
from preprocessing import (  # noqa: E402
    endpoint_color_filter, manhattan_distance_filter,
    degree_consistency_filter, filter_stats)
from experiment_utils import parse_cli  # noqa: E402

ENCODING = "edge"
GS_EPS = 0.5


def discover_instances():
    """Alle data/<WxH>/normal/v*.py finden, sortiert nach (Flaeche, Version)."""
    items = []
    for p in sorted((ROOT / "data").glob("*/normal/v*.py")):
        size = p.parent.parent.name        # z.B. "6x6"
        version = p.stem                    # z.B. "v5"
        try:
            w, h = (int(t) for t in size.split("x"))
        except ValueError:
            w = h = 0
        vnum = int("".join(ch for ch in version if ch.isdigit()) or 0)
        items.append((w * h, w, h, version, vnum, f"{size}_{version}", str(p)))
    items.sort(key=lambda t: (t[0], t[4]))
    return items


def best_embedding(bqm, chip_edges, seeds, emb_timeout):
    """Embedding mit kleinster max_chain_length ueber die Seeds (0 QPU).
    WICHTIG: minorminer-Default-Timeout ist 1000s PRO Aufruf - bei dichten,
    schwer embeddbaren Instanzen blockiert das minutenlang. Deshalb hartes
    timeout=emb_timeout (Sekunden) pro Seed + moderate tries."""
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
            best = {"seed": seed, "max_chain": mx,
                    "mean_chain": qb / len(chains), "qubits": qb,
                    "chains": len(chains)}
    return best


def sa_gap(inst, allowed, A, B, M, sa_reads, sa_sweeps, theo_min):
    """Klassische Haerte-Schaetzung per SA. Liefert:
      - sa_best_energy, hit_ground (SA hat theo_min getroffen?)
      - sa_success_rate (Anteil reads die GUELTIG sind: keine Verstoesse,
        keine Zyklen)
      - gap_distinct: kleinste Luecke zwischen den zwei niedrigsten distinkten
        Energien (Spektralgap-Proxy)
      - gap_to_valid: E(beste ungueltige nahe Loesung) - E(beste gueltige)
    """
    Q, _ = build_qubo(inst, encoding=ENCODING, A=A, B=B, M=M, allowed=allowed)
    bqm = dimod.BinaryQuadraticModel.from_qubo(Q)
    qubo_edge.fix_endpoints_edge(bqm, inst)   # no-op (API-Symmetrie zu Cell)
    ss = SimulatedAnnealingSampler().sample(
        bqm, num_reads=sa_reads, num_sweeps=sa_sweeps, seed=42)

    energies = [float(e) for e in ss.record.energy]
    occ = [int(n) for n in ss.record.num_occurrences]
    distinct = sorted(set(round(e, 6) for e in energies))
    gap_distinct = (distinct[1] - distinct[0]) if len(distinct) > 1 else None

    sa_best = min(energies)
    hit_ground = (theo_min is not None and sa_best <= theo_min + GS_EPS)

    # Gueltigkeit je distinkter Energie (guenstig: pro distinkter Energie 1x
    # rekonstruieren statt pro read).
    best_valid_e = None
    best_invalid_e = None
    valid_reads = 0
    samples = ss.record.sample
    var_order = list(ss.variables)
    seen = {}
    for i, e in enumerate(energies):
        key = round(e, 6)
        if key not in seen:
            smp = {var_order[j]: int(samples[i][j]) for j in range(len(var_order))}
            sol = reconstruct(inst, smp, encoding=ENCODING, allowed=allowed)
            ok = (len(verify(inst, sol)) == 0) and (len(find_cycles(inst, sol)) == 0)
            seen[key] = ok
            if ok and (best_valid_e is None or e < best_valid_e):
                best_valid_e = e
            if (not ok) and (best_invalid_e is None or e < best_invalid_e):
                best_invalid_e = e
        if seen[key]:
            valid_reads += occ[i]
    total_reads = sum(occ)
    gap_to_valid = (best_invalid_e - best_valid_e
                    if (best_valid_e is not None and best_invalid_e is not None)
                    else None)
    return {
        "sa_best_energy": sa_best,
        "hit_ground": bool(hit_ground),
        "sa_success_rate": valid_reads / total_reads if total_reads else 0.0,
        "n_distinct_energies": len(distinct),
        "gap_distinct": gap_distinct,
        "best_valid_energy": best_valid_e,
        "gap_to_valid": gap_to_valid,
    }


def classify(max_chain, sa_sr):
    """Grobe Haerte-Klasse aus Embedding + SA-Erfolg (fuer TRAIN/TEST-Auswahl).
    Embedding-Engpass (max_chain) dominiert laut Doku."""
    if max_chain is None:
        return "no-embedding"
    if max_chain >= 8:
        return "hart (Embedding-Engpass)"
    if sa_sr >= 0.9:
        return "leicht (loesbar)"
    if sa_sr >= 0.1:
        return "mittel (halb-loesbar)"
    return "schwer (SA-selten/ungeloest)"


def main():
    use_filter, overrides, _ = parse_cli(sys.argv[1:])
    seeds = [int(s) for s in overrides.get("seeds", "42,0,1").split(",")]
    emb_timeout = float(overrides.get("emb_timeout", 20.0))
    sa_reads = int(overrides.get("sa_reads", 2000))
    sa_sweeps = int(overrides.get("sa_sweeps", 2000))
    A = float(overrides.get("A", 1.0))
    B = float(overrides.get("B", 1.0))
    M = float(overrides.get("M", 0.0))   # Edge ignoriert M
    zephyr_m = int(overrides.get("zephyr_m", 6))

    RUN_DIR = (ROOT / "results" / "instance_audit_edge" /
               datetime.now().strftime("%Y-%m-%d_%H-%M-%S"))
    RUN_DIR.mkdir(parents=True, exist_ok=True)

    print(f"Output:  {RUN_DIR}")
    print(f"Encoding:{ENCODING}, Penalty A={A:.0f}/B={B:.0f} (M ignoriert), "
          f"Filter={'an' if use_filter else 'aus'}")
    print(f"Embedding: Zephyr(m={zephyr_m}) offline, Seeds {seeds}, "
          f"timeout={emb_timeout}s/Seed")
    print(f"SA-Gap:  {sa_reads} reads x {sa_sweeps} sweeps\n")

    chip = dnx.zephyr_graph(zephyr_m)
    chip_edges = list(chip.edges())
    print(f"Chip: Zephyr(m={zephyr_m}) {chip.number_of_nodes()} Qubits, "
          f"{chip.number_of_edges()} Koppler (idealer Graph, ohne Yield-Defekte)\n")

    instances = discover_instances()
    rows = []
    t_start = time.time()
    for area, w, h, version, vnum, name, path in instances:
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
            bqm = build_bqm_fixed(inst, encoding=ENCODING, A=A, B=B, M=M,
                                  allowed=allowed)
        except Exception as e:
            print(f"  {name}: BQM-Fehler ({e}) - uebersprungen")
            continue
        qstats = qubo_stats(inst, encoding=ENCODING, A=A, B=B, M=M, allowed=allowed)

        # Grundzustands-Energie (exakt, klassische Referenz)
        ref = reference_solution(inst)
        theo_min = (theoretical_min_energy(bqm, inst, ENCODING, ref, allowed)
                    if ref is not None else None)

        t_inst = time.time()
        emb = best_embedding(bqm, chip_edges, seeds, emb_timeout)
        gap = sa_gap(inst, allowed, A, B, M, sa_reads, sa_sweeps, theo_min)

        mx = emb["max_chain"] if emb else None
        cls = classify(mx, gap["sa_success_rate"])
        row = {
            "instance": name, "size": f"{w}x{h}", "area": area,
            "num_colors": inst.NUM_COLORS,
            "logical_vars_before_filter": vbefore,
            "logical_vars_after_filter": vafter,
            "bqm_vars": len(bqm.variables), "bqm_quad": len(bqm.quadratic),
            "max_chain": mx,
            "mean_chain": round(emb["mean_chain"], 2) if emb else None,
            "phys_qubits": emb["qubits"] if emb else None,
            "theo_min": theo_min,
            "sa_best_energy": gap["sa_best_energy"],
            "sa_hit_ground": gap["hit_ground"],
            "sa_success_rate": round(gap["sa_success_rate"], 3),
            "gap_distinct": gap["gap_distinct"],
            "gap_to_valid": gap["gap_to_valid"],
            "haerte_klasse": cls,
        }
        rows.append(row)
        print(f"  {name:<11} {w}x{h} {inst.NUM_COLORS}f  "
              f"vars {str(vbefore)+'->'+str(vafter):>9}  "
              f"bqm {len(bqm.variables):>3}/{len(bqm.quadratic):<4}  "
              f"chain max={str(mx):>3} mean={row['mean_chain']}  "
              f"SA-Erfolg {row['sa_success_rate']*100:>5.1f}%  "
              f"gapD={gap['gap_distinct']}  [{cls}]  "
              f"({time.time()-t_inst:.1f}s)", flush=True)

    total = time.time() - t_start

    # Sortierung fuer die Auswahl: nach Haerte (max_chain desc, dann SA-Erfolg asc)
    rows.sort(key=lambda r: (-(r["max_chain"] or 0), r["sa_success_rate"]))

    # CSV
    csv_path = RUN_DIR / "audit.csv"
    with csv_path.open("w", newline="", encoding="utf-8") as f:
        wtr = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        wtr.writeheader()
        wtr.writerows(rows)

    # Lesbare Tabelle
    hdr = (f"{'Instanz':<12}{'Groesse':>8}{'Farben':>7}{'Filter':>11}"
           f"{'BQM V/Q':>11}{'chain mx/mean':>15}{'SA%':>7}"
           f"{'gapDist':>9}{'Klasse':>26}")
    lines = [hdr, "-" * len(hdr)]
    for r in rows:
        lines.append(
            f"{r['instance']:<12}{r['size']:>8}{r['num_colors']:>7}"
            f"{str(r['logical_vars_before_filter'])+'->'+str(r['logical_vars_after_filter']):>11}"
            f"{str(r['bqm_vars'])+'/'+str(r['bqm_quad']):>11}"
            f"{str(r['max_chain'])+'/'+str(r['mean_chain']):>15}"
            f"{r['sa_success_rate']*100:>6.1f}%"
            f"{str(r['gap_distinct']):>9}{r['haerte_klasse']:>26}")
    table = "\n".join(lines)
    (RUN_DIR / "audit_table.txt").write_text(table, encoding="utf-8")

    # JSON inkl. Auswahl-Hilfe
    by_class = {}
    for r in rows:
        by_class.setdefault(r["haerte_klasse"], []).append(r["instance"])
    audit = {
        "metadata": {
            "experiment_name": "instance_audit_edge",
            "date": str(date.today()),
            "timestamp": datetime.now().isoformat(timespec="seconds"),
            "encoding": ENCODING, "penalties": {"A": A, "B": B, "M": M},
            "filter_used": use_filter, "embedding_seeds": seeds,
            "zephyr_m": zephyr_m, "sa_reads": sa_reads, "sa_sweeps": sa_sweeps,
            "source_module": "experiments/analyses/instance_audit_edge/run.py",
            "wall_seconds": total,
        },
        "metric_notes": {
            "max_chain": "Embedding-Engpass (Zephyr, offline). Staerkster "
                         "Erfolgs-Praediktor; >=8 = hart. Edge ist dichter als "
                         "Cell -> i.d.R. andere max_chain.",
            "gap_distinct": "Kleinste distinkte SA-Energieluecke (E2-E1), "
                            "Spektralgap-Proxy. Klein=schwer, gross=leicht.",
            "sa_success_rate": "Anteil GUELTIGER SA-reads (keine Verstoesse, "
                               "keine Zyklen).",
            "secondary": "Gittergroesse/Farben/logische Vars sind zweitrangig.",
        },
        "instances": rows,
        "by_haerte_klasse": by_class,
    }
    (RUN_DIR / "audit.json").write_text(json.dumps(audit, indent=2),
                                        encoding="utf-8")

    print("\n" + table)
    print(f"\nKlassen-Uebersicht:")
    for cls, names in by_class.items():
        print(f"  {cls}: {names}")
    print(f"\nGespeichert: {csv_path}")
    print(f"             {RUN_DIR / 'audit.json'}")
    print(f"             {RUN_DIR / 'audit_table.txt'}")
    print(f"Dauer: {total:.1f}s (0 QPU)")


if __name__ == "__main__":
    main()

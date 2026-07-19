"""Edge-QA mit FESTER getunter Config ausfuehren (kein Tuning, kein cs-Scan).

Laeuft pure forward QA (edge-Encoding) mit der getunten Config auf einem
Instanz-Satz, je NUM_RUNS Laeufe, und berichtet success_rate / p_gs / TTS_99.
cs_prefactor & Co. sind FIX (bereits getunt) - hier wird nichts mehr gesucht.

Aufruf:  python eval_edge_qa.py [instanz ...]   (ohne Arg: TEST_INSTANCES)
Beispiel: python eval_edge_qa.py data/5x5/normal/v1.py
Ausgabe:  Tabelle im Terminal + eval_edge_qa.json im Experiment-Ordner (experiments/qa_tuning_edge).
"""
import sys
import os
import json
import statistics
from pathlib import Path

EXP_DIR = (Path(__file__).resolve().parents[2] / "experiments"
           / "qa_tuning_edge")
sys.path.insert(0, str(EXP_DIR))
import run as qt  # noqa: E402  (setzt sys.path + load_dotenv beim Import)
from dwave.system import DWaveSampler  # noqa: E402

# ---- GETUNTE edge-Config (fix, NICHT mehr getunt) ----
NUM_RUNS = 10
CS_PREFACTOR = 1.2          # getunt
ANNEAL_US = 200             # forward standard, getunt
NUM_READS = 250             # getunt
PENALTY = (1.0, 1.0, 0.0)   # edge: A=1, B=1, M=0
CYCLE_MAX_ITER = qt.FINAL_CYCLE_MAX_ITER   # =5
SEED_BASE = qt._RUN_SEEDS["final_base"]     # =100


def main():
    token = os.environ.get("DWAVE_API_TOKEN")
    if not token or token == "PUT_YOUR_TOKEN_HERE":
        print("[X] DWAVE_API_TOKEN nicht gefunden (.env).")
        sys.exit(1)

    # Instanzen: CLI-Argumente oder Default-TEST-Satz.
    if len(sys.argv) > 1:
        instances = [(Path(a).stem, a) for a in sys.argv[1:]]
    else:
        instances = list(qt.TEST_INSTANCES)

    out_dir = EXP_DIR / "_eval_edge_qa"
    out_dir.mkdir(exist_ok=True)

    print(f"Verbinde zu DWaveSampler ({qt.SOLVER_NAME})...")
    qt._BASE[0] = DWaveSampler(token=token, solver=qt.SOLVER_NAME)
    solver = qt._BASE[0].solver.name
    qt._A[0], qt._A[1], qt._A[2] = PENALTY
    print(f"  Solver: {solver}")
    print(f"  Config: edge | cs={CS_PREFACTOR} | anneal={ANNEAL_US}us | "
          f"reads={NUM_READS} | Penalty={PENALTY} | runs={NUM_RUNS}")

    params = {
        "cs_prefactor": CS_PREFACTOR,
        "anneal": {"annealing_time_us": ANNEAL_US, "num_reads": NUM_READS},
        "cycle_max_iter": CYCLE_MAX_ITER,
        "num_reads": NUM_READS,
    }

    rows = []
    print(f"\n{'instanz':10s} {'valid':>7} {'p_gs':>6} {'bestE':>7} "
          f"{'TTS99(QPU)':>11}")
    for name, rel in instances:
        c = qt.build_ctx(name, rel, *PENALTY, use_filter=True)
        if not qt.select_embedding(c):
            print(f"{name:10s}  kein Embedding -> uebersprungen")
            continue
        m = qt.eval_instance(c, params, NUM_RUNS, SEED_BASE, solver, out_dir,
                             collect_solution=True)
        runs = m.get("runs", [])
        valid = sum(1 for r in runs if r["valid"])
        mean_qpu_s = (statistics.mean(r["qpu_access_us"] for r in runs) / 1e6
                      if runs else 0.0)
        tts = qt.tts_99(mean_qpu_s, m["success_rate"])
        rows.append({"instance": name, "valid_runs": valid, "total_runs": len(runs),
                     "success_rate": valid / len(runs) if runs else 0.0,
                     "p_gs": m["p_gs"], "best_energy": m["best_energy"],
                     "max_chain": c["max_chain"], "tts_99_qpu_s": tts})
        print(f"{name:10s} {valid:>4}/{len(runs):<2} {m['p_gs']:>6.3f} "
              f"{m['best_energy']:>7.0f} "
              f"{('%.3fs' % tts) if tts else 'inf':>11}")

    if rows:
        srs = [r["success_rate"] for r in rows]
        solved = [r["success_rate"] for r in rows if r["success_rate"] > 0]
        print(f"\nMittel success_rate ueber ALLE: {statistics.mean(srs)*100:.1f}% "
              f"(n={len(srs)})")
        if solved:
            print(f"Mittel success_rate (nur geloeste): "
                  f"{statistics.mean(solved)*100:.1f}% (n={len(solved)})")
    (EXP_DIR / "eval_edge_qa.json").write_text(
        json.dumps({"config": {"cs": CS_PREFACTOR, "anneal_us": ANNEAL_US,
                               "num_reads": NUM_READS, "penalty": PENALTY,
                               "num_runs": NUM_RUNS}, "results": rows}, indent=2),
        encoding="utf-8")
    print(f"\nGespeichert: {EXP_DIR / 'eval_edge_qa.json'}")
    print(qt.qpu_budget.format_summary(qt.qpu_budget.load(qt.ROOT)))


if __name__ == "__main__":
    main()

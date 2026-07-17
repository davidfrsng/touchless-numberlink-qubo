"""Mini-Test: Pause-Grid des cell-QA-Tunings VOLLSTAENDIG machen.

Der Haupt-Scan (qa_tuning_cell) hat nur 3 Pause-Schedules getestet; der Gewinner
(s=0.3, pause=100us, reads=285) liegt am Eck dieses Mini-Grids. Dieses Skript
misst die FEHLENDEN Pause-Kombinationen unter EXAKT denselben Bedingungen
(Embedding, Penalty 2/1/4, cs=1.2, TRAIN-Instanzen, Score-Metrik, Seed) und
re-misst den Gewinner zum fairen Vergleich. Ziel: zeigen, dass die neuen Punkte
schlechter/gleich sind -> Grid kann vollstaendig im BA gezeigt werden.

Es wird NICHTS am Tuning-Ergebnis geaendert - nur gemessen.

Aufruf:  python extend_pause_grid_test.py
Kosten:  ~15-25s QPU (6 Configs x 4 TRAIN x 5 Runs, CEGAR-Kappe 2, bricht frueh ab)
Ausgabe: Tabelle im Terminal + pause_grid_test.json im Experiment-Ordner (experiments/qa_tuning_cell).
"""
import sys
import json
import statistics
from pathlib import Path

# run.py liegt im Experiment-Ordner und setzt beim Import alle sys.path + load_dotenv.
EXP_DIR = (Path(__file__).resolve().parents[2] / "experiments"
           / "qa_tuning_cell")
sys.path.insert(0, str(EXP_DIR))
import run as qt  # noqa: E402
from dwave.system import DWaveSampler  # noqa: E402
import os  # noqa: E402

# Feste Bedingungen IDENTISCH zum Scan (siehe run.py best_config).
CS = 1.2
PENALTY = (2.0, 1.0, 4.0)           # A, B, M
CYCLE_MAX_ITER = qt.SCAN_CYCLE_MAX_ITER   # =2, wie im Scan
RUNS_PER_TRIAL = 5
SEED_BASE = qt._RUN_SEEDS["train_base"]    # =42, wie im Scan

# (anneal_s, pause_us, num_reads). Erster = Gewinner (Re-Messung als Referenz),
# Rest = die fehlenden Grid-Punkte.
CANDIDATES = [
    (0.3, 100, 285, "GEWINNER (Re-Messung)"),
    (0.3, 100, 250, "neu"),
    (0.3, 200, 285, "neu"),
    (0.3, 200, 250, "neu"),
    (0.4, 100, 250, "neu"),
    (0.4, 200, 285, "neu"),
]


def main():
    token = os.environ.get("DWAVE_API_TOKEN")
    if not token or token == "PUT_YOUR_TOKEN_HERE":
        print("[X] DWAVE_API_TOKEN nicht gefunden (.env).")
        sys.exit(1)

    out_dir = EXP_DIR / "_pause_grid_test"
    out_dir.mkdir(exist_ok=True)

    print(f"Verbinde zu DWaveSampler ({qt.SOLVER_NAME})...")
    qt._BASE[0] = DWaveSampler(token=token, solver=qt.SOLVER_NAME)
    qpu_solver_name = qt._BASE[0].solver.name
    qt._A[0], qt._A[1], qt._A[2] = PENALTY     # eval_instance liest _A
    print(f"  Solver: {qpu_solver_name}")
    print(f"  Fix: cs={CS}, Penalty={PENALTY}, cycle_max_iter={CYCLE_MAX_ITER}, "
          f"runs/trial={RUNS_PER_TRIAL}, seed_base={SEED_BASE}")

    # TRAIN-Kontexte EXAKT wie im Scan (Filter an, Embedding-Auswahl 0 QPU).
    print("\n[Setup] TRAIN-Instanzen + Embedding (identisch zum Scan)...")
    A, B, M = PENALTY
    ctxs = []
    for name, rel in qt.TRAIN_INSTANCES:
        c = qt.build_ctx(name, rel, A, B, M, use_filter=True)
        if not qt.select_embedding(c):
            print(f"  [X] {name}: kein Embedding -> Abbruch")
            sys.exit(1)
        ctxs.append(c)
        print(f"  {name}: max_chain={c['max_chain']} (seed {c['embedding_seed']})")

    rows = []
    print(f"\n[Messung] {len(CANDIDATES)} Pause-Configs x {len(ctxs)} TRAIN...")
    for s, pause_us, num_reads, tag in CANDIDATES:
        params = {
            "cs_prefactor": CS,
            "anneal": {"pause": True, "anneal_s": s, "pause_us": pause_us,
                       "num_reads": num_reads},
            "cycle_max_iter": CYCLE_MAX_ITER,
            "num_reads": num_reads,
        }
        scores = []
        for c in ctxs:
            m = qt.eval_instance(c, params, RUNS_PER_TRIAL, SEED_BASE,
                                 qpu_solver_name, out_dir)
            scores.append(m["score"])
        mean_score = statistics.mean(scores)
        rows.append({"anneal_s": s, "pause_us": pause_us, "num_reads": num_reads,
                     "tag": tag, "mean_score": mean_score})
        print(f"  Pause ({s}, {pause_us}us, {num_reads}) [{tag}]: "
              f"mean_score={mean_score:+.4f}")

    rows.sort(key=lambda r: -r["mean_score"])
    winner = next(r for r in rows if r["tag"].startswith("GEWINNER"))
    print("\n" + "=" * 56)
    print("ERGEBNIS (sortiert, hoeher = besser):")
    print("=" * 56)
    for r in rows:
        mark = "  <-- bisheriger Gewinner" if r is winner else ""
        worse = "" if r is winner else (
            "  (schlechter)" if r["mean_score"] <= winner["mean_score"]
            else "  *** BESSER ALS GEWINNER ***")
        print(f"  Pause ({r['anneal_s']}, {r['pause_us']}us, {r['num_reads']}): "
              f"{r['mean_score']:+.4f}{mark}{worse}")

    any_better = any(r["mean_score"] > winner["mean_score"] for r in rows
                     if not r["tag"].startswith("GEWINNER"))
    print("\nFAZIT:", "Ein neuer Punkt ist BESSER -> Gewinner pruefen!"
          if any_better else
          "Alle neuen Punkte <= Gewinner -> Grid sauber, Gewinner robust.")

    (EXP_DIR / "pause_grid_test.json").write_text(
        json.dumps({"fixed": {"cs": CS, "penalty": PENALTY,
                              "cycle_max_iter": CYCLE_MAX_ITER,
                              "runs_per_trial": RUNS_PER_TRIAL,
                              "seed_base": SEED_BASE},
                    "results": rows, "any_better_than_winner": any_better},
                   indent=2), encoding="utf-8")
    print(f"\nGespeichert: {EXP_DIR / 'pause_grid_test.json'}")
    print(qt.qpu_budget.format_summary(qt.qpu_budget.load(qt.ROOT)))


if __name__ == "__main__":
    main()

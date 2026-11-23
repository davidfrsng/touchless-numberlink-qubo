"""Baut den gemeinsamen Datensatz aus final_experiment und cycle_static_local.

Aufruf (Repo-Root):
  python experiments/dataset/run.py --workers=12                      # alles -> results/dataset
  python experiments/dataset/run.py --test --instances=5x5_normal_v13 \
         --cycle_runs=2026-11-14_16-03-10_job228754                    # kleiner Test

Optionen:
  --out=<dir>          Ausgabe (Standard results/dataset, mit --test results/dataset_test)
  --test               Ausgabe nach results/dataset_test/<timestamp>
  --instances=a,b      nur diese Instanzen
  --cycle_runs=a,b     nur diese Zyklus-Laeufe (Standard: alle aus src/dataset/config.py)
  --workers=N          parallele Prozesse fuer die Reads
Exit-Codes: 0 ok, 3 Datenfehler (Records/Rohdaten widersprechen sich oder Feld
ohne Schema), 1 sonstiger Fehler.
"""
import argparse
import sys
import traceback
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
from dataset import config as C  # noqa: E402
from dataset.build import build  # noqa: E402
from dataset.records import DataError, UnknownField  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out")
    ap.add_argument("--test", action="store_true")
    ap.add_argument("--instances")
    ap.add_argument("--cycle_runs")
    ap.add_argument("--workers", type=int, default=1)
    a = ap.parse_args()
    if a.out:
        out = Path(a.out)
    elif a.test:
        out = C.OUT_DIRS["test"] / datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
    else:
        out = C.OUT_DIRS["main"]
    insts = a.instances.split(",") if a.instances else None
    crs = a.cycle_runs.split(",") if a.cycle_runs else None
    print(f"Datensatz-Verzeichnis: {out}", flush=True)
    try:
        build(out, cycle_runs=crs, instances=insts, workers=a.workers,
              log=lambda m: print(m, flush=True))
    except (DataError, UnknownField) as e:
        print(f"DATENFEHLER: {e}", flush=True)
        return 3
    except Exception:
        traceback.print_exc()
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())

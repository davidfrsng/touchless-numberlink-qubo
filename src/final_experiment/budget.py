"""QPU-Budget der Paper-Phase (OPEN-10, entschieden 2026-10-18).

Neues, vom Thesis-Tracker (results/qpu_budget.json) getrenntes Budget:
50 h QPU-Zeit, gueltig NUR bis einschliesslich 2026-10-31 (Ende des aktuellen
D-Wave-Vertrags). QPU wird nur noch vom Cluster aus genutzt; die Datei liegt
dort unter results/qpu_budget_paper.json (git-ignoriert, Betriebszustand).

Jeder QPU-Aufruf (final_experiment, cycle_PoC) bucht hier. Nach dem
Gueltigkeitsdatum verweigert check_valid() jeden weiteren QPU-Aufruf.
"""
from datetime import date

from .config import QPU_BUDGET_S, QPU_BUDGET_VALID_UNTIL, PAPER_BUDGET_FILE
from .io import atomic_write_json, read_json, now_iso

HISTORY_MAX = 500


class BudgetAbort(Exception):
    """Geplanter Abbruch (kein Code-Fehler): Budget reicht nicht/abgelaufen."""


def load():
    st = read_json(PAPER_BUDGET_FILE)
    if st is None:
        st = {"budget_us": int(QPU_BUDGET_S * 1e6),
              "valid_until": QPU_BUDGET_VALID_UNTIL, "consumed_us": 0,
              "num_calls": 0, "created": now_iso(), "history": []}
    return st


def check_valid(today=None):
    today = today or date.today()
    if today > date.fromisoformat(QPU_BUDGET_VALID_UNTIL):
        raise BudgetAbort(f"QPU-Budget nur bis {QPU_BUDGET_VALID_UNTIL} gueltig "
                          f"(heute {today}); neues Budget in config.py eintragen.")


def remaining_us(budget_s=None):
    """Verbleibend = Budget (Default 50 h oder --budget_s) - verbraucht."""
    st = load()
    total = budget_s * 1e6 if budget_s is not None else st["budget_us"]
    return total - st["consumed_us"]


def update(qpu_us, solver, run_dir, note=None):
    st = load()
    st["consumed_us"] += int(qpu_us)
    st["num_calls"] += 1
    st["last_call"] = now_iso()
    st["history"].append({"time": st["last_call"], "qpu_us": int(qpu_us),
                          "solver": solver, "run_dir": str(run_dir), "note": note})
    del st["history"][:-HISTORY_MAX]
    atomic_write_json(PAPER_BUDGET_FILE, st)
    return st

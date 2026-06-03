"""Globaler QPU-Verbrauchs-Tracker fuer die gesamte BA.

Schreibt nach <project_root>/results/qpu_budget.json. Jeder QPU-Run
sollte am Ende update() aufrufen, damit kumulativ verbucht wird.

Default-Budget: 1 Stunde (3.6 Mrd. us). Anpassen via BA_BUDGET_US.

Schema:
  {
    "ba_budget_us":   3600000000,
    "total_qpu_us":   ...,
    "num_calls":      ...,
    "first_call":     "ISO-timestamp",
    "last_call":      "ISO-timestamp",
    "per_solver":     {"Advantage2_system1": {"us": ..., "calls": ...}},
    "history":        [{"timestamp", "solver", "qpu_us", "num_calls",
                        "run_dir"}, ...]  # max 100 Eintraege
  }
"""
import json
from datetime import datetime
from pathlib import Path

BA_BUDGET_US = 3_600_000_000  # 1 Stunde in Mikrosekunden
HISTORY_MAX = 100


def _path(root):
    return Path(root) / "results" / "qpu_budget.json"


def load(root):
    p = _path(root)
    if not p.exists():
        return {
            "ba_budget_us": BA_BUDGET_US,
            "total_qpu_us": 0,
            "num_calls": 0,
            "first_call": None,
            "last_call": None,
            "per_solver": {},
            "history": [],
        }
    return json.loads(p.read_text(encoding="utf-8"))


def update(root, qpu_us, solver_name, run_dir=None, num_calls=1,
           timestamp=None):
    """Addiert qpu_us aufs Total, aktualisiert per-solver-Tally,
    haengt History-Eintrag an. Atomic via tmp+replace."""
    p = _path(root)
    p.parent.mkdir(parents=True, exist_ok=True)
    state = load(root)
    now = timestamp or datetime.now().isoformat(timespec="seconds")
    state["total_qpu_us"] += int(qpu_us)
    state["num_calls"] += int(num_calls)
    if state["first_call"] is None:
        state["first_call"] = now
    state["last_call"] = now
    s = state["per_solver"].setdefault(
        solver_name, {"us": 0, "calls": 0})
    s["us"] += int(qpu_us)
    s["calls"] += int(num_calls)
    state["history"].append({
        "timestamp": now,
        "solver": solver_name,
        "qpu_us": int(qpu_us),
        "num_calls": int(num_calls),
        "run_dir": str(run_dir) if run_dir else None,
    })
    if len(state["history"]) > HISTORY_MAX:
        state["history"] = state["history"][-HISTORY_MAX:]
    tmp = p.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(state, indent=2), encoding="utf-8")
    tmp.replace(p)
    return state


def format_summary(state):
    """Eine Zeile fuer Konsolen-Ausgabe."""
    used = state["total_qpu_us"]
    limit = state["ba_budget_us"]
    pct = used / limit * 100 if limit else 0.0
    rem = limit - used
    return (f"BA-QPU-Budget: {used/1000:.2f} ms / "
            f"{limit/1e6:.0f} s verbraucht "
            f"({pct:.4f}%, Rest {rem/1e6:.2f} s)")

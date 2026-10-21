"""Phase `estimate` (Abschnitt 10): QPU-Budget-Schaetzung (Dry Run, 0 QPU).

Pro einbettbarer (Instanz, Encoding): erwartete QPU-Zugriffszeit pro Aufruf aus
dem Timing-Modell des Solvers (estimate_qpu_access_time) mit der Qubit-Zahl
des gecachten Embeddings, mal Anzahl Runs. Abbruch, wenn
1.5 x Schaetzung > verbleibendes Budget. Zusaetzlich werden die
Sampling-Parameter gegen die Solver-Properties geprueft.
"""
from . import budget
from .budget import BudgetAbort  # noqa: F401  (von run.py genutzt)
from .config import ANNEALING_TIMES_US, QA_NUM_READS, BUDGET_SAFETY


def per_call_us(base, mock, physical_qubits, annealing_time_us):
    """Geschaetzte QPU-Zugriffszeit (us) eines Aufrufs."""
    if not mock:
        try:
            return float(base.solver.estimate_qpu_access_time(
                num_qubits=physical_qubits, num_reads=QA_NUM_READS,
                annealing_time=annealing_time_us)), "solver.estimate_qpu_access_time"
        except Exception:
            pass
    # Fallback (Mock): Programmierung + reads x (Anneal + Readout + Delay)
    return 15000.0 + QA_NUM_READS * (annealing_time_us + 150.0 + 21.0), "fallback_model"


def check_parameters(props, worst_call_us):
    problems = []
    lo, hi = props.get("annealing_time_range", [0, float("inf")])
    for t in ANNEALING_TIMES_US:
        if not lo <= t <= hi:
            problems.append(f"annealing_time {t} ausserhalb {lo}-{hi}")
    lo, hi = props.get("num_reads_range", [1, float("inf")])
    if not lo <= QA_NUM_READS <= hi:
        problems.append(f"num_reads {QA_NUM_READS} ausserhalb {lo}-{hi}")
    rng = props.get("problem_run_duration_range")
    if rng and worst_call_us > rng[1]:
        problems.append(f"geschaetzte Aufrufdauer {worst_call_us:.0f} us > "
                        f"problem_run_duration_range max {rng[1]}")
    return problems


def remaining_budget_us(budget_s=None):
    """Verbleibendes Paper-Budget (50 h bis 31.10. oder --budget_s)."""
    return budget.remaining_us(budget_s)


def estimate(blocks, base, mock, num_runs, budget_s=None):
    """blocks: [(instance_id, encoding, physical_qubits)] der einbettbaren
    Kombinationen; jede laeuft mit jeder Annealing-Zeit. -> budget_estimate"""
    rows, total = [], 0.0
    method = None
    for iid, enc, q in blocks:
        for t in ANNEALING_TIMES_US:
            call, method = per_call_us(base, mock, q, t)
            rows.append({"instance": iid, "encoding": enc, "annealing_time_us": t,
                         "physical_qubits": q, "per_call_us": call,
                         "block_us": call * num_runs})
            total += call * num_runs
    worst = max((r["per_call_us"] for r in rows), default=0.0)
    problems = check_parameters(base.properties, worst)
    if not mock:
        try:
            budget.check_valid()
        except BudgetAbort as e:
            problems.append(str(e))
    remaining = None if mock else remaining_budget_us(budget_s)
    out = {"method": method, "num_runs": num_runs, "num_calls": len(rows) * num_runs,
           "total_us": total, "total_s": total / 1e6,
           "safety_factor": BUDGET_SAFETY,
           "remaining_us": remaining,
           "budget_source": ("mock" if mock else
                             "--budget_s" if budget_s is not None else
                             "results/qpu_budget_paper.json (50 h bis 2026-10-31)"),
           "parameter_problems": problems, "blocks": rows,
           "note": "CEGAR-Zusatziterationen nicht eingerechnet "
                   "(auf dem Benchmark per SAT-Census ausgeschlossen)"}
    out["abort_reason"] = None
    if problems:
        out["abort_reason"] = "; ".join(problems)
    elif remaining is not None and BUDGET_SAFETY * total > remaining:
        out["abort_reason"] = (f"Budget reicht nicht: {BUDGET_SAFETY} x "
                               f"{total / 1e6:.1f} s > {remaining / 1e6:.1f} s "
                               f"verbleibend")
    return out

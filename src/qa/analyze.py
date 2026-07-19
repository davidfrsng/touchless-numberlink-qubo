"""Mathematische Auswertung eines QA-Solver-Laufs.

analyze_runs(runs, best_energy_overall) erwartet die Liste der Per-Run-Dicts
aus run.py und gibt ein Dictionary mit deskriptiver Statistik fuer Energie,
Zeit, Erfolg, Chain-Quality und Constraint-Verletzungen zurueck.

Verwendete Kennzahlen:
  - Energie:   min, max, mean, median, std, q25/q75, IQR, CI95,
               optimality_gap_mean, ground_state_probability
  - Zeit:      mean/median/min/max/std/CI95 fuer wall und QPU, TTS_99
  - Erfolg:    success_rate, ground_state_probability
  - Chains:    mean chain_break_fraction (best/mean/max)
  - Violations: mean/total pro Kategorie, # Runs mit Kategorie>0
"""
import math
import statistics
from collections import Counter

from benchmark_stats import quantile, ci95, tts_99


_EPS = 1e-6


def _energy_stats(energies, best_overall):
    n = len(energies)
    e_min = min(energies)
    e_max = max(energies)
    mean = statistics.mean(energies)
    median = statistics.median(energies)
    std = statistics.stdev(energies) if n > 1 else 0.0
    var = statistics.variance(energies) if n > 1 else 0.0
    q25 = quantile(energies, 0.25)
    q75 = quantile(energies, 0.75)
    iqr = q75 - q25
    n_at_best = sum(1 for e in energies if abs(e - best_overall) < _EPS)
    p_gs = n_at_best / n
    histogram = dict(Counter(round(e, 6) for e in energies))
    return {
        "n": n,
        "best": e_min,
        "worst": e_max,
        "mean": mean,
        "median": median,
        "std": std,
        "variance": var,
        "range": e_max - e_min,
        "q25": q25,
        "q75": q75,
        "iqr": iqr,
        "ci95_mean": ci95(energies),
        "optimality_gap_mean": mean - best_overall,
        "optimality_gap_worst": e_max - best_overall,
        "ground_state_count": n_at_best,
        "ground_state_probability": p_gs,
        "histogram_energy_to_count": histogram,
        "all_energies": list(energies),
    }


def _time_stats(values, label):
    n = len(values)
    mean = statistics.mean(values)
    median = statistics.median(values)
    std = statistics.stdev(values) if n > 1 else 0.0
    return {
        f"{label}_mean": mean,
        f"{label}_median": median,
        f"{label}_min": min(values),
        f"{label}_max": max(values),
        f"{label}_std": std,
        f"{label}_sum": sum(values),
        f"{label}_ci95_mean": ci95(values),
    }


def _success_stats(runs, p_gs, mean_wall):
    n = len(runs)
    valid = sum(1 for r in runs if r["valid"])
    success_rate = valid / n
    # Wilson 95% Score-Intervall fuer success_rate (robuster als Normal-Approx)
    z = 1.96
    if n > 0:
        center = (success_rate + z * z / (2 * n)) / (1 + z * z / n)
        half = (z * math.sqrt(success_rate * (1 - success_rate) / n
                              + z * z / (4 * n * n))) / (1 + z * z / n)
        wilson = [max(0.0, center - half), min(1.0, center + half)]
    else:
        wilson = None
    return {
        "total_runs": n,
        "valid_runs": valid,
        "invalid_runs": n - valid,
        "success_rate": success_rate,
        "success_rate_ci95_wilson": wilson,
        "ground_state_probability": p_gs,
        # TTS_99 aus der verifizierten success_rate (BA-Definition eq:tts),
        # nicht aus der read-level Grundzustandsrate p_gs.
        "tts_99_wall_seconds": tts_99(mean_wall, success_rate),
    }


def _chain_stats(runs):
    cbf_best = [r["chain_break_fraction_best"] for r in runs]
    cbf_mean = [r["chain_break_fraction_mean"] for r in runs]
    cbf_max = [r["chain_break_fraction_max"] for r in runs]
    return {
        "mean_chain_break_fraction_best": statistics.mean(cbf_best),
        "mean_chain_break_fraction_mean": statistics.mean(cbf_mean),
        "mean_chain_break_fraction_max": statistics.mean(cbf_max),
        "max_chain_break_fraction_seen": max(cbf_max) if cbf_max else 0.0,
    }


def _violation_stats(runs):
    n = len(runs)
    total = Counter()
    runs_with = Counter()
    for r in runs:
        for k, v in r["violation_categories"].items():
            total[k] += v
            if v > 0:
                runs_with[k] += 1
    categories = ["coverage", "endpoint", "degree", "cycle", "other"]
    mean_total = statistics.mean(r["n_violations"] for r in runs)
    return {
        "mean_violations_per_run": mean_total,
        "total_violations": sum(r["n_violations"] for r in runs),
        "by_category_total": {k: total.get(k, 0) for k in categories},
        "runs_with_category": {k: runs_with.get(k, 0) for k in categories},
        "runs_with_category_fraction": {
            k: runs_with.get(k, 0) / n for k in categories
        },
    }


def analyze_runs(runs, best_energy_overall):
    """Hauptfunktion - liefert vollstaendige mathematische Auswertung."""
    if not runs:
        return {"error": "no runs to analyze"}

    energies = [r["energy"] for r in runs]
    walls = [r["wall_seconds"] for r in runs]
    qpu_us = [r["qpu_access_us"] for r in runs]

    energy = _energy_stats(energies, best_energy_overall)
    p_gs = energy["ground_state_probability"]
    mean_wall = statistics.mean(walls)

    return {
        "energy": energy,
        "wall_time_seconds": _time_stats(walls, "wall_seconds"),
        "qpu_time_us": _time_stats(qpu_us, "qpu_us"),
        "success": _success_stats(runs, p_gs, mean_wall),
        "chain_quality": _chain_stats(runs),
        "violations": _violation_stats(runs),
    }

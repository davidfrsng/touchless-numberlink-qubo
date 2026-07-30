"""Solver-agnostische Benchmark-Statistik.

Wird von allen *_solver_experiment.py geteilt (SA, QA, Tabu, …).

  classify_violation(msg)     → "coverage" | "endpoint" | "degree" | "cycle" | "other"
  quantile(xs, q)             → q-Quantil (linear interpoliert)
  ci95(values)                → 95%-Konfidenzintervall des Mittels (Z=1.96)
  tts_99(mean_run_secs, p_gs) → Time-to-Solution bei 99% Konfidenz
"""
import math
import statistics


def classify_violation(msg):
    """Kategorisiert eine Verifier-Meldung. Erkennt beide Schreibweisen
    (sa_solver_easy.verify und solution_verifier.verify)."""
    if "MEHRERE Farben" in msg or "ohne Farbe" in msg:
        return "coverage"
    # Grad zuerst pruefen: die Grad-Meldung an einer Terminal-Zelle beginnt
    # ebenfalls mit "Endpunkt (", enthaelt aber zusaetzlich "Nachbarn".
    if "Nachbarn" in msg and "erwartet" in msg:
        return "degree"
    if "Endpunkt (" in msg and "erwartet" in msg:
        return "endpoint"
    if "Zyklus/Disconnect" in msg:
        return "cycle"
    return "other"


def categorize_violations(violations):
    """Zaehlt Verifier-Meldungen nach Kategorie (coverage/endpoint/degree/
    cycle/other) via classify_violation. Rueckgabe: dict mit den fuenf
    Kategorien als Schluessel."""
    cats = {"coverage": 0, "endpoint": 0, "degree": 0, "cycle": 0, "other": 0}
    for v in violations:
        k = classify_violation(v)
        cats[k] = cats.get(k, 0) + 1
    return cats


def quantile(xs, q):
    s = sorted(xs)
    if not s:
        return None
    pos = (len(s) - 1) * q
    lo, hi = math.floor(pos), math.ceil(pos)
    if lo == hi:
        return s[lo]
    return s[lo] + (s[hi] - s[lo]) * (pos - lo)


def ci95(values):
    n = len(values)
    if n < 2:
        return None
    mean = statistics.mean(values)
    half = 1.96 * statistics.stdev(values) / math.sqrt(n)
    return [mean - half, mean + half]


def tts_99(mean_run_seconds, p_gs):
    """TTS bei 99% Konfidenz: t · ln(0.01) / ln(1 − p_gs).
    p_gs=1 → ein Run reicht; p_gs=0 → unendlich (None)."""
    if p_gs >= 1.0:
        return mean_run_seconds
    if p_gs <= 0.0:
        return None
    return mean_run_seconds * math.log(0.01) / math.log(1.0 - p_gs)

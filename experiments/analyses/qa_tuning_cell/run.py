"""QA-Hyperparameter-Tuning mit Generalisierung (cell-Encoding, reines forward QA).

Kein Reverse Annealing. Tunt auf einem TRAIN-Satz Instanzen (gemittelte
Zielmetrik) und MISST anschliessend dieselbe Config auf einem disjunkten
TEST-Satz - sonst misst man nur Overfitting auf eine einzelne Instanz.

Getunte Knoepfe (QPU-Scan, nicht-monoton): Chain-Strength (cs_prefactor) und
die GEKOPPELTE Achse Anneal-Zeit x num_reads (Trade-off bei ~fester Anneal-Zeit:
langsam-wenige reads vs schnell-viele reads, plus forward-Pause). num_reads wird
also MITGETUNT (problemabhaengige Wechselwirkung mit der Anneal-Zeit), nicht fix.
KLASSISCH (0 QPU, staerkster Hebel): Embedding pro Instanz nach kleinstem
emb_score = max_chain + 0.5*std(Kettenlaengen) (Einheitlichkeit). CEGAR-Kappe
dynamisch: flach im Scan (Default 2), tief in der finalen Bestaetigung (Default 5)
- bricht dank dynamischem CEGAR trotzdem frueh ab.
Strafparameter sind instanzuebergreifend gleich und werden NICHT getunt - sie
kommen aus dem Experiment penalty_tuning_cell (neuester Lauf in results/) oder
via --A/--B/--M. Es gibt KEINEN Default.

Algorithmus (dependency-frei): gestaffeltes Coordinate Descent. Reihenfolge ist
fix und begruendet (siehe SEARCH_DIMS / summary.json). Gekoppelte Achsen
(cs x anneal) werden optional in einer 2. Verfeinerungsrunde (--refine=true)
erneut gescannt.

Zielmetrik (read-level, KONTINUIERLICH - kein Schwellensprung):
  p_gs = Anteil reads mit Energie ~ theo_min (Grundzustands-Trefferrate).
  resid = (<E>_reads - theo_min)/|theo_min|  (normierte Residual-Energie >=0,
          monoton mit der Zielenergie, da Penalties fix -> vergleichbar).
  score_instanz = p_gs - RESID_ALPHA * resid
  -> leichte Instanz: p_gs dominiert (resid~0); harte: -resid dominiert (p_gs=0).
     Eine durchgehende Funktion, robust gegen Einzel-Read-Rauschen.
  Tuning-Objective = Mittel der score_instanz ueber alle TRAIN-Instanzen.

HARTES QPU-Budget: max budget_s reine QPU (Default 800 = ~13 min). Vorab
geschaetzt + geloggt; Scans stoppen bei 85% (Rest fuer Bestaetigung). Gate auf
konservativer Schaetzung (SRT-Composite meldet QPU-Zeit als 0). Wallzeit egal.

Aufruf:
  python run.py [--no-filter] [--budget_s=800] [--runs_per_trial=5]
                [--num_final=5] [--refine=true]
                [--scan_cycle_max_iter=2] [--final_cycle_max_iter=5]
                [--resid_alpha=1.0] [--A=2 --B=1 --M=4]
                [--skip_scan=true ...]  (Phase 1 ueberspringen, CLI-Config nutzen)

Outputs (results/qa_tuning_cell/_generalization/<timestamp>/):
  - summary.json   (beste Config, TRAIN-/TEST-Resultate, Reihenfolge+Begruendung,
                    Seeds, Budget, Fallback-Doku, komplette Such-Historie)
  - analysis.json  (analyze_runs je Instanz, TRAIN+TEST)
  - qa_tuning_<instanz>.png  (beste Loesung je Instanz unter der besten Config)
"""
import sys
import os
import json
import time
import statistics
from datetime import datetime, date
from functools import partial
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent.parent
SRC = ROOT / "src"
sys.path.insert(0, str(SRC / "sa"))
sys.path.insert(0, str(SRC / "sat"))
sys.path.insert(0, str(SRC / "qa"))
sys.path.insert(0, str(SRC / "heuristics"))
sys.path.insert(0, str(SRC))
sys.path.insert(0, str(ROOT / "experiments" / "analyses" / "solution_verifier"))

from dotenv import load_dotenv  # noqa: E402
load_dotenv(ROOT / ".env")

import networkx as nx  # noqa: E402
from dwave.system import DWaveSampler  # noqa: E402
from dwave.embedding.chain_strength import (  # noqa: E402
    uniform_torque_compensation)
from minorminer import find_embedding  # noqa: E402

from sa_solver_easy import load_instance  # noqa: E402
from qubo import (  # noqa: E402
    build_bqm_fixed, theoretical_min_energy, reference_solution)
from sampling import solve_run_penalty, build_schedule  # noqa: E402
from solution_verifier import verify  # noqa: E402
from visualize import draw_instance  # noqa: E402
from analyze import analyze_runs  # noqa: E402
from benchmark_stats import categorize_violations, tts_99  # noqa: E402
from preprocessing import (  # noqa: E402
    endpoint_color_filter, manhattan_distance_filter,
    degree_consistency_filter)
from experiment_utils import parse_cli, latest_best_penalty  # noqa: E402
import qpu_budget  # noqa: E402

ENCODING = "cell"
SOLVER_NAME = "Advantage2_system1"
GS_EPS = 0.5

# Strafparameter (GETUNTER Pfad) sind instanzuebergreifend gleich und werden in
# DIESEM Script NICHT getunt. Sie kommen aus dem Experiment penalty_tuning_cell
# (neuester Lauf in results/penalty_tuning_cell/) oder via --A/--B/--M. KEIN Default.
#
# Die BASELINE nutzt BEWUSST ANDERE Penalties: die strikte theoretische Schranke
# (A > 20B, M > 4B; kleinste Ganzzahl bei B=1 -> A=21, M=5), identisch zum
# Baseline-Modell sat_sa_qa_cell_baseline. Baseline und Getunt haben damit ein
# UNTERSCHIEDLICHES QUBO - das ist zulaessig, weil der Vergleich ueber TTS_99 /
# success_rate laeuft (ergebnisbasiert via verify(), penalty-unabhaengig), NICHT
# ueber rohe Energien. Das Embedding ist trotzdem identisch (Penalties aendern
# nur Koeffizienten-Werte, nicht die QUBO-Topologie).
BASELINE_PENALTY = (21.0, 1.0, 5.0)

# Disjunkte Saetze: auf TRAIN wird getunt, auf TEST nur gemessen (Generalisierung).
# Ausgewaehlt per instance_audit (max_chain primaer, SA-Erfolg sekundaer): jeder
# Satz spannt loesbar / mittel / hart ab.
TRAIN_INSTANCES = [
    ("4x4_v1", "data/4x4/normal/v1.py"),    # leicht-mittel (chain 2, SA 22%)
    ("6x6_v6", "data/6x6/normal/v6.py"),    # leicht-mittel (chain 2, SA 38%)
    ("5x5_v5", "data/5x5/normal/v5.py"),    # mittel        (chain 4, SA 8.5%)
    ("6x6_v5", "data/6x6/normal/v5.py"),    # hart-Anker    (chain 9, SA 0%)
]
TEST_INSTANCES = [
    ("5x5_v1", "data/5x5/normal/v1.py"),    # mittel        (chain 3, SA 34%)
    ("6x6_v4", "data/6x6/normal/v4.py"),    # mittel        (chain 3, SA 21%)
    ("5x5_v4", "data/5x5/normal/v4.py"),    # mittel        (chain 4, SA 4.2%)
    ("5x5_v3", "data/5x5/normal/v3.py"),    # mittel-schwer (chain 5, SA 2.3%)
    ("6x6_v13", "data/6x6/normal/v13.py"),  # schwer        (chain 6, SA 0.5%)
    ("6x6_v3", "data/6x6/normal/v3.py"),    # hart          (chain 9, SA 0%)
]

# Embedding wird NICHT per QPU gescannt: Embedding-Qualitaet (max_chain_length)
# ist laut Doku der #1-Hebel und KLASSISCH messbar (0 QPU). Pro Instanz wird aus
# diesen Seeds das Embedding mit kleinster max_chain_length gewaehlt.
EMBEDDING_SEEDS = [42, 0, 1, 7, 13]
# Seed des Baseline-Embeddings (single shot, wie sat_sa_qa_cell_baseline). Muss in
# EMBEDDING_SEEDS enthalten sein, damit es im select_embedding-Scan mitberechnet wird.
BASELINE_EMBEDDING_SEED = 42

# CEGAR dynamisch (Obergrenze, bricht ab sobald zyklenfrei): flache Kappe im
# Scan (Zyklen interagieren kaum mit cs/anneal -> spart QPU), tiefere Kappe in
# der Bestaetigung.
FIXED_NUM_READS = 2000       # Referenz/Baseline-reads (Trade-off-Achse variiert)
SCAN_CYCLE_MAX_ITER = 2
FINAL_CYCLE_MAX_ITER = 5

# Gewicht der normierten Residual-Energie in der kontinuierlichen Zielmetrik
# score = p_gs - RESID_ALPHA * resid. p_gs in [0,1], resid typ. 0..0.6.
# alpha=1.0 -> beide Komponenten etwa gleich gewichtet, kein Schwellensprung.
RESID_ALPHA = 1.0

# Embedding-Auswahl: gewichtete Summe aus max_chain_length und der STREUUNG
# (std) der Kettenlaengen. emb_score = max_chain + EMBED_STD_WEIGHT*std,
# minimiert. max_chain bleibt dominanter Term (#1-Hebel laut Doku); bei ~gleichem
# max_chain gewinnt das gleichmaessigere Embedding (weniger schwache lange
# Einzelketten -> robustere, einheitlichere Chain-Strength).
EMBED_STD_WEIGHT = 0.5

# Anneal x num_reads als GEKOPPELTE Trade-off-Achse (problemabhaengig, laut Doku
# wechselwirkend): jeder Kandidat haelt das ANNEAL-ZEIT-Budget anneal_us*num_reads
# ~ konstant (Referenz 40000 = 2000 reads x 20us) und variiert nur die Aufteilung
# "langsam-wenige reads" <-> "schnell-viele reads". Das isoliert die Physik-Frage
# (lange adiabatische Evolution vs. mehr Sampling) von "einfach mehr reads".
# HINWEIS QPU: wegen des ~145us/read-Overheads ist die QPU-ZEIT pro Kandidat NICHT
# gleich (schnell-viele kostet mehr); das Budget-Gate schaetzt jeden Kandidaten
# einzeln und stoppt rechtzeitig. num_reads-Intervall implizit [250, 4000].
ANNEAL_TIME_BUDGET_US = 40000.0
ANNEAL_READS_CANDIDATES = [
    # forward standard: (anneal_us, num_reads) entlang der Iso-Anneal-Zeit-Kurve.
    {"pause": False, "annealing_time_us": 10,  "num_reads": 4000},
    {"pause": False, "annealing_time_us": 20,  "num_reads": 2000},
    {"pause": False, "annealing_time_us": 50,  "num_reads": 800},
    {"pause": False, "annealing_time_us": 100, "num_reads": 400},
    {"pause": False, "annealing_time_us": 200, "num_reads": 250},
    # forward Pause-and-Quench (Verweilen am Spektral-Gap), reads passend skaliert.
    {"pause": True, "anneal_s": 0.3, "pause_us": 100, "num_reads": 285},
    {"pause": True, "anneal_s": 0.4, "pause_us": 100, "num_reads": 285},
    {"pause": True, "anneal_s": 0.4, "pause_us": 200, "num_reads": 250},
]
SEARCH_DIMS = [
    ("cs_prefactor", [0.6, 0.8, 1.0, 1.2, 1.4]),
    ("anneal", ANNEAL_READS_CANDIDATES),
]
DIM_RATIONALE = {
    "cs_prefactor": "Chain-Strength haelt die Chains zusammen; nicht-monotoner "
                    "Sweet Spot. cbf war niedrig (0.3-0.6%) -> Spielraum nach "
                    "unten; Gewinner lag am unteren Rand (1.2), daher Scan nach "
                    "unten erweitert [0.6-1.4]. Vor der Anneal-Feinabstimmung "
                    "grob lokalisieren.",
    "anneal": "Gekoppelte Achse Anneal-Zeit x num_reads (Trade-off bei ~fester "
              "Anneal-Zeit): langsam-wenige reads vs schnell-viele reads, plus "
              "forward-Pause am Gap. Laut Doku problemabhaengig und mit "
              "cs_prefactor gekoppelt -> gemeinsam, nicht monoton.",
}
DEFAULT_PARAMS = {
    "cs_prefactor": 1.6,
    "anneal": {"pause": False, "annealing_time_us": 20,
               "num_reads": FIXED_NUM_READS},
    "cycle_max_iter": SCAN_CYCLE_MAX_ITER,  # Scan-Kappe; final wird hochgesetzt
    "num_reads": FIXED_NUM_READS,   # Fallback fuer Schaetzungen (Achse traegt eigene)
}

# QPU-Schaetzmodell (kalibriert: ~16 ms Programmierung + ~145 us/read + Anneal).
PROG_US = 16000.0
PER_READ_OVERHEAD_US = 145.0


def est_qpu_us(num_reads, anneal_us):
    return PROG_US + num_reads * (anneal_us + PER_READ_OVERHEAD_US)


def _anneal_us_of(anneal):
    if anneal["pause"]:
        return 40.0 + anneal["pause_us"]
    return float(anneal["annealing_time_us"])


def _num_reads_of(params):
    """num_reads kommt aus dem (anneal x reads)-Kandidaten; Fallback auf das
    top-level num_reads (Schaetzungen/Baseline)."""
    return params["anneal"].get("num_reads",
                                params.get("num_reads", FIXED_NUM_READS))


def est_config_qpu_us(params, runs_per_trial, n_instances):
    per_call = est_qpu_us(_num_reads_of(params), _anneal_us_of(params["anneal"]))
    return n_instances * runs_per_trial * params["cycle_max_iter"] * per_call


def build_sample_kwargs(params):
    sk = {}
    anneal = params["anneal"]
    if anneal["pause"]:
        sk["anneal_schedule"] = build_schedule(False, anneal["anneal_s"],
                                               anneal["pause_us"])
    else:
        sk["annealing_time"] = anneal["annealing_time_us"]
    # cs_prefactor=None -> chain_strength NICHT setzen = D-Wave-Standard (wie das
    # Baseline-Modell sat_sa_qa_cell_baseline). Sonst uniform_torque(prefactor).
    if params.get("cs_prefactor") is not None:
        sk["chain_strength"] = partial(uniform_torque_compensation,
                                       prefactor=params["cs_prefactor"])
    sk["num_reads"] = _num_reads_of(params)
    return sk


def params_key(params):
    a = params["anneal"]
    a_key = (("pause", a["anneal_s"], a["pause_us"]) if a["pause"]
             else ("std", a["annealing_time_us"]))
    return (params["cs_prefactor"], a_key,
            params["cycle_max_iter"], _num_reads_of(params))


def read_metrics(energies, occurrences, theo_min):
    """read-level p_gs + normierte Residual-Energie aus einer Sample-Verteilung."""
    if not energies:
        return 0.0, None
    tot = sum(occurrences)
    if tot == 0:
        return 0.0, None
    gs = sum(n for e, n in zip(energies, occurrences) if e <= theo_min + GS_EPS)
    mean_e = sum(e * n for e, n in zip(energies, occurrences)) / tot
    resid = (mean_e - theo_min) / abs(theo_min) if theo_min != 0 else mean_e - theo_min
    return gs / tot, resid


def build_ctx(name, rel_path, A, B, M, use_filter):
    """Pro Instanz: Filter, BQM, theo_min, Source-Graph, Embedding-Cache."""
    path = str(ROOT / rel_path)
    inst = load_instance(path)
    if use_filter:
        allowed = endpoint_color_filter(inst)
        allowed = manhattan_distance_filter(inst, allowed)
        allowed = degree_consistency_filter(inst, allowed)
    else:
        allowed = None
    bqm = build_bqm_fixed(inst, encoding=ENCODING, A=A, B=B, M=M, allowed=allowed)
    # ref_sol haengt NICHT von A/B/M ab (SAT-Loesung der Instanz) -> einmal
    # cachen. theo_min haengt ueber das BQM von der Penalty-Skala ab.
    ref = reference_solution(inst)
    theo_min = (theoretical_min_energy(bqm, inst, ENCODING, ref, allowed)
                if ref is not None else None)
    # theo_min des BASELINE-QUBOs (andere Penalty-Skala) - fuer p_gs/Residual des
    # Baseline-Passes. Embedding wird NICHT neu gebaut (gleiche Topologie).
    bA, bB, bM = BASELINE_PENALTY
    bqm_base = build_bqm_fixed(inst, encoding=ENCODING, A=bA, B=bB, M=bM,
                               allowed=allowed)
    theo_min_baseline = (theoretical_min_energy(bqm_base, inst, ENCODING, ref,
                                                allowed) if ref is not None else None)
    source = nx.Graph()
    source.add_nodes_from(bqm.variables)
    source.add_edges_from(bqm.quadratic.keys())
    return {
        "name": name, "path": path, "inst": inst, "allowed": allowed,
        "bqm": bqm, "theo_min": theo_min, "theo_min_baseline": theo_min_baseline,
        "ref_sol": ref, "source": source,
        "embedding": None, "embedding_seed": None, "max_chain": None,
        "chain_std": None, "emb_score": None, "emb_qubits": None,
        # Baseline-Embedding: Seed 42, single shot (wie sat_sa_qa_cell_baseline).
        "embedding_baseline": None, "max_chain_baseline": None,
    }


def select_embedding(ctx):
    """KLASSISCH (0 QPU): aus EMBEDDING_SEEDS das Embedding mit dem kleinsten
    emb_score = max_chain + EMBED_STD_WEIGHT*std(Kettenlaengen) waehlen.
    max_chain (staerkster Erfolgs-Praediktor laut Doku) dominiert, die
    std-Streuung bevorzugt bei ~gleichem max_chain das EINHEITLICHERE Embedding
    (weniger schwache lange Einzelketten). qubits nur als Tie-Break. Setzt ctx
    in-place."""
    best = None
    for seed in EMBEDDING_SEEDS:
        emb = find_embedding(ctx["source"], _BASE[0].edgelist, tries=20,
                             chainlength_patience=10, random_seed=seed)
        if not emb or (set(ctx["bqm"].variables) - set(emb)):
            continue
        lens = [len(v) for v in emb.values()]
        max_chain = max(lens)
        std = statistics.pstdev(lens) if len(lens) > 1 else 0.0
        qubits = sum(lens)
        score = max_chain + EMBED_STD_WEIGHT * std
        if best is None or (score, qubits) < (best[2], best[4]):
            best = (emb, seed, score, max_chain, qubits, std)
        # Seed 42 = exakt das Baseline-Embedding (single shot, gleiche
        # find_embedding-Parameter wie sat_sa_qa_cell_baseline).
        if seed == BASELINE_EMBEDDING_SEED:
            ctx["embedding_baseline"] = emb
            ctx["max_chain_baseline"] = max_chain
    if best is not None:
        ctx["embedding"], ctx["embedding_seed"] = best[0], best[1]
        ctx["emb_score"], ctx["max_chain"] = round(best[2], 3), best[3]
        ctx["emb_qubits"], ctx["chain_std"] = best[4], round(best[5], 3)
    return ctx["embedding"] is not None


# Globale, durch main() gesetzte Zustaende (Sampler, Budget, Kalibrierung).
_BASE = [None]
_A = [3.0, 1.0, 5.0]
_QPU_EST = [0.0]
_QPU_MEAS = [0.0]
_CALIB = [None]   # (gemessen_us, geschaetzt_us) des ersten QPU-Calls
_RUN_SEEDS = {"train_base": 42, "final_base": 100}


def eval_instance(ctx, params, runs_per_trial, seed_base, qpu_solver_name,
                  run_dir, collect_solution=False, penalty=None,
                  theo_min_override=None, embedding_override=None):
    """RUNS_PER_TRIAL reine forward-QA-Laeufe auf EINER Instanz. Gibt Metriken
    (p_gs read-level, Residual-Energie, Erfolgsrate, Verstoesse) + optional
    Runs/Bestloesung zurueck. p_gs/Residual aus der READ-Verteilung der ersten
    CEGAR-Iteration (Basis-QUBO). penalty/theo_min_override/embedding_override
    erlauben den Baseline-Pass mit ABWEICHENDEN Penalties (theoretische Schranke)
    und dem Seed-42-Embedding - exakt wie das Baseline-Modell sat_sa_qa."""
    A, B, M = penalty if penalty is not None else _A
    emb = embedding_override if embedding_override is not None else ctx["embedding"]
    if emb is None:
        return {"score": -1e9, "p_gs": 0.0, "resid": None, "success_rate": 0.0,
                "mean_violations": 1e9, "runs": [], "best_solution": None,
                "best_energy": float("inf"), "embed_failed": True}
    sk = build_sample_kwargs(params)
    inst, allowed = ctx["inst"], ctx["allowed"]
    theo_min = theo_min_override if theo_min_override is not None else ctx["theo_min"]
    runs, reads_gs, reads_tot, e_weighted = [], 0, 0, 0.0
    best_e, best_sol = float("inf"), None
    for r in range(runs_per_trial):
        t0 = time.time()
        # QPU-Call mit Retry: transiente Cloud-/Netzwerkfehler duerfen den
        # ganzen Lauf NICHT killen (sonst ist verbrauchte QPU-Zeit verloren).
        res = None
        for attempt in range(1, 4):
            try:
                res = solve_run_penalty(inst, ENCODING, A, B, M, allowed,
                                        _BASE[0], emb, sk, A,
                                        params["cycle_max_iter"], seed_base + r)
                break
            except Exception as e:
                print(f"      [!] QPU-Call fehlgeschlagen (Versuch {attempt}/3, "
                      f"{ctx['name']} run {r+1}): {type(e).__name__}: {e}",
                      flush=True)
                time.sleep(3 * attempt)
        if res is None:
            print(f"      [!] Run {r+1} ({ctx['name']}) nach 3 Versuchen "
                  f"uebersprungen.", flush=True)
            continue
        wall = time.time() - t0
        # QPU-Kalibrierung: erster Nicht-SRT-Call (gemessene Zeit verfuegbar)
        if _CALIB[0] is None and res["qpu_us"] > 0:
            est = est_qpu_us(_num_reads_of(params), _anneal_us_of(params["anneal"]))
            _CALIB[0] = (res["qpu_us"], est)
        _QPU_MEAS[0] += res["qpu_us"]
        qpu_budget.update(ROOT, res["qpu_us"], qpu_solver_name, run_dir,
                          num_calls=res.get("cycle_iterations") or 1)
        sol = res["solution"]
        viol = verify(inst, sol)
        runs.append({
            "run_index": r + 1, "energy": res["energy"], "wall_seconds": wall,
            "qpu_access_us": res["qpu_us"],
            "chain_break_fraction_best": res["cbf_best"],
            "chain_break_fraction_mean": res["cbf_mean"],
            "chain_break_fraction_max": res["cbf_max"],
            "num_reads_effective": res["num_reads_effective"],
            "valid": len(viol) == 0, "n_violations": len(viol),
            "violation_categories": categorize_violations(viol),
            "cycle_iterations": res.get("cycle_iterations"),
            "repaired_by_sat": False,
        })
        fe, fo = res.get("first_iter_energies"), res.get("first_iter_occurrences")
        if fe:
            tot = sum(fo)
            reads_tot += tot
            reads_gs += sum(n for e, n in zip(fe, fo) if e <= theo_min + GS_EPS)
            e_weighted += sum(e * n for e, n in zip(fe, fo))
        if res["energy"] < best_e:
            best_e, best_sol = res["energy"], sol
    if not runs:
        # Alle Runs fehlgeschlagen -> neutrale, schlechte Bewertung statt Crash.
        out = {"score": -1e9, "p_gs": 0.0, "resid": None, "success_rate": 0.0,
               "mean_violations": 1e9, "best_energy": float("inf"),
               "embed_failed": False, "all_runs_failed": True}
        if collect_solution:
            out["runs"], out["best_solution"], out["best_violations"] = [], None, []
        return out
    p_gs = reads_gs / reads_tot if reads_tot else 0.0
    if reads_tot and theo_min != 0:
        resid = (e_weighted / reads_tot - theo_min) / abs(theo_min)
    else:
        resid = None
    sr = statistics.mean(1.0 if rr["valid"] else 0.0 for rr in runs)
    vio = statistics.mean(rr["n_violations"] for rr in runs)
    # Kontinuierliche Zielmetrik (kein Schwellensprung): p_gs (hoeher=besser)
    # minus gewichtete normierte Residual-Energie (niedriger=besser). Bei
    # leichten Instanzen dominiert p_gs (resid~0), bei harten -resid (p_gs=0).
    # Robust gegen Einzel-Read-Rauschen, bewertet SRT-/Chain-Schaden korrekt.
    if resid is not None:
        score = p_gs - RESID_ALPHA * resid
    else:
        score = p_gs - RESID_ALPHA  # resid unbekannt -> pessimistisch
    out = {"score": score, "p_gs": p_gs, "resid": resid, "success_rate": sr,
           "mean_violations": vio, "best_energy": best_e, "embed_failed": False}
    if collect_solution:
        out["runs"] = runs
        out["best_solution"] = best_sol
        out["best_violations"] = verify(inst, best_sol) if best_sol else []
    return out


def main():
    use_filter, overrides, positional = parse_cli(sys.argv[1:])

    budget_s = float(overrides.get("budget_s", 800.0))
    RUNS_PER_TRIAL = int(overrides.get("runs_per_trial", 5))
    NUM_FINAL = int(overrides.get("num_final", 5))
    global RESID_ALPHA
    RESID_ALPHA = float(overrides.get("resid_alpha", RESID_ALPHA))
    # num_reads wird NICHT mehr separat gesetzt: es ist Teil der gekoppelten
    # (anneal x reads)-Trade-off-Achse (ANNEAL_READS_CANDIDATES).
    scan_cycle = int(overrides.get("scan_cycle_max_iter", SCAN_CYCLE_MAX_ITER))
    final_cycle = int(overrides.get("final_cycle_max_iter", FINAL_CYCLE_MAX_ITER))
    DEFAULT_PARAMS["cycle_max_iter"] = scan_cycle  # Scan-Kappe
    refine = str(overrides.get("refine", "true")).lower() in ("true", "1", "yes")
    # Baseline-Vergleich: in Phase 2 zusaetzlich die untuned Start-Config messen
    # -> summary zeigt den Tuning-Gewinn (Delta p_gs/resid). Default an.
    measure_baseline = str(overrides.get("baseline", "true")).lower() in (
        "true", "1", "yes")
    # skip_scan=true ueberspringt Phase 1 (Coordinate-Descent) und nimmt direkt
    # die per CLI gesetzte beste Config fuer die Bestaetigung. Spart die
    # Scan-QPU, wenn die Config aus einem frueheren Lauf bereits bekannt ist.
    skip_scan = str(overrides.get("skip_scan", "false")).lower() in (
        "true", "1", "yes")
    # baseline_only=true: NUR den Baseline-Pass (= Baseline-Modell sat_sa_qa:
    # 21/1/5, Seed-42-Embedding, D-Wave-Standard-cs, 20us, 1000 reads) ueber
    # TRAIN+TEST messen. KEIN Scan, KEIN Tuned-Re-Measure (die getunten Zahlen
    # liegen bereits eingefroren in einem frueheren Lauf vor). Spart QPU; der
    # Vergleich laeuft ergebnisbasiert (TTS_99/success_rate) ueber beide Laeufe.
    baseline_only = str(overrides.get("baseline_only", "false")).lower() in (
        "true", "1", "yes")
    if baseline_only:
        skip_scan = True        # keine Scan-Phase
        measure_baseline = True  # Baseline-Pass MUSS laufen
    if "cs_prefactor" in overrides:
        DEFAULT_PARAMS["cs_prefactor"] = float(overrides["cs_prefactor"])
    # Anneal-Start/Best-Config per CLI: --pause=true --anneal_s=.. --pause_us=..
    # oder --anneal_std_us=.. (forward standard).
    if str(overrides.get("pause", "")).lower() in ("true", "1", "yes"):
        DEFAULT_PARAMS["anneal"] = {
            "pause": True,
            "anneal_s": float(overrides.get("anneal_s", 0.3)),
            "pause_us": int(overrides.get("pause_us", 100))}
    elif "anneal_std_us" in overrides:
        DEFAULT_PARAMS["anneal"] = {
            "pause": False, "annealing_time_us": int(overrides["anneal_std_us"])}
    # Penalty-Quelle: CLI-Override > neuester penalty_tuning_<enc>-Lauf in
    # results/. KEIN Default - ohne penalty_tuning-Ergebnis (oder vollstaendige
    # --A/--B/--M) wird abgebrochen.
    _best, _bp_src = latest_best_penalty(ROOT, ENCODING)
    has_cli = all(k in overrides for k in ("A", "B", "M"))
    if _best is None and not has_cli:
        print(f"[X] Keine Penalty gefunden: weder ein penalty_tuning_{ENCODING}-"
              "Lauf in results/ noch vollstaendige --A/--B/--M. Zuerst "
              f"'python experiments/analyses/penalty_tuning_{ENCODING}/run.py' "
              "ausfuehren.")
        sys.exit(1)
    base = _best or {}
    A = float(overrides.get("A", base.get("A")))
    B = float(overrides.get("B", base.get("B")))
    M = float(overrides.get("M", base.get("M", 0.0)))
    penalty_source = ("CLI-Override" if any(k in overrides for k in ("A", "B", "M"))
                      else f"penalty_tuning_{ENCODING} "
                           f"({Path(_bp_src).parent.name})")
    _A[0], _A[1], _A[2] = A, B, M
    BUDGET_US = budget_s * 1e6
    SCAN_BUDGET_US = BUDGET_US * 0.85

    token = os.environ.get("DWAVE_API_TOKEN")
    if not token or token == "PUT_YOUR_TOKEN_HERE":
        print("[X] DWAVE_API_TOKEN nicht gefunden.")
        sys.exit(1)

    RUN_DIR = (ROOT / "results" / "qa_tuning_cell" / "_generalization" /
               datetime.now().strftime("%Y-%m-%d_%H-%M-%S"))
    RUN_DIR.mkdir(parents=True, exist_ok=True)

    print(f"Output:   {RUN_DIR}")
    print(f"Encoding: {ENCODING} (reines forward QA, kein Reverse)")
    print(f"Penalty:  A={A:.0f} B={B:.0f} M={M:.0f} (Quelle: {penalty_source})")
    print(f"Budget:   {budget_s:.0f}s reine QPU (85% Scans, 15% Bestaetigung), "
          f"{RUNS_PER_TRIAL} Runs/Config, refine={refine}")
    print(f"CEGAR:    Scan-Kappe={scan_cycle}, Final-Kappe={final_cycle} "
          f"(dynamisch: bricht ab sobald zyklenfrei)")
    print(f"TRAIN:    {[n for n, _ in TRAIN_INSTANCES]}")
    print(f"TEST:     {[n for n, _ in TEST_INSTANCES]}")

    print(f"\nVerbinde zu DWaveSampler ({SOLVER_NAME})...")
    _BASE[0] = DWaveSampler(token=token, solver=SOLVER_NAME)
    qpu_solver_name = _BASE[0].solver.name
    topology = _BASE[0].properties.get("topology", {}).get("type", "?")
    print(f"  Solver: {qpu_solver_name} (topology: {topology})")

    print("\n[Setup] Instanzen laden, filtern, theo_min + bestes Embedding "
          "(min emb_score = max_chain + 0.5*std, 0 QPU) bestimmen...")
    train_ctx, test_ctx = [], []
    for label, items, bucket in (("TRAIN", TRAIN_INSTANCES, train_ctx),
                                 ("TEST", TEST_INSTANCES, test_ctx)):
        for name, rel in items:
            c = build_ctx(name, rel, A, B, M, use_filter)
            ok = select_embedding(c)
            bucket.append(c)
            emb_info = (f"emb seed={c['embedding_seed']} max_chain={c['max_chain']} "
                        f"std={c['chain_std']} score={c['emb_score']} "
                        f"qubits={c['emb_qubits']}" if ok else "EMBEDDING FEHLT")
            print(f"  {label} {name}: {len(c['bqm'].variables)} Vars / "
                  f"{len(c['bqm'].quadratic)} Quad, theo_min={c['theo_min']}  "
                  f"[{emb_info}]")
    if any(c["theo_min"] is None for c in train_ctx + test_ctx):
        print("[X] Mind. eine Instanz ohne Referenzloesung (theo_min=None).")
        sys.exit(1)
    if any(c["embedding"] is None for c in train_ctx + test_ctx):
        print("[X] Mind. eine Instanz ohne gueltiges Embedding.")
        sys.exit(1)

    n_train = len(train_ctx)
    _dim_lens = {d: len(v) for d, v in SEARCH_DIMS}
    n_configs = sum(_dim_lens.values()) + (
        (_dim_lens["cs_prefactor"] + _dim_lens["anneal"]) if refine else 0)
    est_scan = sum(est_config_qpu_us(DEFAULT_PARAMS, RUNS_PER_TRIAL, n_train)
                   for _ in range(n_configs))
    # Phase 2: tuned + (optional) baseline -> Faktor 2 wenn measure_baseline.
    final_passes = 2 if measure_baseline else 1
    est_final = final_passes * (len(train_ctx) + len(test_ctx)) * NUM_FINAL * \
        final_cycle * est_qpu_us(DEFAULT_PARAMS["num_reads"], 20.0)
    est_total_s = (est_scan + est_final) / 1e6
    n_calls = n_configs * n_train * RUNS_PER_TRIAL * 2 + \
        (len(train_ctx) + len(test_ctx)) * NUM_FINAL * 2
    est_wall_min = n_calls * 2.0 / 60.0
    print(f"\n[Schaetzung] ~{n_configs} Configs x {n_train} TRAIN x "
          f"{RUNS_PER_TRIAL} Runs: ~{est_total_s:.0f}s QPU (Budget "
          f"{budget_s:.0f}s) | ~{est_wall_min:.0f} min Wallzeit "
          f"(Netzwerk-Overhead-dominiert)")

    history, eval_cache = [], {}

    def eval_config(params):
        key = params_key(params)
        if key in eval_cache:
            return eval_cache[key]
        per_inst, scores = {}, []
        for c in train_ctx:
            m = eval_instance(c, params, RUNS_PER_TRIAL,
                              _RUN_SEEDS["train_base"], qpu_solver_name, RUN_DIR)
            per_inst[c["name"]] = m
            scores.append(m["score"])
        mean_score = statistics.mean(scores) if scores else -1e9
        out = {"mean_score": mean_score, "per_instance": per_inst}
        eval_cache[key] = out
        return out

    def scan(dim, values, best_params, best_score, phase):
        nonlocal_stop = False
        print(f"\n  Scan '{dim}'  [{DIM_RATIONALE[dim]}]")
        for val in values:
            cand = dict(best_params)
            cand[dim] = val
            if params_key(cand) in eval_cache:
                continue
            cost = est_config_qpu_us(cand, RUNS_PER_TRIAL, n_train)
            if _QPU_EST[0] + cost > SCAN_BUDGET_US:
                print(f"    [Budget] Stop vor {dim}={val} "
                      f"(~{_QPU_EST[0]/1e6:.0f}s benutzt)")
                nonlocal_stop = True
                break
            res = eval_config(cand)
            _QPU_EST[0] += cost
            tag = " *" if res["mean_score"] > best_score else ""
            pgs = {k: round(v["p_gs"], 2) for k, v in res["per_instance"].items()}
            print(f"    {dim}={val}: mean_score={res['mean_score']:.4f} "
                  f"p_gs/Inst={pgs}{tag}")
            history.append({"phase": phase, "dim": dim, "value": str(val),
                            "params": str(params_key(cand)),
                            "mean_score": res["mean_score"],
                            "per_instance": {k: {"p_gs": v["p_gs"],
                                                 "resid": v["resid"],
                                                 "success_rate": v["success_rate"]}
                                             for k, v in res["per_instance"].items()}})
            if res["mean_score"] > best_score:
                best_score, best_params = res["mean_score"], cand
        return best_params, best_score, nonlocal_stop

    # Phase 1: Coordinate Descent (per --skip_scan ueberspringbar)
    best_params = dict(DEFAULT_PARAMS)
    best_score = float("nan")
    stopped = False
    boundary_warn = []   # gefuellt nach Phase 1 (Randwert-Diagnose, s.u.)
    if skip_scan:
        print("\n[Phase 1 UEBERSPRUNGEN] --skip_scan: nutze CLI-Config direkt: "
              f"{best_params}")
    else:
        print("\n[Phase 1] Coordinate-Descent auf TRAIN (gemittelte Zielmetrik)")
        base_res = eval_config(best_params)
        _QPU_EST[0] += est_config_qpu_us(best_params, RUNS_PER_TRIAL, n_train)
        best_score = base_res["mean_score"]
        history.append({"phase": "init", "params": str(params_key(best_params)),
                        "mean_score": best_score})
        print(f"  Start mean_score={best_score:.4f}")
        for dim, values in SEARCH_DIMS:
            if stopped:
                break
            best_params, best_score, stopped = scan(dim, values, best_params,
                                                    best_score, "scan")

        # Optionale 2. Verfeinerungsrunde (gekoppelte Achsen cs x anneal)
        if refine and not stopped:
            print("\n[Phase 1b] Verfeinerung (cs_prefactor + anneal erneut)")
            for dim in ("cs_prefactor", "anneal"):
                if stopped:
                    break
                values = dict(SEARCH_DIMS)[dim]
                best_params, best_score, stopped = scan(dim, values, best_params,
                                                        best_score, "refine")

        print(f"\n[Phase 1 fertig] Beste Config (mean_score={best_score:.4f}): "
              f"{best_params}")

        # Boundary-Diagnose: liegt der Gewinner am Rand einer Such-Achse, ist das
        # Intervall evtl. zu eng (Optimum koennte ausserhalb liegen). Fuer die BA
        # bewusst sichtbar machen - kein Abbruch, nur Warnung + summary-Feld.
        cs_vals = dict(SEARCH_DIMS)["cs_prefactor"]
        if best_params["cs_prefactor"] in (min(cs_vals), max(cs_vals)):
            boundary_warn.append(
                f"cs_prefactor={best_params['cs_prefactor']} am Rand von {cs_vals}")
        _baw = best_params["anneal"]
        if not _baw["pause"] and _baw["annealing_time_us"] in (10, 200):
            boundary_warn.append(
                f"annealing_time={_baw['annealing_time_us']}us am Rand der "
                f"Std-Spanne [10,200] (num_reads={_num_reads_of(best_params)})")
        if boundary_warn:
            print("  [!] BOUNDARY-WARNUNG: " + "; ".join(boundary_warn)
                  + " -> Such-Intervall ggf. erweitern und erneut tunen.")

    # Phase 2: Bestaetigung auf TRAIN und TEST (Generalisierung). Hier wird die
    # CEGAR-Kappe auf den (tieferen) Final-Wert hochgesetzt - bricht dank
    # dynamischem CEGAR auf leichten Instanzen trotzdem frueh ab.
    final_params = dict(best_params)
    final_params["cycle_max_iter"] = final_cycle

    # Baseline = untuned Referenz (naiver Default cs=1.6, forward standard 20us,
    # keine Gauges), unter IDENTISCHEN Bedingungen wie die getunte Config ->
    # fairer Vorher-Nachher-Vergleich (Tuning-Gewinn).
    # Baseline = EXAKT das Baseline-Modell sat_sa_qa_cell_baseline:
    # forward 20us, 1000 reads, cs_prefactor=None -> chain_strength D-Wave-Standard
    # (kein uniform_torque). Penalties (21/1/5) + Seed-42-Embedding setzt confirm(
    # baseline=True) pro Instanz. So misst der Vergleich den VOLLEN Tuning-Effekt.
    BASELINE_NUM_READS = 1000
    baseline_params = {"cs_prefactor": None,
                       "anneal": {"pause": False, "annealing_time_us": 20,
                                  "num_reads": BASELINE_NUM_READS},
                       "cycle_max_iter": final_cycle,
                       "num_reads": BASELINE_NUM_READS}

    # Ergebnis-Container werden inkrementell befuellt; write_outputs() schreibt
    # JEDERZEIT den aktuellen Stand -> bei Crash/Abbruch geht nichts verloren.
    train_final, test_final = {}, {}
    train_baseline, test_baseline = {}, {}

    def pack(results):
        return {n: {"valid_runs": m.get("valid_runs", 0),
                    "total_runs": m.get("total_runs", 0),
                    "success_rate": (m["valid_runs"] / m["total_runs"]
                                     if m.get("total_runs") else 0.0),
                    "read_level_p_gs": m["p_gs"], "residual_energy": m["resid"],
                    "best_energy": m["best_energy"],
                    "tts_99_qpu_seconds": m.get("tts_99_qpu_s")}
                for n, m in results.items()}

    def write_outputs():
        """Schreibt summary.json + analysis.json aus dem AKTUELLEN Stand.
        Selbst voll abgesichert - ein Schreibfehler darf den Lauf nie killen."""
        try:
            ba = final_params["anneal"]
            calib = None
            if _CALIB[0] is not None:
                meas, est = _CALIB[0]
                calib = {"measured_us": meas, "estimated_us": est,
                         "ratio_measured_over_estimated": meas / est if est else None}
            summary = {
                "metadata": {
                    "experiment_name": "qa_tuning_cell_generalization",
                    "date": str(date.today()),
                    "timestamp": datetime.now().isoformat(timespec="seconds"),
                    "encoding": ENCODING,
                    "anneal_family": "forward-only (kein Reverse)",
                    "optimizer": ("skip_scan (CLI-Config)" if skip_scan else
                                  "coordinate-descent (staged)" + (
                                      " + refine(cs,anneal)" if refine else "")),
                    "qpu_solver": qpu_solver_name, "qpu_topology": topology,
                    "source_module": "experiments/analyses/qa_tuning_cell/run.py",
                    "complete": _DONE[0],
                    "baseline_only": baseline_only,
                },
                "objective": {
                    "metric": "score = p_gs - resid_alpha * resid (kontinuierlich)",
                    "p_gs": "read-level Grundzustands-Trefferrate (Anteil reads "
                            "mit E ~ theo_min)",
                    "resid": "(<E>_reads - theo_min)/|theo_min|, normierte "
                             "Residual-Energie (monoton mit Zielenergie, "
                             "Penalties fix)",
                    "resid_alpha": RESID_ALPHA,
                    "note": "Kontinuierlich statt Schwelle: leichte Instanz -> "
                            "p_gs dominiert, harte -> -resid; robust gegen "
                            "Einzel-Read-Rauschen.",
                    "train_objective": "Mittel der per-Instanz-Scores ueber TRAIN",
                },
                "coordinate_descent": {
                    "order": [d for d, _ in SEARCH_DIMS],
                    "rationale": DIM_RATIONALE,
                    "refine_enabled": refine, "skip_scan": skip_scan,
                    "tuned_axes": ["cs_prefactor",
                                   "anneal x num_reads (Trade-off, Iso-Anneal-Zeit)"],
                    "boundary_warning": boundary_warn,
                    "fixed_not_scanned": {
                        "embedding": "klassisch pro Instanz (emb_score = "
                                     "max_chain + 0.5*std, 0 QPU)",
                        "anneal_time_budget_us": ANNEAL_TIME_BUDGET_US,
                        "cycle_max_iter_scan": scan_cycle,
                        "cycle_max_iter_final": final_cycle,
                    },
                },
                "penalties": {"A": A, "B": B, "M": M,
                              "note": "instanzuebergreifend fix, nicht getunt"},
                "seeds": {
                    "embedding_seed_candidates": EMBEDDING_SEEDS,
                    "embedding_per_instance": {
                        c["name"]: {"chosen_seed": c["embedding_seed"],
                                    "max_chain_length": c["max_chain"],
                                    "chain_length_std": c["chain_std"],
                                    "emb_score": c["emb_score"],
                                    "qubits": c["emb_qubits"]}
                        for c in train_ctx + test_ctx},
                    "train_run_seed_base": _RUN_SEEDS["train_base"],
                    "final_run_seed_base": _RUN_SEEDS["final_base"],
                },
                "budget": {
                    "budget_s": budget_s, "estimated_total_s": est_total_s,
                    "qpu_used_estimated_s": _QPU_EST[0] / 1e6,
                    "qpu_used_measured_s": _QPU_MEAS[0] / 1e6,
                    "runs_per_trial": RUNS_PER_TRIAL,
                    "scan_stopped_early": stopped,
                    "estimate_calibration": calib,
                },
                "best_config": {
                    "cs_prefactor": final_params["cs_prefactor"],
                    "anneal_mode": "pause" if ba["pause"] else "standard",
                    "annealing_time_us": (None if ba["pause"]
                                          else ba["annealing_time_us"]),
                    "anneal_s": ba.get("anneal_s"), "pause_us": ba.get("pause_us"),
                    "cycle_max_iter_scan": scan_cycle,
                    "cycle_max_iter_final": final_cycle,
                    "num_reads": _num_reads_of(final_params),
                    "A": A, "B": B, "M": M, "train_mean_score": best_score,
                },
                "train_instances": [n for n, _ in TRAIN_INSTANCES],
                "test_instances": [n for n, _ in TEST_INSTANCES],
                "train_results": pack(train_final),
                "test_results_generalization": pack(test_final),
                "baseline_results": {
                    "note": "Baseline = naives Modell sat_sa_qa_cell_baseline: "
                            "Penalties 21/1/5 (theoret. Schranke A>20B, M>4B), "
                            "Seed-42-Embedding (single shot), chain_strength "
                            "D-Wave-Standard (kein uniform_torque), forward 20us, "
                            "1000 reads. ANDERES QUBO als tuned -> Vergleich NUR "
                            "ueber TTS_99/success_rate (ergebnisbasiert via "
                            "verify(), penalty-unabhaengig), NICHT ueber rohe "
                            "Energien/resid.",
                    "config": {"cs_prefactor": None,
                               "chain_strength": "D-Wave-Standard",
                               "anneal_mode": "standard", "annealing_time_us": 20,
                               "num_reads": BASELINE_NUM_READS,
                               "penalties": {"A": BASELINE_PENALTY[0],
                                             "B": BASELINE_PENALTY[1],
                                             "M": BASELINE_PENALTY[2]},
                               "embedding_seed": BASELINE_EMBEDDING_SEED},
                    "train": pack(train_baseline),
                    "test": pack(test_baseline),
                } if measure_baseline else None,
                # Cross-Penalty: NUR ergebnisbasierte Metriken (success_rate,
                # TTS_99) sind vergleichbar. delta_p_gs ist ok (Grundzustand =
                # gueltige Loesung bei beiden Penalty-Saetzen); delta_resid/rohe
                # Energien sind NICHT vergleichbar (andere Skala) und daher hier
                # bewusst NICHT als Gewinn ausgewiesen.
                "tuning_gain": ({
                    n: {"delta_success_rate": round(
                            train_final[n]["success_rate"]
                            - train_baseline[n]["success_rate"], 4),
                        "delta_p_gs": round(
                            train_final[n]["p_gs"] - train_baseline[n]["p_gs"], 4),
                        "tts99_qpu_baseline": train_baseline[n].get(
                            "tts_99_qpu_s"),
                        "tts99_qpu_tuned": train_final[n].get(
                            "tts_99_qpu_s")}
                    for n in train_final if n in train_baseline}
                    if measure_baseline else None),
                "search_history": history,
            }
            (RUN_DIR / "summary.json").write_text(
                json.dumps(summary, indent=2), encoding="utf-8")
            analysis = {}
            for n, m in {**train_final, **test_final}.items():
                if m.get("runs"):
                    analysis[n] = analyze_runs(m["runs"], m["best_energy"])
            (RUN_DIR / "analysis.json").write_text(
                json.dumps(analysis, indent=2), encoding="utf-8")
        except Exception as e:
            print(f"    [!] write_outputs fehlgeschlagen: "
                  f"{type(e).__name__}: {e}", flush=True)

    def safe_draw(c, m, label):
        """Bild zeichnen - darf NIE den Lauf killen (war die Crash-Ursache)."""
        if not m.get("best_solution"):
            return
        try:
            valid = m.get("valid_runs", 0)
            png = RUN_DIR / f"qa_tuning_{c['name']}.png"
            draw_instance(
                inst=c["inst"], solution=m["best_solution"],
                title=(f"{label} {c['name']} (cell) best E="
                       f"{m['best_energy']:.0f} ({valid}/{m.get('total_runs',0)} OK)"),
                out_path=str(png), show=False)
        except Exception as e:
            print(f"    [!] Zeichnen {c['name']} fehlgeschlagen: "
                  f"{type(e).__name__}: {e}", flush=True)

    def confirm(ctx_list, label, seed_base, results, params, tag, draw=True,
                baseline=False):
        for c in ctx_list:
            # Baseline-Pass = exakt das Baseline-Modell sat_sa_qa: Penalties
            # 21/1/5 (theoret. Schranke), Seed-42-Embedding, eigenes theo_min.
            pen = BASELINE_PENALTY if baseline else None
            tmo = c["theo_min_baseline"] if baseline else None
            embo = c["embedding_baseline"] if baseline else None
            if baseline and embo is None:
                print(f"    [baseline] {label} {c['name']} uebersprungen "
                      f"(kein Seed-{BASELINE_EMBEDDING_SEED}-Embedding)")
                continue
            cost = est_config_qpu_us(params, NUM_FINAL, 1)
            if _QPU_EST[0] + cost > BUDGET_US:
                print(f"    [Budget] {tag} {label} {c['name']} uebersprungen")
                continue
            m = eval_instance(c, params, NUM_FINAL, seed_base,
                              qpu_solver_name, RUN_DIR, collect_solution=True,
                              penalty=pen, theo_min_override=tmo,
                              embedding_override=embo)
            _QPU_EST[0] += cost
            runs = m.get("runs", [])
            valid = sum(1 for r in runs if r["valid"])
            mean_qpu_s = (statistics.mean(r["qpu_access_us"] for r in runs)
                          / 1e6) if runs else 0.0
            m["tts_99_qpu_s"] = tts_99(mean_qpu_s, m["p_gs"])
            m["valid_runs"], m["total_runs"] = valid, len(runs)
            results[c["name"]] = m
            tmin = c["theo_min_baseline"] if baseline else c["theo_min"]
            gap = (m["best_energy"] - tmin
                   if m["best_energy"] != float("inf") else float("nan"))
            print(f"    [{tag}] {label} {c['name']}: {valid}/{len(runs)} valid, "
                  f"p_gs={m['p_gs']:.3f}, bestE={m['best_energy']:.0f} "
                  f"(gap {gap:+.0f}), TTS_99(QPU)="
                  f"{('%.3fs' % m['tts_99_qpu_s']) if m['tts_99_qpu_s'] else 'inf'}",
                  flush=True)
            if draw:
                safe_draw(c, m, label)
            write_outputs()   # inkrementell nach JEDER Instanz sichern

    _DONE = [False]
    if not baseline_only:
        print(f"\n[Phase 2] TUNED-Bestaetigung TRAIN ({NUM_FINAL} Runs/Instanz)")
        confirm(train_ctx, "TRAIN", _RUN_SEEDS["final_base"], train_final,
                final_params, "tuned")
        print(f"\n[Phase 2] GENERALISIERUNG TUNED: TEST ({NUM_FINAL} Runs/Instanz, "
              f"Config NIE auf TEST getunt)")
        confirm(test_ctx, "TEST", _RUN_SEEDS["final_base"], test_final,
                final_params, "tuned")
    else:
        print("\n[baseline_only] Tuned-Pass uebersprungen - es werden NUR die "
              "Baseline-Ergebnisse gemessen (getunte Zahlen liegen bereits "
              "eingefroren vor).")
    if measure_baseline:
        print(f"\n[Phase 2] BASELINE (= Baseline-Modell sat_sa_qa: 21/1/5, "
              f"Seed-42-Embedding, D-Wave-Standard-cs, forward 20us, 1000 reads) "
              f"zum Vergleich")
        confirm(train_ctx, "TRAIN", _RUN_SEEDS["final_base"], train_baseline,
                baseline_params, "baseline", draw=False, baseline=True)
        confirm(test_ctx, "TEST", _RUN_SEEDS["final_base"], test_baseline,
                baseline_params, "baseline", draw=False, baseline=True)
    _DONE[0] = True

    if _CALIB[0] is not None:
        meas, est = _CALIB[0]
        print(f"\n[Kalibrierung] 1. Call gemessen {meas/1000:.0f}ms vs "
              f"geschaetzt {est/1000:.0f}ms (Faktor {meas/est:.2f})")
    print(f"\n  QPU benutzt: geschaetzt {_QPU_EST[0]/1e6:.1f}s / {budget_s:.0f}s "
          f"(gemessen {_QPU_MEAS[0]/1e6:.2f}s; SRT-Calls melden 0)")

    write_outputs()   # finaler, vollstaendiger Stand
    print(f"\n  {qpu_budget.format_summary(qpu_budget.load(ROOT))}")
    print(f"\nSummary:  {RUN_DIR / 'summary.json'}")
    print(f"Analysis: {RUN_DIR / 'analysis.json'}")
    print(f"Bilder:   {RUN_DIR} (qa_tuning_<instanz>.png)")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n[Abbruch] Durch Nutzer unterbrochen. QPU-Budget ist nach "
              "jedem Call inkrementell verbucht; Teil-Ergebnisse stehen in "
              "summary.json (sofern Phase 2 begonnen hat).", flush=True)
        sys.exit(130)
    except Exception as e:
        import traceback
        print(f"\n[FATAL] Unerwarteter Fehler: {type(e).__name__}: {e}",
              flush=True)
        traceback.print_exc()
        print("QPU-Budget ist nach jedem Call verbucht (results/qpu_budget."
              "json); bereits gemessene Instanzen stehen in summary.json.",
              flush=True)
        sys.exit(1)

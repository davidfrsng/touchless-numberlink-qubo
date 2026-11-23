"""Kern von cycle_static_local (README.md des Experiments, Abschnitt "Run").

Ein Run = ein gescheiterter Run des Hauptlaufs (Status no_ground_state).
Iteration 1 ist dessen gespeicherter SampleSet. Ausloeser: echte Zyklen in den
verschiedenen Reads mit der niedrigsten Energie. Dann laufen zwei Zweige im
Gleichschritt bis hoechstens Iteration max_iter:
  cegar    Basis-QUBO + ein Zyklus-Term pro echtem Zyklus; die neuen Zyklen der
           Reads mit der niedrigsten Energie jeder Iteration kommen dazu.
           Bringt eine Iteration keinen neuen Zyklus, folgt noch genau eine;
           bringt auch die keinen, endet der Zweig.
  control  Basis-QUBO ohne Zyklus-Terme, nur neu gesampelt
Beide Zweige laufen in jedem Run immer alle Iterationen bis max_iter, im
Gleichschritt und ohne Abbruch bei einer Loesung (config.ITERATION_RULE =
"fixed"); erfasst wird die erste geloeste Iteration. Bis 2026-11-14 endeten die
Zweige vorzeitig, und die Kontrolle zusaetzlich mit cegar. Beide Zweige bekommen pro Iteration
denselben SA-Seed bzw. dasselbe Re-Embedding-Verfahren (Warmstart vom
bisherigen Embedding des Zweigs).
"""
import gzip
import json
import os
import socket
import time
from pathlib import Path

import dimod
import numpy as np
from dwave.samplers import SimulatedAnnealingSampler

from qubo import add_cycle_penalty, reconstruct
from qubo.cycle_log import add_cycle_penalty_log, log_aux_values
from qubo.cycles import find_genuine_cycles

from final_experiment import embed as E
from final_experiment import runner as FR
from final_experiment.config import (GS_EPS, PARAMS, QA_NUM_READS, SA_NUM_READS,
                                     SA_NUM_SWEEPS, cycle_penalty, sa_seed)
from final_experiment.io import BugAbort, dumps, now_iso, sha256_text, write_gz_json
from final_experiment.model import bqm_sha256, bqm_size, restrict, to_bqm

from .config import BRANCHES, CYCLE_COLORS, CYCLE_TERMS


# ---------------------------------------------------------------------------
# Zyklen in den Reads mit der niedrigsten Energie
# ---------------------------------------------------------------------------
def cycle_json(c):
    """Zyklus als reines JSON (Tupel -> Listen, numpy -> int)."""
    return json.loads(dumps(c))


def cycle_key(c):
    return int(c["color"]), frozenset(int(v) for v in c["var_ids"])


def expand_all_colors(cycles, var_of, num_colors):
    """Edge-Encoding, CYCLE_COLORS "all": jeder Zyklus zusaetzlich in jeder anderen
    Farbe (dieselbe Schleife, also dieselben Gitterkanten). Eine Farbe faellt weg,
    wenn eine der Kanten in ihr keine Variable hat (Vorverarbeitung). Reihenfolge:
    pro Zyklus erst die gefundene Farbe, dann die uebrigen aufsteigend. Eine
    geschlossene Schleife einer Farbe ist nie Teil einer gueltigen Loesung, E_min
    bleibt also unveraendert."""
    edge_of = {vid: (a, b) for (a, b, _), vid in var_of.items()}
    out = []
    for c in cycles:
        edges = [edge_of[int(v)] for v in c["var_ids"]]
        out.append(c)
        for k in range(num_colors):
            if k == int(c["color"]):
                continue
            vids = [var_of.get((a, b, k)) for a, b in edges]
            if None in vids:
                continue
            out.append({**{x: v for x, v in c.items() if x != "aux_added"},
                        "color": k, "var_ids": vids})
    return out


def lowest_energy_cycles(model, bqm, ss):
    """Echte Zyklen aller verschiedenen Reads mit der niedrigsten Energie.
    Energien auf dem gesampelten BQM; Reads per num_occurrences gezaehlt,
    verschieden = verschiedene logische Belegung.
    -> ({cycle_key: zyklus}, meta)"""
    inst, enc = model.inst, model.encoding
    order = list(ss.variables)
    samples = ss.record.sample
    energies = np.asarray(bqm.energies((samples, order)), dtype=float)
    occ = np.asarray(ss.record.num_occurrences, dtype=int)
    e_low = float(energies.min())
    logical = [j for j, v in enumerate(order) if v < model.n_logical]
    distinct = {}
    for i in np.where(energies <= e_low + GS_EPS)[0]:
        key = samples[i, logical].tobytes()
        if key in distinct:
            distinct[key][1] += int(occ[i])
        else:
            distinct[key] = [int(i), int(occ[i])]
    cycles, n_with, reads_with = {}, 0, 0
    for row, n in distinct.values():
        sample = dict(zip(order, (int(b) for b in samples[row])))
        board = reconstruct(inst, sample, encoding=enc, allowed=model.allowed)
        cyc = find_genuine_cycles(inst, enc, board=board, sample=sample,
                                  var_of=model.var_of)
        if cyc:
            n_with += 1
            reads_with += n
        for c in cyc:
            cycles.setdefault(cycle_key(c), c)
    meta = {"E_lowest": e_low, "n_distinct_reads": len(distinct),
            "n_distinct_with_cycle": n_with,
            "n_reads": sum(n for _, n in distinct.values()),
            "n_reads_with_cycle": reads_with, "n_cycles": len(cycles)}
    return cycles, meta


def base_energies(model, ss):
    """Energien aller Reads auf dem BASIS-QUBO (beim CEGAR-Zweig also ohne
    Zyklus-Strafen; Kaskaden-Aux werden ignoriert). Macht beide Zweige direkt
    vergleichbar (ARPD), ohne die Rohdaten spaeter neu einzulesen."""
    order = list(ss.variables)
    bv = list(model.bqm.variables)
    idx = [order.index(v) for v in bv]
    en = np.asarray(model.bqm.energies((ss.record.sample[:, idx], bv)), dtype=float)
    occ = np.asarray(ss.record.num_occurrences, dtype=int)
    return {"min": float(en.min()), "mean": float((en * occ).sum() / occ.sum())}


# ---------------------------------------------------------------------------
# Zustand eines Runs (beide Zweige)
# ---------------------------------------------------------------------------
def pending_steps(last, status, max_iter):
    """Naechste Schritte eines Runs.
    last:   {zweig: letzte erledigte Iteration} (1 = Basis-Iteration)
    status: {zweig: Status oder None}
    ITERATION_RULE "fixed": jeder Zweig laeuft bis max_iter, ein Status (auch
    "solved") beendet ihn nicht; nur reembed_failed (QA) beendet cegar. Ein
    zurueckliegender Zweig holt zuerst auf (nur nach einem Abbruch noetig);
    danach machen beide Zweige gemeinsam die naechste Iteration."""
    c, k = last["cegar"], last["control"]
    c_open = status["cegar"] != "reembed_failed" and c < max_iter
    k_open = k < max_iter
    if k_open and k < c:
        return [("control", k + 1)]
    if c_open and c < k:
        return [("cegar", c + 1)]
    steps = []
    if c_open:
        steps.append(("cegar", c + 1))
    if k_open:
        steps.append(("control", k + 1))
    return steps


class RunState:
    """Beide Zweige eines Runs. Aus den Iterations-Records rekonstruierbar
    (replay), damit ein abgebrochener QA-Lauf weiterlaufen kann."""

    def __init__(self, spec, inst, model, ref, trigger):
        self.spec, self.inst, self.model, self.ref = spec, inst, model, ref
        self.enc = model.encoding
        self.e_min = spec["E_min"]
        self.max_iter = spec["max_iter"]
        self.unique = spec["instance"].get("unique_solution", False)
        self.P = cycle_penalty(self.enc)
        # Zyklus-Term: "cascade" (Rosenberg-Kaskade, r - 1 Aux) oder "log"
        # (qubo/cycle_log.py, ceil(log2 r) - 1 Aux)
        self.term = spec.get("cycle_term", "cascade")
        if self.term not in CYCLE_TERMS:
            raise ValueError(f"Unbekannter Zyklus-Term {self.term!r}")
        # Farben: "found" = nur die gefundene Farbe, "all" = dieselbe Schleife in
        # jeder Farbe (nur Edge-Encoding)
        self.colors = spec.get("cycle_colors", "found")
        if self.colors not in CYCLE_COLORS:
            raise ValueError(f"Unbekannte Zyklus-Farben {self.colors!r}")
        if self.colors == "all" and self.enc != "edge":
            raise ValueError("cycle_colors 'all' ist nur fuer das Edge-Encoding umgesetzt")
        self.Q, self.next_aux, self.cascades = dict(model.Q), list(model.next_aux), []
        self.penalized = set()
        self.its = {b: [] for b in BRANCHES}
        self.status = {b: None for b in BRANCHES}
        self.best = {b: (None, None) for b in BRANCHES}
        self.emb = {b: spec.get("embedding") for b in BRANCHES}
        self.events = []
        self.trigger = trigger
        self.started = now_iso()
        self._bqm = None
        self.add_cycles(trigger["cycles"])

    def last_it(self, branch):
        return 1 + len(self.its[branch])

    def idle_streak(self):
        """Wie viele der letzten cegar-Iterationen in Folge keinen neuen
        Zyklus-Term gebracht haben (Iteration 1 bringt immer welche)."""
        n = 0
        for rec in reversed(self.its["cegar"]):
            if rec["cycles_added"]:
                break
            n += 1
        return n

    def pending(self):
        return pending_steps({b: self.last_it(b) for b in BRANCHES}, self.status,
                             self.max_iter)

    def finished(self):
        return not self.pending()

    def bqm(self, branch):
        if branch == "control":
            return self.model.bqm
        if self._bqm is None:
            self._bqm = to_bqm(self.Q, self.inst, self.enc)
        return self._bqm

    def add_cycles(self, cycles, expand=True):
        """Ein Zyklus-Term pro noch nicht bestraftem Zyklus (Term nach self.term;
        bei self.colors "all" jeder Zyklus in allen Farben, ausser beim Replay
        bereits aufgezeichneter Terme, expand=False). E_min darf sich dadurch
        nicht aendern."""
        if expand and self.colors == "all":
            cycles = expand_all_colors(cycles, self.model.var_of, self.inst.NUM_COLORS)
        added = []
        for c in cycles:
            key = cycle_key(c)
            if key in self.penalized:
                continue
            var_ids = [int(v) for v in c["var_ids"]]
            a0 = self.next_aux[0]
            if self.term == "log":
                add_cycle_penalty_log(self.Q, var_ids, self.next_aux, self.P)
            else:
                add_cycle_penalty(self.Q, var_ids, self.next_aux, self.P)
            aux = list(range(a0, self.next_aux[0]))
            self.cascades.append((var_ids, aux))
            self.penalized.add(key)
            added.append({**cycle_json({k: v for k, v in c.items() if k != "aux_added"}),
                          "aux_added": len(aux)})
        if added:
            self._bqm = None
            bqm = self.bqm("cegar")
            e_ref = bqm.energy(restrict(self.ref_sample(), bqm))
            if abs(e_ref - self.e_min) > GS_EPS:
                raise BugAbort("E_min aendert sich durch einen Zyklus-Term",
                               {"instance": self.spec["instance"]["id"],
                                "E_ref": e_ref, "E_min": self.e_min})
        return added

    def ref_sample(self):
        """Referenzloesung ueber alle Variablen des cegar-QUBOs, Aux der Zyklus-Terme
        auf ihren optimalen Werten (Energie muss E_min sein)."""
        if self.term == "cascade":
            return self.model.board_sample(self.ref, self.cascades)
        s = dict(self.model.board_sample(self.ref))
        for var_ids, aux in self.cascades:
            s.update(zip(aux, log_aux_values([s.get(v, 0) for v in var_ids])))
        return s

    def apply(self, branch, it, bqm, ss, extra, raw_rel):
        """Wertet den SampleSet einer Iteration aus und schreibt den Zustand fort."""
        ev, _, board, viol, tm = FR.evaluate(
            self.inst, self.enc, bqm, ss, self.e_min, self.model.allowed,
            self.model.var_of, self.model.n_logical, self.ref, self.unique)
        t0 = time.perf_counter()
        cycles, low = lowest_energy_cycles(self.model, bqm, ss)
        tm["lowest_energy_cycles_s"] = time.perf_counter() - t0
        rec = {"it": it, "branch": branch, **extra, **ev,
               "base_energies": base_energies(self.model, ss),
               "lowest_energy_reads": low,
               "qubo_size": bqm_size(bqm, self.model.n_logical),
               "stage_timings": tm, "raw_file": raw_rel, "cycles_added": []}
        # ITERATION_RULE "fixed": "solved" ab der ersten geloesten Iteration (bleibt),
        # cegar sonst "exhausted" nach max_iter; kein vorzeitiges Ende. cegar nimmt
        # in jeder Iteration vor max_iter die neuen Zyklen der Reads mit der
        # niedrigsten Energie auf (nach einer Loesung liegen diese bei E_min und
        # sind gueltig, es kommt also nichts dazu).
        if ev["n_valid_ground_states"] > 0:
            self.status[branch] = "solved"
        if branch == "cegar":
            if it < self.max_iter:
                rec["cycles_added"] = (self.add_cycles(list(cycles.values()))
                                       if cycles else [])
            elif self.status["cegar"] is None:
                self.status["cegar"] = "exhausted"
        rec["status_after"] = self.status[branch]
        self.its[branch].append(rec)
        self.best[branch] = (board, viol)
        return rec

    def fail_reembed(self, it, meta):
        """cegar-Zweig nicht mehr einbettbar (nur QA): der cegar-Zweig endet, die
        Kontrolle laeuft bis max_iter weiter (ITERATION_RULE "fixed")."""
        self.status["cegar"] = "reembed_failed"
        ev = {"event": "reembed_failed", "branch": "cegar", "it": it, "meta": meta}
        self.events.append(ev)
        return ev

    def replay(self, rec, emb=None):
        """Einen gespeicherten Iterations-Record (oder ein Ereignis) erneut
        anwenden - ohne Sampling."""
        if rec.get("event") == "reembed_failed":
            self.status["cegar"] = "reembed_failed"
            self.events.append(rec)
            return
        b = rec["branch"]
        if rec["it"] != self.last_it(b) + 1:
            raise ValueError(f"Iterations-Records nicht fortlaufend: {b} it {rec['it']} "
                             f"nach {self.last_it(b)}")
        if b == "cegar" and rec["cycles_added"]:
            again = self.add_cycles(rec["cycles_added"], expand=False)
            if len(again) != len(rec["cycles_added"]):
                raise ValueError("Replay: Zyklus-Terme nicht reproduzierbar")
        self.its[b].append(rec)
        self.status[b] = rec["status_after"]
        if emb is not None:
            self.emb[b] = emb

    def record(self, head):
        n_log = self.model.n_logical
        ctrl = self.status["control"] or "unsolved"

        def branch(b, status):
            board, viol = self.best[b]
            return {"status": status, "success": status == "solved",
                    "iterations_used": len(self.its[b]),
                    "best_board": FR._grid(board, self.inst) if board else None,
                    "best_board_violations": viol, "iterations": self.its[b]}

        return {**head, "status": "done", "timestamp_start": self.started,
                "trigger": self.trigger,
                "extra_iterations": len(self.its["cegar"]),
                "cegar": {**branch("cegar", self.status["cegar"]),
                          "cycle_terms_total": len(self.penalized),
                          "qubo_size_final": bqm_size(self.bqm("cegar"), n_log),
                          "events": self.events},
                "control": branch("control", ctrl),
                "error": None, "timestamp_end": now_iso()}


# ---------------------------------------------------------------------------
# Hilfen fuer beide Solver
# ---------------------------------------------------------------------------
def header(spec, solver):
    rec = spec["instance"]
    return {"instance": rec["id"], "arm": spec["arm"], "solver": solver,
            "encoding": spec["encoding"], "run_index": spec["run_index"],
            "annealing_time_us": spec.get("annealing_time_us"),
            "E_min": spec["E_min"], "eps": GS_EPS, "max_iter": spec["max_iter"],
            "base_run": spec["base_run"], "base_status": spec["base_status"],
            "host": socket.gethostname(), "slurm_job_id": os.environ.get("SLURM_JOB_ID"),
            "timestamp_start": now_iso()}


def raw_rel(spec, branch, it):
    t = spec.get("annealing_time_us")
    tag = f"T{t}_" if spec["arm"].startswith("qa_") else ""
    return (f"raw/{spec['arm']}/{spec['instance']['id']}/"
            f"{tag}run{spec['run_index']}_{branch}_it{it}.json.gz")


def load_sampleset(path):
    with gzip.open(path, "rt", encoding="utf-8") as f:
        return dimod.SampleSet.from_serializable(json.load(f))


def trigger_job(spec):
    """Worker (Phase setup): Iteration 1 aus dem Hauptlauf auswerten.
    -> Trigger-Record oder {"bug": ...}"""
    head = {"instance": spec["instance"]["id"], "arm": spec["arm"],
            "run_index": spec["run_index"],
            "annealing_time_us": spec.get("annealing_time_us")}
    try:
        inst, model, ref = FR._setup(spec)
        if bqm_sha256(model.bqm) != spec["bqm_sha256"]:
            raise BugAbort("BQM weicht vom Preflight-BQM ab", head)
        it1 = spec["base_iteration"]
        ss = load_sampleset(Path(spec["base_run"]) / it1["raw_file"])
        cycles, low = lowest_energy_cycles(model, model.bqm, ss)
        if abs(low["E_lowest"] - it1["E_best"]) > GS_EPS:
            raise BugAbort("Basis-SampleSet passt nicht zum Basis-Record",
                           {**head, "E_lowest": low["E_lowest"], "E_best": it1["E_best"]})
        if low["E_lowest"] <= spec["E_min"] + GS_EPS:
            raise BugAbort("Gescheiterter Basis-Run erreicht E_min", head)
        return {**head, "triggered": bool(cycles), "base_raw_file": it1["raw_file"],
                "lowest_energy_reads": low,
                "cycles": [cycle_json(c) for c in cycles.values()]}
    except BugAbort as e:
        return {"bug": {"message": str(e), "dump": e.dump, "record": head}}


def no_trigger_record(spec, trigger, solver):
    return {**header(spec, solver), "status": "no_trigger", "trigger": trigger,
            "extra_iterations": 0, "cegar": None, "control": None, "error": None,
            "timestamp_end": now_iso()}


# ---------------------------------------------------------------------------
# SA: ein Run komplett in einem Worker
# ---------------------------------------------------------------------------
def sa_beta_range(bqm):
    """Standard-beta_range von dwave-samplers fuer dieses BQM (exakt der Wert,
    den SimulatedAnnealingSampler ohne beta_range waehlt)."""
    from dwave.samplers.sa.sampler import _default_ising_beta_range
    s = bqm.spin
    return tuple(float(b) for b in _default_ising_beta_range(dict(s.linear),
                                                              dict(s.quadratic)))


def sa_job(spec):
    """Worker: beide Zweige eines SA-Runs. Seeds wie im Hauptlauf
    (42 + r + 1000(i - 1)), in beiden Zweigen derselbe Seed pro Iteration.
    Temperatur: in beiden Zweigen fest der Standard-beta_range des BASIS-QUBOs
    (sonst verschieben die Zyklus-Terme den automatischen Temperaturverlauf
    des CEGAR-Zweigs; die Kontrolle bleibt dadurch bitgleich)."""
    head = header(spec, "SA")
    try:
        inst, model, ref = FR._setup(spec)
        st = RunState(spec, inst, model, ref, spec["trigger"])
        sampler = SimulatedAnnealingSampler()
        beta = sa_beta_range(model.bqm)
        while True:
            steps = st.pending()
            if not steps:
                break
            for branch, it in steps:
                bqm = st.bqm(branch)
                seed = sa_seed(spec["run_index"], it)
                t0, c0 = time.perf_counter(), time.process_time()
                ss = sampler.sample(bqm, num_reads=SA_NUM_READS,
                                    num_sweeps=SA_NUM_SWEEPS, seed=seed,
                                    beta_range=beta)
                extra = {"seed": seed, "num_reads_requested": SA_NUM_READS,
                         "num_sweeps": SA_NUM_SWEEPS, "beta_range": list(beta),
                         "cpu_time_s": time.process_time() - c0,
                         "wall_time_s": time.perf_counter() - t0}
                rr = raw_rel(spec, branch, it)
                write_gz_json(spec["run_dir"] / rr, ss.to_serializable())
                st.apply(branch, it, bqm, ss, extra, rr)
        return st.record(head)
    except BugAbort as e:
        return {"bug": {"message": str(e), "dump": e.dump, "record": head}}
    except Exception as e:
        return FR._error_record(head, e)


# ---------------------------------------------------------------------------
# QA: Re-Embedding (Worker) und ein QPU-Aufruf (Hauptprozess)
# ---------------------------------------------------------------------------
def reembed_job(args):
    """Worker: Warmstart-Re-Embedding (gleiches Verfahren wie der Hauptlauf).
    Braucht E.init_worker als Pool-Initializer."""
    idx, bqm, prev, seed = args
    emb, meta = E.reembed_warm(bqm, prev, E._EDGES, seed)
    meta = {k: v for k, v in meta.items() if k != "chain_lengths"}
    return idx, emb, meta


def qa_sample(bqm, emb, spec, base, sinfo, on_call, log):
    """Ein QPU-Aufruf mit festem Embedding; Einstellungen exakt wie im
    Hauptlauf (final_experiment.runner.qa_run). -> (SampleSet, extra)"""
    from dwave.embedding.chain_strength import uniform_torque_compensation
    from sampling import make_sampler

    cs_pref = PARAMS[spec["encoding"]]["cs_prefactor"]
    # Chain-Strength auf der SPIN-Form wie im Hauptlauf (sonst 4x zu stark).
    cs = float(uniform_torque_compensation(bqm.spin, prefactor=cs_pref))
    sampler = make_sampler(base, emb, {})
    t0 = time.perf_counter()

    def call():
        ss = sampler.sample(bqm, num_reads=QA_NUM_READS,
                            annealing_time=spec["annealing_time_us"],
                            chain_strength=cs, auto_scale=True,
                            answer_mode="raw", chain_break_fraction=True)
        ss.resolve()
        return ss

    ss, attempts = FR._with_retries(call, log)
    wall = time.perf_counter() - t0
    timing = dict(ss.info.get("timing", {}))
    qpu_us = int(timing.get("qpu_access_time", 0))
    extra = {}
    try:
        on_call(qpu_us)
    except Exception as e:
        log(f"      [!] QPU-Zeit nicht verbucht ({type(e).__name__}: {e})")
        extra["budget_booking_failed"] = True
    st = E.chain_stats(emb)
    names = ss.record.dtype.names
    cbf = (ss.record.chain_break_fraction if "chain_break_fraction" in names
           else np.zeros(len(ss.record)))
    extra.update({
        "num_reads_requested": QA_NUM_READS,
        "annealing_time_us": spec["annealing_time_us"],
        "chain_strength": cs, "chain_strength_prefactor": cs_pref,
        "chain_break_fraction_mean": float(np.mean(cbf)),
        "chain_break_fraction_max": float(np.max(cbf)),
        "embedding_sha256": sha256_text(dumps(sorted(
            (int(v), sorted(map(int, c))) for v, c in emb.items()))),
        "embedding_max_chain": st["max_chain_length"],
        "embedding_physical_qubits": st["physical_qubits"],
        "timing": timing, "qpu_access_time_us": qpu_us,
        "wall_time_s": wall, "network_overhead_s": wall - qpu_us / 1e6,
        "solver_id": sinfo["solver_id"], "graph_id": sinfo["graph_id"],
        "solver_properties_sha256": sinfo.get("properties_sha256"),
        "problem_id": ss.info.get("problem_id"), "attempts": attempts})
    return ss, extra

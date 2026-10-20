"""Unit-Tests fuer src/qubo/violations.py (ohne pytest).

Aufruf: python experiments/dataset/tests/test_violations.py
Handgebaute Spielfelder pruefen jede Regel einzeln, fuer beide Encodings.
Die Tests auf echten Instanzen und Reads brauchen den lokalen Hauptlauf
(results/final_experiment/2026-10-18_17-59-00).
"""
import json
import random
import sys
import time
import traceback
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "src"))
import final_experiment  # noqa: E402,F401  (setzt die Modulpfade)
from final_experiment.config import GS_EPS  # noqa: E402
from final_experiment.model import (Model, load_instance, preprocess,  # noqa: E402
                                    grid_to_board, restrict)
from qubo import reconstruct  # noqa: E402
from qubo.cycles import find_genuine_cycles  # noqa: E402
from qubo.qubo_edge import enumerate_edge_vars  # noqa: E402
from qubo.violations import ReadChecker  # noqa: E402
from benchmark_stats import categorize_violations  # noqa: E402
from solution_verifier import verify  # noqa: E402
from cycle_static_local.core import load_sampleset  # noqa: E402

BASE_RUN = ROOT / "results" / "final_experiment" / "2026-10-18_17-59-00"
LETTERS = "abcdefgh"


# ---------------------------------------------------------------- Hilfen

def make_inst(W, H, endpoints):
    K = len(endpoints)
    assert sorted(endpoints) == list(range(K))
    assert all(len(p) == 2 for p in endpoints.values()), endpoints

    def neighbors(x, y):
        return [(x + dx, y + dy) for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1))
                if 0 <= x + dx < W and 0 <= y + dy < H]

    return SimpleNamespace(
        WIDTH=W, HEIGHT=H, NUM_COLORS=K, ENDPOINTS=endpoints,
        neighbors=neighbors, cell_index=lambda x, y: y * W + x,
        variable_index=lambda x, y, c: (y * W + x) * K + c,
        is_endpoint=lambda x, y, c: (x, y) in endpoints.get(c, []))


def board_case(*rows):
    """Spielfeld aus Zeilen mit Tokens: Grossbuchstabe = Endpunkt dieser
    Farbe, Kleinbuchstaben = Farben einer freien Zelle (mehrere Buchstaben =
    mehrfarbig), '.' = keine Farbe. -> (inst, cols {(x, y): set})"""
    grid = [r.split() for r in rows]
    endpoints, cols = {}, {}
    for y, row in enumerate(grid):
        for x, t in enumerate(row):
            if t.isupper():
                c = LETTERS.index(t.lower())
                endpoints.setdefault(c, []).append((x, y))
                cols[(x, y)] = {c}
            else:
                cols[(x, y)] = set() if t == "." else {LETTERS.index(ch) for ch in t}
    return make_inst(len(grid[0]), len(grid), endpoints), cols


def cell_sample(inst, cols):
    """Wie im BQM: Endpunkt-Variablen fehlen (fixiert)."""
    term = {p for pts in inst.ENDPOINTS.values() for p in pts}
    return {inst.variable_index(x, y, c): 1
            for (x, y), cs in cols.items() if (x, y) not in term for c in cs}


def edge_sample(inst, var_of, cols, cut=()):
    """Aktive Kante (p, q, c), wenn beide Zellen Farbe c tragen, ausser den
    Kanten in cut [((x1, y1), (x2, y2), c), ...]."""
    W = inst.WIDTH
    cut = {(frozenset((p, q)), c) for p, q, c in cut}
    s = {}
    for (a, b, c), v in var_of.items():
        p, q = (a % W, a // W), (b % W, b // W)
        s[v] = int(c in cols[p] and c in cols[q] and (frozenset((p, q)), c) not in cut)
    return s


def check(rows, encoding, cut=(), ref_rows=None):
    inst, cols = board_case(*rows)
    ref = None
    if ref_rows is not None:
        _, rc = board_case(*ref_rows)
        ref = {p: next(iter(cs)) for p, cs in rc.items()}
    if encoding == "cell":
        return ReadChecker(inst, "cell", ref).check(cell_sample(inst, cols))
    var_of = enumerate_edge_vars(inst)
    return ReadChecker(inst, "edge", ref, var_of).check(edge_sample(inst, var_of, cols, cut))


def expect(res, **want):
    for k, v in want.items():
        assert res[k] == v, f"{k}: erwartet {v}, bekommen {res[k]} ({res})"


STRAIGHT = ("A a a a A",
            "B b b b B",
            "C c c c C")
CYCLE_ROWS = ("A a a a A",
              "B b b b B",
              "a a . . .",
              "a a . . .")


# ---------------------------------------------------- handgebaute Faelle

def test_reference_solution_is_clean():
    for enc in ("cell", "edge"):
        r = check(STRAIGHT, enc, ref_rows=STRAIGHT)
        expect(r, **{"class": "solution", "coverage": 0, "degree": 0, "n_cycles": 0,
                     "disconnected_cells": 0, "correct_cells": 9, "n_free_cells": 9,
                     "hamming": 0})
        if enc == "edge":
            expect(r, edge_degree=0, edge_cycles=0)


def test_self_touch_is_degree_violation():
    """P6: Pfad A-(1,0)-(1,1)-(0,1)-(0,2)-A' beruehrt sich zweimal selbst.
    Auf dem Spielfeld 4 Grad-Verletzungen, in beiden Encodings; die Kanten
    selbst sind konsistent (edge_degree 0)."""
    rows = ("A a",
            "a a",
            "a A")
    cut = [((0, 0), (0, 1), 0), ((1, 1), (1, 2), 0)]
    for enc in ("cell", "edge"):
        r = check(rows, enc, cut=cut)
        expect(r, **{"class": "invalid", "coverage": 0, "degree": 4, "n_cycles": 0,
                     "disconnected_cells": 0})
    expect(check(rows, "edge", cut=cut), edge_degree=0, edge_cycles=0)


def test_isolated_2x2_cycle():
    for enc in ("cell", "edge"):
        r = check(CYCLE_ROWS, enc)
        expect(r, **{"class": "cycle", "n_cycles": 1, "cycle_lengths": [4],
                     "disconnected_cells": 0, "degree": 0, "coverage": 6,
                     "coverage_empty": 6, "coverage_multi": 0})
    expect(check(CYCLE_ROWS, "edge"), edge_cycles=1, edge_degree=0)


def test_ring_with_missing_edge():
    """Edge: 4 Zellen im Ring, aber nur 3 aktive Kanten. Auf dem Spielfeld
    ein echter Zyklus, auf den Kanten keiner (zwei offene Enden)."""
    r = check(CYCLE_ROWS, "edge", cut=[((0, 3), (1, 3), 0)])
    expect(r, **{"class": "cycle", "n_cycles": 1, "edge_cycles": 0, "edge_degree": 2})


def test_ring_of_8_around_hole():
    rows = ("A a a a A",
            "B b b b B",
            "a a a . .",
            "a . a . .",
            "a a a . .")
    for enc in ("cell", "edge"):
        expect(check(rows, enc), n_cycles=1, cycle_lengths=[8], degree=0,
               disconnected_cells=0)
    expect(check(rows, "edge"), edge_cycles=1)


def test_solid_block_is_no_cycle():
    """2x3-Block ohne Endpunkt: die mittleren Zellen haben 3 gleichfarbige
    Nachbarn -> kein Zyklus, sondern Grad-Verletzung und Bruchstueck."""
    rows = ("A a a a A",
            "B b b b B",
            "a a a . .",
            "a a a . .")
    for enc in ("cell", "edge"):
        expect(check(rows, enc), **{"class": "invalid", "n_cycles": 0, "degree": 2,
                                    "disconnected_cells": 6})
    expect(check(rows, "edge"), edge_degree=2, edge_cycles=0)
    # Kanten bilden einen 6er-Ring (Mittelkante aus): Kanten-Zyklus, aber auf
    # dem Spielfeld beruehren sich die Zellen -> weiterhin kein echter Zyklus
    r = check(rows, "edge", cut=[((1, 2), (1, 3), 0)])
    expect(r, **{"n_cycles": 0, "degree": 2, "edge_cycles": 1, "edge_degree": 0})


def test_fragments_and_broken_path():
    rows = ("A a . a A",
            "B b b b B",
            ". a a . .")
    for enc in ("cell", "edge"):
        # Pfad a gerissen: (1,0) und (3,0) je nur mit einem Endpunkt verbunden;
        # Bruchstueck (1,2)-(2,2) ohne Endpunkt
        expect(check(rows, enc), **{"class": "invalid", "n_cycles": 0,
                                    "disconnected_cells": 4, "coverage_empty": 4,
                                    "degree": 4})


def test_loop_attached_to_path_is_no_cycle():
    rows = ("A a a a A",
            ". a a . .",
            "B b b b B")
    for enc in ("cell", "edge"):
        expect(check(rows, enc), **{"class": "invalid", "n_cycles": 0, "degree": 2,
                                    "disconnected_cells": 0})
    expect(check(rows, "edge"), edge_cycles=0, edge_degree=2)


def test_ring_through_endpoint_is_no_cycle():
    """Ring durch den Endpunkt A, A' liegt getrennt: kein echter Zyklus (ein
    Endpunkt liegt darin), sondern Bruchstueck + Grad-Fehler an beiden
    Endpunkten."""
    rows = ("A a . A",
            "a a . .",
            "B b b B")
    for enc in ("cell", "edge"):
        expect(check(rows, enc), **{"class": "invalid", "n_cycles": 0, "degree": 2,
                                    "disconnected_cells": 3})
    expect(check(rows, "edge"), edge_cycles=0, edge_degree=2)


def test_multicolor_cell_counts_for_each_color():
    rows = (". A .",
            "B ab B",
            ". A .")
    for enc in ("cell", "edge"):
        expect(check(rows, enc), **{"class": "invalid", "degree": 0, "coverage": 5,
                                    "coverage_multi": 1, "coverage_empty": 4,
                                    "n_cycles": 0, "disconnected_cells": 0})
    expect(check(rows, "edge"), edge_degree=0)
    # zum Vergleich der alte Verifier: mehrfarbig = farblos -> 4 Grad-Fehler
    inst, cols = board_case(*rows)
    board = reconstruct(inst, cell_sample(inst, cols), encoding="cell")
    assert categorize_violations(verify(inst, board))["degree"] == 4


def test_terminal_degree_is_checked():
    """Die Farbe eines Endpunkts ist nie verletzt, sein Grad (genau 1) schon."""
    rows = ("A a a",
            "a a A")
    for enc in ("cell", "edge"):
        expect(check(rows, enc), degree=4)
    inst, cols = board_case(*rows)
    board = reconstruct(inst, cell_sample(inst, cols), encoding="cell")
    assert categorize_violations(verify(inst, board))["degree"] == 4


def test_endpoint_variables_are_ignored():
    """Cell: Endpunkt-Variablen im Read (eigene Farbe 0, fremde Farbe 1)
    aendern nichts - Endpunkte tragen per Definition ihre Farbe."""
    inst, cols = board_case(*STRAIGHT)
    s = cell_sample(inst, cols)
    for c, pts in inst.ENDPOINTS.items():
        for (x, y) in pts:
            s[inst.variable_index(x, y, c)] = 0
            s[inst.variable_index(x, y, (c + 1) % inst.NUM_COLORS)] = 1
    expect(ReadChecker(inst, "cell").check(s), **{"class": "solution", "coverage": 0,
                                                  "degree": 0})


def test_edge_missing_terminal_edge():
    """Edge: Endpunkt ohne aktive Kante. Das dekodierte Spielfeld ist eine
    Loesung, die Kanten-Sicht zeigt die zwei fehlenden Enden."""
    r = check(STRAIGHT, "edge", cut=[((0, 0), (1, 0), 0)], ref_rows=STRAIGHT)
    expect(r, **{"class": "solution", "degree": 0, "edge_degree": 2, "edge_cycles": 0,
                 "correct_cells": 9, "hamming": 1})


def test_hamming_and_correct_cells():
    wrong = ("A a a a A",
             "B b c b B",
             "C c c c C")
    # cell: x_{(2,1),b} 1->0 und x_{(2,1),c} 0->1
    expect(check(wrong, "cell", ref_rows=STRAIGHT), correct_cells=8, hamming=2)
    # edge: (1,1)-(2,1)b, (2,1)-(3,1)b aus; (2,1)-(2,2)c an
    expect(check(wrong, "edge", ref_rows=STRAIGHT), correct_cells=8, hamming=3)
    # Hilfsvariablen zaehlen nicht
    inst, cols = board_case(*STRAIGHT)
    s = cell_sample(inst, cols)
    s[10_000] = 1
    ref = {p: next(iter(cs)) for p, cs in cols.items()}
    expect(ReadChecker(inst, "cell", ref).check(s), hamming=0)


# ------------------------------------------------ echte Instanzen und Reads

_MODELS = {}


def real(inst_id, enc):
    if (inst_id, enc) not in _MODELS:
        man = json.loads((BASE_RUN / "manifest.json").read_text(encoding="utf-8"))
        pre = json.loads((BASE_RUN / "preflight.json").read_text(encoding="utf-8"))
        rec = next(r for r in man["instances"] if r["id"] == inst_id)
        inst = load_instance(rec["path"])
        model = Model(inst, enc, preprocess(inst)[0])
        ref = grid_to_board(rec["reference_solution"])
        e_min = pre["instances"][inst_id]["encodings"][enc]["E_min"]
        _MODELS[(inst_id, enc)] = (inst, model, ref, e_min,
                                   ReadChecker(inst, enc, ref, model.var_of))
    return _MODELS[(inst_id, enc)]


def compare_with_old(inst, model, chk, sample, res):
    """Wo die Definitionen zusammenfallen, muss das Ergebnis mit dem alten
    Verifier und find_genuine_cycles uebereinstimmen."""
    board = reconstruct(inst, sample, encoding=model.encoding, allowed=model.allowed)
    viol = verify(inst, board)
    assert (res["class"] == "solution") == (not viol), (res, viol)
    if res["coverage_multi"] == 0:
        cats = categorize_violations(viol)
        assert res["coverage"] == cats["coverage"], (res, cats)
        assert res["degree"] == cats["degree"], (res, cats)
        if model.encoding == "cell":
            assert res["n_cycles"] == len(find_genuine_cycles(inst, "cell", board=board))


REAL_IDS = ["5x5_normal_v1", "6x6_normal_v12", "7x7_normal_v1", "8x8_normal_v1",
            "10x10_normal_v1"]


def test_reference_solutions_real():
    for inst_id in REAL_IDS:
        for enc in ("cell", "edge"):
            inst, model, ref, e_min, chk = real(inst_id, enc)
            s = model.board_sample(ref)
            assert abs(model.bqm.energy(restrict(s, model.bqm)) - e_min) < GS_EPS
            r = chk.check(s)
            expect(r, **{"class": "solution", "coverage": 0, "degree": 0, "n_cycles": 0,
                         "disconnected_cells": 0, "hamming": 0,
                         "correct_cells": r["n_free_cells"]})
            if enc == "edge":
                expect(r, edge_degree=0, edge_cycles=0)


def test_random_flips_match_old_verifier():
    rng = random.Random(7)
    for inst_id in REAL_IDS:
        for enc in ("cell", "edge"):
            inst, model, ref, _, chk = real(inst_id, enc)
            base = model.board_sample(ref)
            logical = sorted(chk.ref_bits)
            for _ in range(150):
                k = rng.randint(1, 8)
                flip = rng.sample(logical, k)
                s = dict(base)
                for v in flip:
                    s[v] = 1 - s.get(v, 0)
                r = chk.check(s)
                assert r["hamming"] == k, (r["hamming"], k)
                compare_with_old(inst, model, chk, s, r)


def test_real_reads_base_run():
    """Echte Reads des Hauptlaufs: gleiche Klassen wie der alte Verifier, und
    die Loesungs-Reads bei E_min stimmen mit dem Record ueberein."""
    n_reads, t_check, picked = 0, 0.0, 0
    for arm in ("sa_cell", "sa_edge", "qa_cell", "qa_edge"):
        enc = arm.split("_")[1]
        seen = {}
        for line in open(BASE_RUN / f"runs_{arm}.jsonl", encoding="utf-8"):
            rec = json.loads(line)
            if not rec["iterations"] or rec["instance"] in seen:
                continue
            if seen and len(seen) >= 4:
                break
            want = "solved" if len(seen) % 2 == 0 else "no_ground_state"
            if rec["status"] != want:
                continue
            seen[rec["instance"]] = want
            it = rec["iterations"][0]
            inst, model, ref, e_min, chk = real(rec["instance"], enc)
            ss = load_sampleset(BASE_RUN / it["raw_file"])
            order = list(ss.variables)
            bv = list(model.bqm.variables)
            idx = [order.index(v) for v in bv]
            energies = model.bqm.energies((ss.record.sample[:, idx], bv))
            valid_at_min = 0
            for row, occ, e in zip(ss.record.sample, ss.record.num_occurrences, energies):
                s = dict(zip(order, (int(b) for b in row)))
                t0 = time.perf_counter()
                r = chk.check(s)
                t_check += time.perf_counter() - t0
                n_reads += 1
                compare_with_old(inst, model, chk, s, r)
                if r["class"] == "solution":
                    assert r["hamming"] == 0 or e > e_min + GS_EPS, r
                    if e <= e_min + GS_EPS:
                        valid_at_min += int(occ)
            assert valid_at_min == it["reads_at_E_min_by_class"]["valid"], \
                (arm, rec["instance"], valid_at_min, it["reads_at_E_min_by_class"])
            picked += 1
    assert picked == 16, picked
    print(f"      {n_reads} verschiedene Reads, {1000 * t_check / n_reads:.2f} ms pro Read")


TESTS = [test_reference_solution_is_clean, test_self_touch_is_degree_violation,
         test_isolated_2x2_cycle, test_ring_with_missing_edge, test_ring_of_8_around_hole,
         test_solid_block_is_no_cycle, test_fragments_and_broken_path,
         test_loop_attached_to_path_is_no_cycle, test_ring_through_endpoint_is_no_cycle,
         test_multicolor_cell_counts_for_each_color,
         test_terminal_degree_is_checked, test_endpoint_variables_are_ignored,
         test_edge_missing_terminal_edge, test_hamming_and_correct_cells,
         test_reference_solutions_real, test_random_flips_match_old_verifier,
         test_real_reads_base_run]

if __name__ == "__main__":
    failed = 0
    for t in TESTS:
        try:
            t()
            print(f"OK    {t.__name__}")
        except Exception:
            failed += 1
            print(f"FEHLER {t.__name__}")
            traceback.print_exc()
    print(f"\n{len(TESTS) - failed}/{len(TESTS)} Tests bestanden")
    sys.exit(1 if failed else 0)

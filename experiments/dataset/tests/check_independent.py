"""Unabhaengige Nachrechnung der Read-Spalten eines gebauten Datensatzes.

Aufruf: python experiments/dataset/tests/check_independent.py <datensatz_dir>
        [--iterations_per_group=100] [--reads_per_iteration=40]

Die Verletzungen werden hier NICHT mit qubo.violations.ReadChecker gerechnet,
sondern neu und anders implementiert (networkx, direkt aus den Definitionen
im README des Datensatzes): Farben je Zelle aus den Bits, Coverage, Grad,
echte Zyklen, Bruchstuecke, Kanten-Sicht bei edge, korrekte Zellen,
Hamming gegen instance_arm.solution_packed, Klasse. Eingaben kommen nur aus
dem Datensatz (Bitstrings, Instanzen, Loesung); aus dem Code wird nur die
Nummerierung der Kanten-Variablen (enumerate_edge_vars) uebernommen.
Stichprobe: je (Arm, Zweig) zufaellige Iterationen, je Iteration zufaellige Reads.
"""
import argparse
import json
import random
import sys
from pathlib import Path

import networkx as nx
import numpy as np
import pandas as pd
import pyarrow.parquet as pq

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "src"))
import final_experiment  # noqa: E402,F401
from final_experiment.model import load_instance, preprocess  # noqa: E402
from qubo.qubo_edge import enumerate_edge_vars  # noqa: E402

COLS = ["coverage", "coverage_empty", "coverage_multi", "degree", "n_cycles", "disconnected_cells",
        "correct_cells", "hamming", "edge_degree", "edge_cycles", "class"]


def nbrs(p, W, H):
    x, y = p
    return [(a, b) for a, b in ((x - 1, y), (x + 1, y), (x, y - 1), (x, y + 1)) if 0 <= a < W and 0 <= b < H]


def violations(bits, enc, W, H, K, term, ref, edges_of, logical_sol):
    """bits: {var: 0/1}; term: {(x,y): farbe}; ref: {(x,y): farbe};
    edges_of: {var: ((x1,y1),(x2,y2),c)} (edge); logical_sol: {var: bit}."""
    cells = [(x, y) for y in range(H) for x in range(W)]
    col = {p: set() for p in cells if p not in term}
    active = []
    if enc == "cell":
        for v, b in bits.items():
            if b and v < W * H * K:
                idx, c = divmod(v, K)
                p = (idx % W, idx // W)
                if p in col:
                    col[p].add(c)
    else:
        for v, b in bits.items():
            if b and v in edges_of:
                p, q, c = edges_of[v]
                active.append((p, q, c))
                for r in (p, q):
                    if r in col:
                        col[r].add(c)
    for p, c in term.items():
        col[p] = {c}
    out = {"coverage_empty": sum(1 for p, s in col.items() if p not in term and not s),
           "coverage_multi": sum(1 for p, s in col.items() if p not in term and len(s) > 1)}
    out["coverage"] = out["coverage_empty"] + out["coverage_multi"]
    out["degree"] = sum(1 for p in cells for c in col[p]
                        if sum(c in col[q] for q in nbrs(p, W, H)) != (1 if term.get(p) == c else 2))
    cyc, disc = 0, 0
    for c in range(K):
        G = nx.Graph()
        G.add_nodes_from(p for p in cells if c in col[p])
        G.add_edges_from((p, q) for p in G for q in nbrs(p, W, H) if q in G)
        for comp in nx.connected_components(G):
            t = [p for p in comp if term.get(p) == c]
            if len(t) == 2:
                continue
            if not t and all(d == 2 for _, d in G.subgraph(comp).degree()):
                cyc += 1
            else:
                disc += sum(1 for p in comp if p not in term)
    out["n_cycles"], out["disconnected_cells"] = cyc, disc
    out["class"] = ("solution" if out["coverage"] == out["degree"] == cyc == disc == 0
                    else "cycle" if cyc else "invalid")
    out["correct_cells"] = sum(1 for p in cells if p not in term and col[p] == {ref[p]})
    out["hamming"] = sum(1 for v, b in logical_sol.items() if int(bits.get(v, 0)) != b)
    out["edge_degree"] = out["edge_cycles"] = None
    if enc == "edge":
        bad, ecyc = 0, 0
        for c in range(K):
            G = nx.Graph()
            G.add_edges_from((p, q) for p, q, cc in active if cc == c)
            for p, d in G.degree():
                bad += d != (1 if term.get(p) == c else 2)
            bad += sum(1 for p, cc in term.items() if cc == c and p not in G)
            for comp in nx.connected_components(G):
                if not any(p in term for p in comp) and all(d == 2 for _, d in G.subgraph(comp).degree()):
                    ecyc += 1
        out["edge_degree"], out["edge_cycles"] = bad, ecyc
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("dir")
    ap.add_argument("--iterations_per_group", type=int, default=100)
    ap.add_argument("--reads_per_iteration", type=int, default=40)
    a = ap.parse_args()
    d = Path(a.dir)
    it = pd.read_parquet(d / "iterations.parquet")
    inst = pd.read_parquet(d / "instances.parquet").set_index("instance")
    ia = pd.read_parquet(d / "instance_arm.parquet")
    rng = random.Random(2026)
    pick = []
    for _, g in it.groupby(["arm", "branch"]):
        pick += rng.sample(list(g.iteration_uid), min(a.iterations_per_group, len(g)))
    pick = sorted(pick)
    flt = [("iteration_uid", "in", pick)]
    reads = pq.read_table(d / "reads.parquet", filters=flt).to_pandas()
    smp = pq.read_table(d / "reads_samples.parquet", filters=flt,
                        columns=["iteration_uid", "read", "sample_packed"]).to_pandas()
    var = pq.read_table(d / "sample_variables.parquet", filters=flt,
                        columns=["iteration_uid", "variables"]).to_pandas().set_index("iteration_uid")
    reads = reads.merge(smp, on=["iteration_uid", "read"])
    itx = it.set_index("iteration_uid")
    cache, n, bad = {}, 0, []
    for u, g in reads.groupby("iteration_uid"):
        r = itx.loc[u]
        enc = r.encoding
        key = (r.instance, enc)
        if key not in cache:
            ii = inst.loc[r.instance]
            W, H, K = int(ii.width), int(ii.height), int(ii.k)
            term = {tuple(p): int(c) for c, pts in json.loads(ii.endpoints).items() for p in pts}
            ref = {(x, y): c for y, row in enumerate(json.loads(ii.reference_solution))
                   for x, c in enumerate(row)}
            row_a = ia[(ia.instance == r.instance) & (ia.encoding == enc)].iloc[0]
            sv = list(row_a.solution_variables)
            sb = np.unpackbits(np.frombuffer(row_a.solution_packed, np.uint8))[:len(sv)]
            logical = {int(v): int(b) for v, b in zip(sv, sb) if v < row_a.n_logical}
            edges_of = {}
            if enc == "edge":
                m = load_instance(ii.path)
                for (p, q, c), v in enumerate_edge_vars(m, preprocess(m)[0]).items():
                    edges_of[v] = ((p % W, p // W), (q % W, q // W), c)
            cache[key] = (W, H, K, term, ref, edges_of, logical)
        W, H, K, term, ref, edges_of, logical = cache[key]
        order = list(var.loc[u, "variables"])
        rows = g.sample(min(a.reads_per_iteration, len(g)), random_state=rng.randint(0, 10 ** 6))
        for _, x in rows.iterrows():
            b = np.unpackbits(np.frombuffer(x.sample_packed, np.uint8))[:len(order)]
            got = violations(dict(zip(order, b.tolist())), enc, W, H, K, term, ref, edges_of, logical)
            for c in COLS:
                want = x[c]
                if not (got[c] == want or (got[c] is None and pd.isna(want))):
                    bad.append((int(u), int(x.read), c, want, got[c]))
            n += 1
    by = it[it.iteration_uid.isin(pick)].groupby(["arm", "branch"]).size().to_dict()
    print(f"{n} Reads aus {len(pick)} Iterationen nachgerechnet, Stichprobe je (Arm, Zweig): {by}")
    print(f"Klassen in der Stichprobe: {reads['class'].value_counts().to_dict()}")
    if bad:
        print(f"{len(bad)} ABWEICHUNGEN, z. B. {bad[:5]}")
        return 1
    print("OK - alle Read-Spalten stimmen mit der unabhaengigen Implementierung ueberein")
    return 0


if __name__ == "__main__":
    sys.exit(main())

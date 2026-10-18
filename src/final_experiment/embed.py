"""Phase `embed` (Abschnitt 9): Hardware-Graph einmal holen, alle Embeddings
offline und parallel berechnen und cachen.

- minorminer.find_embedding, Seeds 0-4, tries=20, chainlength_patience=30,
  timeout=100 s pro Seed; bestes Embedding: kleinste max. Chain-Laenge ->
  kleinste Std. der Chain-Laengen -> wenigste physische Qubits.
- Pro Seed geloggt: Erfolg, timeout_hit, Wall-Zeit, Qubits, alle Chain-Laengen.
- Kein Seed erfolgreich -> not_embeddable (QA wird fuer diese Kombination
  uebersprungen, SA laeuft trotzdem).
"""
import statistics
import time

import networkx as nx
from minorminer import find_embedding

from .config import (ROOT, SOLVER_NAME, EMBED_SEEDS, EMBED_TRIES, EMBED_PATIENCE,
                     EMBED_TIMEOUT_S)
from .io import atomic_write_json, read_json, sha256_text, dumps
from .model import load_instance, preprocess, Model, bqm_sha256

MOCK_TOPOLOGY = ("zephyr", [12, 4])     # gleiche Form wie Advantage2


def make_base_sampler(mock, token=None):
    """Echter DWaveSampler (Advantage2_system1 fest, kein Fallback) oder Mock."""
    if mock:
        from dwave.samplers import SimulatedAnnealingSampler
        from dwave.system.testing import MockDWaveSampler
        return MockDWaveSampler(topology_type=MOCK_TOPOLOGY[0],
                                topology_shape=MOCK_TOPOLOGY[1],
                                parameter_warnings=False,
                                substitute_sampler=SimulatedAnnealingSampler(),
                                substitute_kwargs={"num_sweeps": 200})
    from dwave.system import DWaveSampler
    return DWaveSampler(token=token, solver=SOLVER_NAME)


def solver_info(base, mock):
    props = base.properties
    keep = ("chip_id", "topology", "num_qubits", "annealing_time_range",
            "num_reads_range", "problem_run_duration_range",
            "default_annealing_time", "default_programming_thermalization",
            "default_readout_thermalization", "h_range", "j_range",
            "extended_j_range", "problem_timing_data")
    snap = {k: props.get(k) for k in keep if k in props}
    if mock:
        return {"solver_id": "MockDWaveSampler", "graph_id": "mock-zephyr-12-4",
                "mock": True, "properties": snap}
    return {"solver_id": base.solver.name, "graph_id": base.solver.graph_id,
            "mock": False, "properties": snap}


def edgelist_sha256(edgelist):
    return sha256_text(dumps(sorted([min(u, v), max(u, v)] for u, v in edgelist)))


def hardware_graph_record(base, mock):
    edges = [[int(u), int(v)] for u, v in base.edgelist]
    return {**solver_info(base, mock), "nodelist": [int(q) for q in base.nodelist],
            "edgelist": edges, "edgelist_sha256": edgelist_sha256(edges)}


def chain_stats(embedding):
    lens = sorted(len(c) for c in embedding.values())
    hist = {}
    for n in lens:
        hist[str(n)] = hist.get(str(n), 0) + 1
    return {"physical_qubits": sum(lens), "max_chain_length": lens[-1],
            "mean_chain_length": sum(lens) / len(lens),
            "median_chain_length": statistics.median(lens),
            "std_chain_length": statistics.pstdev(lens) if len(lens) > 1 else 0.0,
            "chain_lengths": lens, "chain_length_histogram": hist}


def source_graph(bqm):
    g = nx.Graph()
    g.add_nodes_from(bqm.variables)
    g.add_edges_from(bqm.quadratic.keys())
    return g


def _complete(emb, bqm):
    return bool(emb) and not (set(bqm.variables) - set(emb))


_EDGES = None


def init_worker(hw_path):
    """Pool-Initializer: Hardware-Graph einmal pro Worker laden."""
    global _EDGES
    _EDGES = [tuple(e) for e in read_json(hw_path)["edgelist"]]


def embed_job(args):
    """Worker: alle Seeds fuer eine (Instanz, Encoding)."""
    rec, encoding = args
    inst = load_instance(rec["path"])
    allowed = preprocess(inst)[0]
    m = Model(inst, encoding, allowed)
    src = source_graph(m.bqm)
    per_seed, best = [], None
    for seed in EMBED_SEEDS:
        t0 = time.perf_counter()
        emb = find_embedding(src, _EDGES, tries=EMBED_TRIES,
                             chainlength_patience=EMBED_PATIENCE,
                             timeout=EMBED_TIMEOUT_S, random_seed=seed)
        wall = time.perf_counter() - t0
        ok = _complete(emb, m.bqm)
        row = {"instance": rec["id"], "encoding": encoding, "seed": seed,
               "success": ok, "wall_s": wall,
               "timeout_hit": wall >= EMBED_TIMEOUT_S - 0.5}
        if ok:
            st = chain_stats(emb)
            row.update(st)
            key = (st["max_chain_length"], st["std_chain_length"],
                   st["physical_qubits"])
            if best is None or key < best[0]:
                best = (key, seed, emb, st)
        per_seed.append(row)
    result = {"instance": rec["id"], "encoding": encoding,
              "bqm_sha256": bqm_sha256(m.bqm), "embeddable": best is not None,
              "per_seed": per_seed}
    if best is not None:
        _, seed, emb, st = best
        result.update({"seed": seed, "stats": st,
                       "embedding": {str(v): [int(q) for q in c]
                                     for v, c in emb.items()}})
    return result


def load_embedding(path):
    data = read_json(path)
    if not data or not data.get("embeddable"):
        return None, data
    return {int(v): c for v, c in data["embedding"].items()}, data


def reembed_warm(bqm, prev, edgelist, seed):
    """CEGAR-Re-Embedding: Warmstart mit dem bisherigen Embedding als
    initial_chains, gleiche Parameter; Fallback ohne Warmstart."""
    src = source_graph(bqm)
    init = {v: c for v, c in prev.items() if v in bqm.variables}
    t0 = time.perf_counter()
    emb = find_embedding(src, edgelist, initial_chains=init, tries=EMBED_TRIES,
                         chainlength_patience=EMBED_PATIENCE,
                         timeout=EMBED_TIMEOUT_S, random_seed=seed)
    warm = _complete(emb, bqm)
    if not warm:
        emb = find_embedding(src, edgelist, tries=EMBED_TRIES,
                             chainlength_patience=EMBED_PATIENCE,
                             timeout=EMBED_TIMEOUT_S, random_seed=seed)
    if not _complete(emb, bqm):
        return None, {"warm_start": warm, "wall_s": time.perf_counter() - t0,
                      "success": False}
    return emb, {"warm_start": warm, "wall_s": time.perf_counter() - t0,
                 "success": True, **chain_stats(emb)}

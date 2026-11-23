"""Why does the edge encoding have a longer MEAN but a shorter MAX chain than the cell encoding?

For every instance embeddable in QA (400 us, the embedding used in the comparisons), the BQM
is rebuilt with final_experiment.model and each chain length is related to the variable's
logical degree. Cell variables are split into logical cell variables and Rosenberg auxiliaries
(index >= W*H*K). Output: results/final_dataset_analysis/embedding_chains/chain_structure.md

Usage (repo root): python experiments/dataset/chain_structure.py"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
from final_experiment.model import Model, load_instance, preprocess  # noqa: E402


def main():
    d = ROOT / "results" / "dataset"
    ia = pd.read_parquet(d / "instance_arm.parquet",
                         columns=["instance", "arm", "annealing_time_us", "embeddable", "embedding_sha256",
                                  "embedding_mean_chain_length", "embedding_max_chain_length"])
    emb = pd.read_parquet(d / "embeddings.parquet", columns=["embedding_sha256", "chains"]).drop_duplicates(
        "embedding_sha256").set_index("embedding_sha256")
    paths = pd.read_parquet(d / "instances.parquet", columns=["instance", "path"]).set_index("instance").path
    rows = []
    for enc in ("cell", "edge"):
        sel = ia[(ia.arm == f"qa_{enc}") & (ia.annealing_time_us == 400) & ia.embeddable.astype(bool)]
        for _, r in sel.iterrows():
            inst = load_instance(paths[r.instance])
            m = Model(inst, enc, preprocess(inst)[0])
            chains = {int(k): len(v) for k, v in json.loads(emb.loc[r.embedding_sha256, "chains"]).items()}
            vs = [v for v in chains if v in m.bqm.variables]
            L = np.array([chains[v] for v in vs])
            D = np.array([m.bqm.degree(v) for v in vs])
            aux = np.array([enc == "cell" and v >= m.n_logical for v in vs])
            # the rebuilt chains must reproduce the stored embedding statistics
            assert abs(L.mean() - r.embedding_mean_chain_length) < 1e-9 and L.max() == r.embedding_max_chain_length
            rows.append(dict(enc=enc, variables=len(vs), mean_chain=L.mean(), max_chain=L.max(),
                             single_qubit_chains=(L == 1).mean(), mean_degree=D.mean(),
                             spearman_degree_chain=stats.spearmanr(D, L)[0] if len(set(L)) > 1 else np.nan,
                             aux_share=aux.mean(), chain_aux=L[aux].mean() if aux.any() else np.nan,
                             chain_logical=L[~aux].mean(), degree_aux=D[aux].mean() if aux.any() else np.nan,
                             degree_logical=D[~aux].mean(), longest_is_aux=bool(aux[int(L.argmax())])))
    df = pd.DataFrame(rows)
    g = df.groupby("enc").mean(numeric_only=True)
    out = ROOT / "results" / "final_dataset_analysis" / "embedding_chains"
    out.mkdir(parents=True, exist_ok=True)
    with open(out / "chain_structure.md", "w", encoding="utf-8") as f:
        f.write("# Chain structure of the embeddings (QA 400 us, embeddable instances)\n\n"
                f"Instances: cell {int((df.enc == 'cell').sum())}, edge {int((df.enc == 'edge').sum())}. "
                "Means over the instances of per-embedding values; degree = number of quadratic "
                "couplings of a variable in the BQM; aux = Rosenberg auxiliary variables (cell only).\n\n"
                "| metric | cell | edge |\n|---|---|---|\n")
        for c in g.columns:
            f.write(f"| {c} | {g.loc['cell', c]:.3f} | {g.loc['edge', c]:.3f} |\n")
    print(g.T.round(3))
    print("->", out / "chain_structure.md")


if __name__ == "__main__":
    main()

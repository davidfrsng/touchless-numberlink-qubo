"""Chain lengths of the QA embeddings: cell vs. edge (check of a statement in Sec. 6.3).

Checks the sentence of the paper (Sec. 6.3, cell vs. edge on the QPU):

  "Its mean chain length is higher only because two thirds of the cell variables are auxiliary
   variables with mostly single-qubit chains, while the cell variables themselves need longer
   chains than the edge variables."

on (1) the embeddings of the main run (from the joined dataset) and (2) new embeddings with the
embedding parameters of the main run and several new seeds, every seed kept (no best-of-5
selection), so the check also covers the randomness of minorminer. No QPU access.

Usage (repository root; needs results/dataset and the main run under results/final_experiment):
  python experiments/embedding_chains/run.py --workers=12                 # embed + analyze
  python experiments/embedding_chains/run.py --phase=analyze --run=<ts>   # analyze an existing run
  python experiments/embedding_chains/run.py --workers=4 --seeds=100 \
         --instances=5x5_normal_v1,6x6_normal_v1                           # small test
Output: results/embedding_chains/<timestamp>/ (see README.md).
"""
import argparse
import gzip
import hashlib
import json
import subprocess
import sys
import time
from datetime import datetime, timezone
from multiprocessing import Pool
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
from final_experiment.config import EMBED_PATIENCE, EMBED_TIMEOUT_S, EMBED_TRIES  # noqa: E402
from final_experiment.io import read_json  # noqa: E402
from final_experiment.model import Model, load_instance, preprocess  # noqa: E402

DS = ROOT / "results" / "dataset"
BASE_RUN = ROOT / "results" / "final_experiment" / "2026-10-18_17-59-00"
OUT_ROOT = ROOT / "results" / "embedding_chains"
DEFAULT_SEEDS = (100, 101, 102, 103, 104)     # new seeds, disjoint from seeds 0-4 of the main run
QA_T = 400                                    # embedding of the QA comparisons in the paper
ENCS = ("cell", "edge")
BOOT = 300
COL = {"cell (all)": "#08519c", "cell logical": "#1f77b4", "cell aux": "#9ecae1", "edge": "#ff7f0e"}


# ------------------------------------------------------------------ common

def build(path, enc):
    inst = load_instance(path)                    # path relative to the repository root
    return Model(inst, enc, preprocess(inst)[0])


def summarize(instance, enc, source, m, chains):
    """Per-embedding summary and per-variable arrays (chain length, degree, auxiliary flag)."""
    vs = sorted(m.bqm.variables)
    missing = [v for v in vs if v not in chains]
    if missing:
        raise ValueError(f"{instance}/{enc}/{source}: {len(missing)} variables without a chain")
    L = np.array([len(chains[v]) for v in vs])
    D = np.array([m.bqm.degree(v) for v in vs])
    aux = np.array([enc == "cell" and v >= m.n_logical for v in vs])
    n, n_edges = len(vs), len(m.bqm.quadratic)
    s = dict(instance=instance, enc=enc, source=source, n_vars=n, n_logical=int((~aux).sum()),
             n_aux=int(aux.sum()), n_couplings=n_edges, density=n_edges / (n * (n - 1) / 2),
             frac_aux=aux.mean(), mean_degree=D.mean(), mean_degree_logical=D[~aux].mean(),
             mean_degree_aux=D[aux].mean() if aux.any() else np.nan, max_degree=int(D.max()),
             physical_qubits=int(L.sum()), mean_chain=L.mean(), mean_chain_logical=L[~aux].mean(),
             mean_chain_aux=L[aux].mean() if aux.any() else np.nan,
             frac_aux_len1=(L[aux] == 1).mean() if aux.any() else np.nan,
             frac_logical_len1=(L[~aux] == 1).mean(), max_chain=int(L.max()),
             longest_is_aux=bool(aux[L == L.max()].any()))
    return s, dict(L=L.tolist(), D=D.tolist(), aux=aux.astype(int).tolist())


def embeddable_in_both(instances=None):
    ia = pd.read_parquet(DS / "instance_arm.parquet",
                         columns=["instance", "arm", "annealing_time_us", "embeddable", "embedding_sha256"])
    ia = ia[(ia.annealing_time_us == QA_T) & ia.arm.isin(["qa_cell", "qa_edge"])]
    ok = ia[ia.embeddable.astype(bool)].groupby("instance").arm.nunique()
    both = sorted(ok[ok == 2].index)
    if instances:
        both = [i for i in both if i in set(instances)]
    paths = pd.read_parquet(DS / "instances.parquet", columns=["instance", "path", "N"]).set_index("instance")
    return both, paths, ia


def git_info():
    def run(*a):
        try:
            return subprocess.run(["git", *a], cwd=ROOT, capture_output=True, text=True, timeout=30).stdout.strip()
        except Exception:
            return None
    return {"commit": run("rev-parse", "HEAD"),
            "dirty_files": [l for l in (run("status", "--porcelain") or "").splitlines() if "results/" not in l]}


# ------------------------------------------------------------------ phase embed

_EDGES = None


def _init(hw):
    global _EDGES
    _EDGES = [tuple(e) for e in read_json(hw)["edgelist"]]


def _job(args):
    import networkx as nx
    from minorminer import find_embedding
    instance, path, enc, seed = args
    m = build(path, enc)
    g = nx.Graph()
    g.add_nodes_from(m.bqm.variables)
    g.add_edges_from(m.bqm.quadratic.keys())
    t0 = time.perf_counter()
    emb = find_embedding(g, _EDGES, tries=EMBED_TRIES, chainlength_patience=EMBED_PATIENCE,
                         timeout=EMBED_TIMEOUT_S, random_seed=seed)
    wall = time.perf_counter() - t0
    rec = dict(instance=instance, enc=enc, seed=seed, wall_s=round(wall, 3),
               success=bool(emb) and not (set(m.bqm.variables) - set(emb)))
    if rec["success"]:
        rec["summary"], rec["var"] = summarize(instance, enc, f"seed{seed}", m, emb)
    return rec


def phase_embed(out, seeds, workers, instances):
    both, paths, _ = embeddable_in_both(instances)
    jobs = [(i, paths.loc[i, "path"], enc, s) for i in both for enc in ENCS for s in seeds]
    jobs.sort(key=lambda j: -int(paths.loc[j[0], "N"]))          # large instances first
    print(f"{len(both)} instances embeddable in both encodings, {len(jobs)} embeddings "
          f"(tries={EMBED_TRIES}, chainlength_patience={EMBED_PATIENCE}, timeout={EMBED_TIMEOUT_S} s)",
          flush=True)
    t0 = time.time()
    with gzip.open(out / "new_embeddings.jsonl.gz", "wt", encoding="utf-8") as f, \
            Pool(workers, initializer=_init, initargs=(str(BASE_RUN / "hardware_graph.json"),)) as pool:
        for k, rec in enumerate(pool.imap_unordered(_job, jobs), 1):
            f.write(json.dumps(rec, default=float) + "\n")
            if k % 50 == 0 or k == len(jobs):
                print(f"  {k}/{len(jobs)} embeddings, {time.time() - t0:.0f} s", flush=True)


# ------------------------------------------------------------------ phase analyze

def original_embeddings(instances):
    both, paths, ia = embeddable_in_both(instances)
    emb = pd.read_parquet(DS / "embeddings.parquet", columns=["embedding_sha256", "chains", "per_seed"])
    emb = emb.drop_duplicates("embedding_sha256").set_index("embedding_sha256")
    S, V, per_seed = [], [], []
    for i in both:
        for enc in ENCS:
            sha = ia[(ia.instance == i) & (ia.arm == f"qa_{enc}")].embedding_sha256.iloc[0]
            m = build(paths.loc[i, "path"], enc)
            chains = {int(k): v for k, v in json.loads(emb.loc[sha, "chains"]).items()}
            s, v = summarize(i, enc, "original", m, chains)
            S.append(s)
            V.append((i, enc, "original", v))
            for r in json.loads(emb.loc[sha, "per_seed"] or "[]"):
                if r.get("success"):
                    per_seed.append(dict(instance=i, enc=enc, seed=r["seed"],
                                         mean_chain=r["mean_chain_length"], max_chain=r["max_chain_length"]))
    return pd.DataFrame(S), V, pd.DataFrame(per_seed)


def wilcoxon_greater(x, y):
    """One-sided Wilcoxon signed-rank test x > y (paired)."""
    x, y = np.asarray(x, float), np.asarray(y, float)
    return np.nan if not np.any(x - y) else stats.wilcoxon(x, y, alternative="greater").pvalue


def paired(S):
    """Paired comparison per source over the instances with both encodings in that source."""
    rows = []
    for src, g in S.groupby("source", sort=False):
        p = g.pivot(index="instance", columns="enc").dropna(subset=[("mean_chain", "cell"), ("mean_chain", "edge")])
        c, e = p.xs("cell", axis=1, level=1), p.xs("edge", axis=1, level=1)
        rows.append(dict(
            source=src, instances=len(p),
            frac_aux=c.frac_aux.mean(), frac_aux_min=c.frac_aux.min(), frac_aux_max=c.frac_aux.max(),
            frac_aux_len1=c.frac_aux_len1.mean(), frac_aux_len1_min=c.frac_aux_len1.min(),
            mean_chain_cell=c.mean_chain.mean(), mean_chain_cell_logical=c.mean_chain_logical.mean(),
            mean_chain_cell_aux=c.mean_chain_aux.mean(), mean_chain_edge=e.mean_chain.mean(),
            n_edge_mean_above_cell=int((e.mean_chain > c.mean_chain).sum()),
            p_edge_mean_above_cell=wilcoxon_greater(e.mean_chain, c.mean_chain),
            n_cell_logical_above_edge=int((c.mean_chain_logical > e.mean_chain).sum()),
            p_cell_logical_above_edge=wilcoxon_greater(c.mean_chain_logical, e.mean_chain),
            max_chain_cell=c.max_chain.mean(), max_chain_edge=e.max_chain.mean(),
            n_cell_max_above_edge=int((c.max_chain > e.max_chain).sum()),
            n_cell_max_equal_edge=int((c.max_chain == e.max_chain).sum()),
            p_cell_max_above_edge=wilcoxon_greater(c.max_chain, e.max_chain),
            n_longest_chain_is_aux=int(c.longest_is_aux.sum()),
            qubits_cell=c.physical_qubits.mean(), qubits_edge=e.physical_qubits.mean()))
    return pd.DataFrame(rows)


def variables(V):
    return pd.concat([pd.DataFrame(dict(instance=i, enc=enc, source=src, L=v["L"], D=v["D"],
                                        aux=np.array(v["aux"], bool), n_vars=len(v["L"])))
                      for i, enc, src, v in V], ignore_index=True)


def regression(P):
    """OLS of the chain length per variable; reference = edge variable. 95 % CI from a cluster
    bootstrap over the instances (BOOT resamples, seed 0)."""
    P = P.assign(cell_logical=((P.enc == "cell") & ~P.aux).astype(float), cell_aux=P.aux.astype(float),
                 log2_n_vars=np.log2(P.n_vars))
    models = {"degree + type": ["D", "cell_logical", "cell_aux"],
              "degree + type + graph size": ["D", "cell_logical", "cell_aux", "log2_n_vars"]}
    groups = {i: g for i, g in P.groupby("instance")}
    insts = np.array(list(groups))
    rng = np.random.default_rng(0)
    draws = [pd.concat([groups[i] for i in rng.choice(insts, len(insts))], ignore_index=True) for _ in range(BOOT)]
    rows = []
    for name, cols in models.items():
        def fit(d):
            X = np.column_stack([np.ones(len(d))] + [d[c].to_numpy(float) for c in cols])
            return np.linalg.lstsq(X, d.L.to_numpy(float), rcond=None)[0]
        est, B = fit(P), np.array([fit(d) for d in draws])
        lo, hi = np.percentile(B, [2.5, 97.5], axis=0)
        rows += [dict(model=name, term=t, coef=a, ci_lo=b, ci_hi=c)
                 for t, a, b, c in zip(["intercept"] + cols, est, lo, hi)]
    return pd.DataFrame(rows).replace({"term": {"D": "degree"}})


def kinds(P):
    return {"cell (all)": P[P.enc == "cell"], "cell logical": P[(P.enc == "cell") & ~P.aux],
            "cell aux": P[P.aux], "edge": P[P.enc == "edge"]}


def plots(S, P, out):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    O = P[P.source == "original"]
    K = kinds(O)
    so = S[S.source == "original"]
    inst_mean = {"cell (all)": so[so.enc == "cell"].mean_chain.mean(),
                 "cell logical": so[so.enc == "cell"].mean_chain_logical.mean(),
                 "cell aux": so[so.enc == "cell"].mean_chain_aux.mean(),
                 "edge": so[so.enc == "edge"].mean_chain.mean()}

    # 1 chain length distribution
    xmax = 15
    fig, ax = plt.subplots(figsize=(8, 4.6))
    bins, w = np.arange(1, xmax + 1), 0.2
    for k, (name, d) in enumerate(K.items()):
        frac = [(d.L == b).mean() for b in bins[:-1]] + [(d.L >= xmax).mean()]
        ax.bar(bins + (k - 1.5) * w, frac, w, color=COL[name], label=f"{name} (mean {inst_mean[name]:.2f})")
    ax.set_xticks(bins)
    ax.set_xticklabels([str(b) for b in bins[:-1]] + [f"{xmax}+"])
    ax.set_xlabel("chain length (physical qubits per variable)")
    ax.set_ylabel("fraction of variables")
    ax.set_title("Chain lengths of the QA embeddings")
    ax.legend(title="mean over instances", fontsize=9, title_fontsize=9)
    ax.grid(alpha=0.3, axis="y")
    fig.tight_layout()
    fig.savefig(out / "1_chain_length_distribution.png", dpi=200)
    plt.close(fig)

    # 2 degree distribution
    fig, ax = plt.subplots(figsize=(8, 4.6))
    for name in ("cell logical", "cell aux", "edge"):
        vals, cnt = np.unique(K[name].D, return_counts=True)
        ax.plot(vals, cnt / cnt.sum(), "o-", ms=4, color=COL[name], label=f"{name} (mean {K[name].D.mean():.1f})")
    ax.set_xlabel("degree in the QUBO graph (number of couplings)")
    ax.set_ylabel("fraction of variables")
    ax.set_title("Connectivity of the QUBO variables")
    ax.legend()
    ax.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(out / "2_degree_distribution.png", dpi=200)
    plt.close(fig)

    # 3 chain length vs. degree
    fig, ax = plt.subplots(figsize=(8, 4.6))
    for name in ("cell logical", "cell aux", "edge"):
        d = K[name].groupby("D").L.agg(["mean", "count", "std"])
        d = d[d["count"] >= 30]
        ax.errorbar(d.index, d["mean"], yerr=1.96 * d["std"] / np.sqrt(d["count"]), fmt="o-", ms=4,
                    color=COL[name], capsize=2, label=name)
    ax.set_xlabel("degree in the QUBO graph")
    ax.set_ylabel("mean chain length (95 % CI)")
    ax.set_title("Chain length vs. degree (degrees with at least 30 variables)")
    ax.legend()
    ax.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(out / "3_chain_vs_degree.png", dpi=200)
    plt.close(fig)

    # 4 paired per instance
    p = so.pivot(index="instance", columns="enc")
    fig, axs = plt.subplots(1, 3, figsize=(14, 4.6))
    for ax, (ycol, title) in zip(axs, [("mean_chain", "mean chain: cell (all) vs. edge"),
                                       ("mean_chain_logical", "mean chain: cell logical vs. edge"),
                                       ("max_chain", "max chain: cell vs. edge")]):
        x = p[("max_chain" if ycol == "max_chain" else "mean_chain", "edge")]
        y = p[(ycol, "cell")]
        ax.scatter(x, y, s=18, alpha=0.7, color=COL["cell (all)"])
        lim = [min(x.min(), y.min()) - 0.3, max(x.max(), y.max()) + 0.3]
        ax.plot(lim, lim, "k--", lw=1)
        ax.set_xlim(lim)
        ax.set_ylim(lim)
        ax.set_xlabel("edge")
        ax.set_ylabel("cell")
        ax.set_title(f"{title}\ncell above the diagonal: {(y > x).sum()}/{len(x)}", fontsize=10)
        ax.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(out / "4_paired_per_instance.png", dpi=200)
    plt.close(fig)

    # 5 robustness over embeddings
    srcs = list(dict.fromkeys(S.source))
    if len(srcs) > 1:
        fig, axs = plt.subplots(1, 2, figsize=(13, 4.8))
        panels = [("mean chain length per embedding",
                   [("cell (all)", "cell", "mean_chain"), ("cell logical", "cell", "mean_chain_logical"),
                    ("edge", "edge", "mean_chain")]),
                  ("max chain length per embedding",
                   [("cell (all)", "cell", "max_chain"), ("edge", "edge", "max_chain")])]
        for ax, (ylabel, series) in zip(axs, panels):
            data, labels, colors = [], [], []
            for name, enc, colname in series:
                for s in srcs:
                    data.append(S[(S.source == s) & (S.enc == enc)][colname].to_numpy())
                    labels.append(f"{name}  {s}")
                    colors.append(COL[name])
            bp = ax.boxplot(data, patch_artist=True, widths=0.6)
            for patch, c in zip(bp["boxes"], colors):
                patch.set_facecolor(c)
                patch.set_alpha(0.6)
            ax.set_xticks(range(1, len(labels) + 1))
            ax.set_xticklabels(labels, fontsize=6, rotation=90)
            ax.set_ylabel(ylabel)
            ax.grid(alpha=0.3, axis="y")
        fig.suptitle("Original embedding (best of seeds 0-4) and new embeddings (every seed kept)")
        fig.tight_layout()
        fig.savefig(out / "5_robustness_over_seeds.png", dpi=200)
        plt.close(fig)


def md(df):
    try:
        return df.to_markdown(floatfmt=".3g")
    except ImportError:                                    # tabulate not installed
        return "```\n" + df.to_string(float_format=lambda v: f"{v:.3g}") + "\n```"


def verdict(T):
    """Explicit criteria for each part of the sentence, per source."""
    rows = []
    for _, t in T.iterrows():
        n = t.instances
        rows.append({
            "source": t.source,
            "edge mean chain > cell mean chain (p<0.001)": t.p_edge_mean_above_cell < 1e-3,
            "aux share 0.6-0.73 ('two thirds')": 0.6 <= t.frac_aux <= 0.73,
            "aux single-qubit share > 0.5 ('mostly')": t.frac_aux_len1 > 0.5,
            "cell logical > edge in every instance": t.n_cell_logical_above_edge == n,
            "cell logical > edge (p<0.001)": t.p_cell_logical_above_edge < 1e-3,
            "max chain cell >= edge in every instance": t.n_cell_max_above_edge + t.n_cell_max_equal_edge == n})
    return pd.DataFrame(rows).set_index("source")


def phase_analyze(out, instances):
    S0, V0, per_seed = original_embeddings(instances)
    S, V = [S0], list(V0)
    new, fails, walls = out / "new_embeddings.jsonl.gz", pd.DataFrame(), None
    if new.exists():
        recs = [json.loads(l) for l in gzip.open(new, "rt", encoding="utf-8")]
        fails = pd.DataFrame([{k: r[k] for k in ("instance", "enc", "seed", "wall_s")}
                              for r in recs if not r["success"]])
        S.append(pd.DataFrame([r["summary"] for r in recs if r["success"]]))
        V += [(r["instance"], r["enc"], f"seed{r['seed']}", r["var"]) for r in recs if r["success"]]
        walls = pd.DataFrame([dict(enc=r["enc"], wall_s=r["wall_s"]) for r in recs])
    S = pd.concat(S, ignore_index=True)
    order = ["original"] + sorted(s for s in S.source.unique() if s != "original")
    S["source"] = pd.Categorical(S.source, order, ordered=True)
    S = S.sort_values(["source", "instance", "enc"])
    P = variables(V)
    T = paired(S)
    R = regression(P[P.source == "original"])
    O = P[P.source == "original"]
    dm = O.assign(kind=np.where(O.enc == "edge", "edge", np.where(O.aux, "cell aux", "cell logical"))) \
          .groupby(["D", "kind"]).L.agg(["mean", "count"]).unstack("kind")
    dm = dm["mean"].where(dm["count"] >= 30).dropna(how="all")
    sp = {name: stats.spearmanr(d.D, d.L)[0] for name, d in kinds(O).items() if d.L.nunique() > 1}
    gm = S[S.source == "original"].groupby("enc")[
        ["n_vars", "n_logical", "n_aux", "n_couplings", "density", "mean_degree", "mean_degree_logical",
         "mean_degree_aux", "max_degree", "physical_qubits"]].mean()
    ps = per_seed.pivot_table(index=["instance", "seed"], columns="enc",
                              values=["mean_chain", "max_chain"]).dropna()
    ps_row = pd.DataFrame([dict(
        pairs=len(ps), n_edge_mean_above_cell=int((ps[("mean_chain", "edge")] > ps[("mean_chain", "cell")]).sum()),
        n_cell_max_above_or_equal_edge=int((ps[("max_chain", "cell")] >= ps[("max_chain", "edge")]).sum()))])

    S.to_csv(out / "embeddings_summary.csv", index=False)
    T.to_csv(out / "paired_tests.csv", index=False)
    R.to_csv(out / "regression.csv", index=False)
    dm.to_csv(out / "chain_vs_degree.csv")
    plots(S, P, out)
    Vd = verdict(T)

    lines = [
        "# Chain lengths of the QA embeddings: cell vs. edge", "",
        "Check of the sentence in Sec. 6.3 (not reported in the paper):", "",
        "> Its mean chain length is higher only because two thirds of the cell variables are auxiliary "
        "variables with mostly single-qubit chains, while the cell variables themselves need longer "
        "chains than the edge variables.", "",
        f"Instances embeddable in both encodings in the main run (QA {QA_T} us): {T.instances.iloc[0]}. "
        "`original` = embedding of the main run (best of seeds 0-4 by maximum chain length); "
        "`seedN` = new minorminer embedding with the parameters of the main run "
        f"(tries={EMBED_TRIES}, chainlength_patience={EMBED_PATIENCE}, timeout={EMBED_TIMEOUT_S} s, "
        "Advantage2_system1 graph of the main run), every seed kept.", "",
        "## Verdict per part of the sentence", "", md(Vd.T), "",
        "## Paired comparison per instance", "",
        "Means over instances of per-embedding values; `n_*` = number of instances; `p_*` = one-sided "
        "Wilcoxon signed-rank test over instances.", "", md(T.set_index("source").T), "",
        "## All five seeds of the main run", "",
        "From `embeddings.per_seed` of the dataset (mean and maximum chain length only, no split by "
        "variable type), every (instance, seed) pair with both encodings embedded:", "", md(ps_row), "",
        "## QUBO graphs (original embeddings, means over instances)", "", md(gm.T), "",
        "## Regression of the chain length per variable (original embeddings)", "",
        f"OLS, reference = edge variable; `cell_logical` and `cell_aux` = extra chain length of a cell "
        f"variable at equal degree; 95 % CI from a cluster bootstrap over instances ({BOOT} resamples).", "",
        md(R.set_index(["model", "term"])), "",
        "Spearman correlation of degree and chain length: "
        + ", ".join(f"{k} {v:.3f}" for k, v in sp.items()), "",
        "## Mean chain length at equal degree (degrees with at least 30 variables of a kind)", "", md(dm), ""]
    if walls is not None:
        lines += ["## New embeddings", "",
                  f"Failed (no complete embedding within the timeout): {len(fails)}"
                  + (f" {fails.groupby('enc').size().to_dict()}" if len(fails) else ""), "",
                  md(walls.groupby("enc").wall_s.describe()), ""]
    lines += ["## Files", "",
              "- `embeddings_summary.csv`: one row per embedding (source, instance, encoding)",
              "- `paired_tests.csv`, `regression.csv`, `chain_vs_degree.csv`: tables above",
              "- `new_embeddings.jsonl.gz`: new embeddings (summary, chain length, degree and type per variable)",
              *[f"- `{p.name}`" for p in sorted(out.glob("*.png"))]]
    (out / "report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines[:40]), flush=True)
    return Vd


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--phase", choices=["all", "embed", "analyze"], default="all")
    ap.add_argument("--run", help="existing run directory name under results/embedding_chains/")
    ap.add_argument("--workers", type=int, default=1)
    ap.add_argument("--seeds", default=",".join(map(str, DEFAULT_SEEDS)))
    ap.add_argument("--instances")
    a = ap.parse_args()
    seeds = [int(s) for s in a.seeds.split(",")]
    instances = a.instances.split(",") if a.instances else None
    out = OUT_ROOT / (a.run or datetime.now().strftime("%Y-%m-%d_%H-%M-%S"))
    out.mkdir(parents=True, exist_ok=True)
    print(f"Run directory: {out}", flush=True)
    if a.phase in ("all", "embed"):
        (out / "config.json").write_text(json.dumps({
            "created": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "code": git_info(), "run_py_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
            "dataset_manifest_sha256": hashlib.sha256((DS / "dataset_manifest.json").read_bytes()).hexdigest(),
            "seeds": seeds, "instances_filter": instances, "qa_time_us": QA_T,
            "embedding": {"tries": EMBED_TRIES, "chainlength_patience": EMBED_PATIENCE,
                          "timeout_s": EMBED_TIMEOUT_S,
                          "hardware_graph": str((BASE_RUN / "hardware_graph.json").relative_to(ROOT))},
            "bootstrap": BOOT}, indent=1), encoding="utf-8")
        phase_embed(out, seeds, a.workers, instances)
    if a.phase in ("all", "analyze"):
        phase_analyze(out, instances)
    return 0


if __name__ == "__main__":
    sys.exit(main())

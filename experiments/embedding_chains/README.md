# Chain lengths of the QA embeddings: cell vs. edge (embedding_chains)

Check of a statement in Sec. 6.3 of the paper (cell vs. edge on the QPU). The check
itself is not reported in the paper:

> Its mean chain length is higher only because two thirds of the cell variables are
> auxiliary variables with mostly single-qubit chains, while the cell variables
> themselves need longer chains than the edge variables.

No QPU access and no token are needed. The experiment only embeds and analyzes.

## What it does

1. **Original embeddings.** For every instance that is embeddable in both encodings
   in the main run (QA 400 us, 97 instances), it reads the embedding of the main run
   from the joined dataset (`results/dataset`, best of seeds 0-4 by maximum chain
   length) and rebuilds the QUBO with `final_experiment.model`. Every variable gets
   its chain length, its degree in the QUBO graph and its type. Cell variables with an
   index of at least `n_logical` are Rosenberg auxiliaries.
2. **New embeddings.** It embeds both encodings of the same instances again with
   `minorminer.find_embedding`. The parameters are those of the main run (`tries`,
   `chainlength_patience` and the timeout per seed from `src/final_experiment/config.py`),
   on the Advantage2_system1 graph of the main run, with the new seeds 100-104. Every
   seed is kept and there is no best-of-5 selection. This covers the randomness of the
   embedding.
3. **Analysis.** The analysis has four parts:
   - Paired comparisons per instance with one-sided Wilcoxon signed-rank tests, run
     for the original embeddings and for each new seed.
   - The five seeds of the main run, taken from `embeddings.per_seed` (mean and
     maximum chain only).
   - An OLS regression of the chain length per variable on degree, variable type and
     graph size, with a cluster bootstrap over instances.
   - The mean chain length at equal degree.

   A verdict table checks each part of the sentence with an explicit criterion.

## Running

```bash
python experiments/embedding_chains/run.py --workers=12                  # embed + analyze
python experiments/embedding_chains/run.py --phase=analyze --run=<ts>    # analyze again
python experiments/embedding_chains/run.py --workers=4 --seeds=100 \
       --instances=5x5_normal_v1,6x6_normal_v1                            # small test
sbatch slurm/embedding_chains.sbatch                                      # CIP cluster
```

The experiment needs `results/dataset` and the main run
`results/final_experiment/2026-10-18_17-59-00` (for `hardware_graph.json`).

## Output: `results/embedding_chains/<timestamp>/`

| File | Contents |
|---|---|
| `report.md` | verdict, paired tests, QUBO graph sizes, regression, chain length at equal degree |
| `config.json` | seeds, embedding parameters, code version, SHA-256 of the dataset manifest |
| `embeddings_summary.csv` | one row per embedding (source, instance, encoding) |
| `paired_tests.csv`, `regression.csv`, `chain_vs_degree.csv` | tables of the report |
| `new_embeddings.jsonl.gz` | new embeddings: summary, and per variable the chain length, degree and type |
| `1_chain_length_distribution.png` | chain lengths of cell (all, logical, auxiliary) and edge variables |
| `2_degree_distribution.png` | degree of the variables in the QUBO graph |
| `3_chain_vs_degree.png` | mean chain length vs. degree |
| `4_paired_per_instance.png` | per instance: cell vs. edge (mean, mean of the logical variables, maximum) |
| `5_robustness_over_seeds.png` | original and new embeddings side by side |

The summary table of the paper statement (means only) comes from
[`../dataset/chain_structure.py`](../dataset/chain_structure.py).

## Result (run `2026-11-23_23-28-30`)

The sentence is supported for the original embeddings and for every new seed. The new
seeds embed 89 to 91 of the 97 instances in both encodings, because a single seed is
used instead of the best of five.

| Part of the sentence | Original (97 instances) | New seeds 100-104 |
|---|---|---|
| edge has the higher mean chain length | cell 2.17 vs. edge 3.04, 93/97 instances, p = 1e-17 | 83-89 instances, p < 1e-15 each |
| two thirds of the cell variables are auxiliary | 65.9 % (55.6-71.7 % per instance) | 65.5-65.7 % |
| auxiliary variables have mostly single-qubit chains | 93.9 % (at least 77.9 % per instance) | 92.9-94.3 % |
| logical cell variables need longer chains than edge variables | 4.44 vs. 3.04, **97/97 instances**, p = 6e-18 | every instance, p < 1e-16 each |

The maximum chain is longer in the cell encoding (8.73 vs. 5.37, p = 2e-16). In the
new seeds it is longer in 77-83 instances and equal in 7-13 instances, and a few
instances have a shorter cell maximum. The difference stays significant (p < 1e-13).
The five seeds of the main run give the same picture: the edge mean is higher in
427 of 452 (instance, seed) pairs.

The logical cell variables have a lower degree than the edge variables (15.0 vs.
18.4), but at equal degree their chains are about 2.8 qubits longer. With the size
of the QUBO graph in the regression, 2.2 qubits remain (`regression.csv`,
`3_chain_vs_degree.png`). This is a description, not a causal analysis: the
embedded cell problem is about twice as large (376 vs. 181 variables), so the
logical cell variables compete for more space on the hardware graph.

# SA tuning (edge)

Tuning of simulated annealing for the edge encoding with a train/test split
(no QPU). Exactly one axis is tuned: the split `num_reads × num_sweeps` along an
iso-compute curve (constant product), i.e. "more samples" vs. "deeper
annealing" at the same total compute. Penalties are fixed from
[`penalty_tuning_edge`](../penalty_tuning_edge); the beta schedule stays at
the default.

Objective per instance (continuous): `score = p_gs − α · resid` with the
ground-state rate `p_gs` and the normalised residual energy
`resid = (⟨E⟩ − E_min) / |E_min|`, averaged over the training instances;
the selected configuration is then measured on disjoint test instances and
compared with the untuned baseline.

```bash
python experiments/sa_tuning_edge/run.py [--runs_per_trial=10] [--num_final=10] [--resid_alpha=1.0] [--no-filter]
```

Output: `results/sa_tuning_edge/_generalization/<timestamp>/` (`summary.json`
with the best configuration, train and test results, baseline comparison and
the full search history; `analysis.json`; one figure per instance).

# QA tuning (cell)

Tuning of forward quantum annealing for the cell encoding with a train/test
split. Tuned on the QPU: the chain-strength prefactor of
`uniform_torque_compensation` and the coupled axis annealing time × reads.
Classically (no QPU), the embedding per instance is chosen by the smallest
`max_chain + 0.5 · std(chain lengths)`. Penalties come from
[`penalty_tuning_cell`](../penalty_tuning_cell).

Search: staged coordinate descent on the mean training score
`p_gs − α · resid` (as in the SA tuning), then measurement of the selected
configuration on disjoint test instances and comparison with the baseline. The
QPU time is capped (`--budget_s`, default 800 s); scans stop at 85 % of it.

`src/qa_tuning_cell/extend_pause_grid_test.py` measures the missing
combinations of the pause grid under identical conditions and writes
`pause_grid_test.json` into this folder.

```bash
python experiments/qa_tuning_cell/run.py [--KEY=VALUE ...]
```

Output: `results/qa_tuning_cell/_generalization/<timestamp>/` (`summary.json`
with the best configuration, train and test results and the search history;
`analysis.json`; one figure per instance). `src/qa_tuning_cell/run_all.py`
chains the penalty and the QA stage.

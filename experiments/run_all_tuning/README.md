# Run all tuning

Runs the complete tuning chain for both encodings: penalty → SA → QA. The
order is required because the SA and QA tuning read the newest
`best_penalty.json` of `penalty_tuning_<encoding>`. Penalty and SA tuning are
classical; only the two QA stages use the QPU.

```bash
python experiments/run_all_tuning/run.py [--skip_edge]
```

The six stages run as subprocesses; the driver stops at the first failing
stage and writes no results itself (see `results/penalty_tuning_*`,
`results/sa_tuning_*`, `results/qa_tuning_*`). `--skip_edge` runs only the
cell stages.

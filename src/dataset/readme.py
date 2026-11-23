"""README of the dataset: fixed explanations + data dictionary from the schema."""
from .schema import KEYS, TABLES

ONE_ROW = {
    "instances": "one instance (terminals, solution, features, source text)",
    "instance_arm": "instance x arm x annealing time: QUBO, solution as a bitstring, embedding, "
                    "metrics of the main run",
    "runs": "one run of the main run (10 per instance x arm x time)",
    "cycle_runs": "one failed base run in a cycle run: trigger, CEGAR and control branch",
    "iterations": "one sampling call (base iteration or extra iteration of a branch)",
    "cycle_instance_arm": "instance x arm x cycle run: CEGAR vs. control",
    "reads": "one read (one row of a raw file) with energies and violations",
    "reads_samples": "the bitstring of one read (packed)",
    "sample_variables": "variable order of the bitstrings of one iteration",
    "embeddings": "one QA embedding (base or re-embedding)",
}

TEXT = r"""# Dataset: Touchless Numberlink as a QUBO (final_experiment + cycle runs)

Complete dataset of the experiments of the paper: every instance, run,
iteration and every single read (including its bitstring), all parameters,
embeddings and the original records. Built with `experiments/dataset/run.py`
(code: `src/dataset/`), checked with `experiments/dataset/tests/check_dataset.py`.

## Files

{files}

All tables are stored as Parquet (`pandas.read_parquet`), the small ones also
as CSV in `csv/` (lists as JSON, binary data as hex).
`dataset_manifest.json` contains row counts, columns, keys and the SHA-256 of
every file, as well as the code version of the build.

## Provenance

- **Main run** `results/{base_run}` (final_experiment): 103 instances with a
  unique solution, 10 runs per arm; SA (100 reads x 32,000 sweeps) and QA
  (Advantage2_system1, 1000 reads, annealing times 20/50/100/200/400 µs);
  exactly one iteration per run. In all tables `cycle_run = 'base'`,
  `branch = 'base'`, `it = 1`.
- **Cycle runs** (SA only): continue every failed SA base run (status
  `no_ground_state`). Iteration 1 is the base iteration of the main run. If its
  lowest-energy reads contain genuine cycles (trigger), two branches run in
  lockstep: **cegar** (base QUBO plus one penalty term per found cycle that is
  not yet penalized) and **control** (base QUBO without cycle terms). Both
  branches always run all iterations 2..10 (`iteration_rule = 'fixed'`), and a
  branch counts as solved from its first solved iteration (`*_solved_it`).
  Three variants (`cycle_variant`): `cascade` (penalty term as a Rosenberg
  cascade, cycle_static_local; CEGAR-C in the paper, `primary = True`), `log`
  (logarithmic penalty term, cycle_static_log; CEGAR-L) and `log_allcolors`
  (log term, every cycle forbidden in all colors, cycle_static_log_allcolors,
  edge only; CEGAR-LA). CEGAR-L and CEGAR-LA are the supporting variants of the
  paper. The control is the same in all variants (same runs, seeds and base
  QUBOs). The only QA cycle run used an earlier rule (the control stopped
  whenever CEGAR stopped) and is not included.

{cycle_runs}

  Exactly one run per variant and SA arm is included. In both branches, SA
  uses the fixed `beta_range` of the base QUBO (`sa_temperature = 'base'`).

## Relations

```
instances (instance)
  └─ instance_arm (instance, arm, annealing_time_us)
       └─ runs (… + run_index; run_uid)
            ├─ cycle_runs (run_uid + cycle_run)
            └─ iterations (run_uid + cycle_run, branch, it; iteration_uid)
                 ├─ reads (iteration_uid, read)
                 ├─ reads_samples (iteration_uid, read)
                 └─ sample_variables (iteration_uid)
cycle_instance_arm (instance, arm, annealing_time_us, cycle_run)
embeddings (embedding_sha256) <- instance_arm.embedding_sha256, iterations.embedding_sha256
```

`annealing_time_us` is empty for SA. For joins, the integer keys `run_uid`
and `iteration_uid` are best; the natural key columns are still present in
every table.

## Definitions

**Energy.** `energy` is the energy of a read on the QUBO that was sampled
(in the CEGAR branch with cycle terms), `base_energy` the energy on the base
QUBO without cycle terms; only `base_energy` is comparable between branches.
`E_min` is the energy of the unique solution (ground state; cycle terms do
not change it). No read lies below E_min.

**Solved.** An iteration is solved (`solved`) if a read at E_min is valid.
Since the solution is unique, this is exactly the reference solution.

**Violations of a read** (columns in `reads`, and as `best_*` for the read
with the lowest energy). The same for cell and edge, counted on the decoded
board according to the formal definition (paper, problem definition: degree
G1, connectivity G2, coverage P5, no self-touching P6):

- Every free cell carries the set of colors that the read gives it (cell:
  x_v,c = 1; edge: colors of the incident active edges). Terminals carry
  their color by definition and are never violated.
- `coverage`: free cells without a color (`coverage_empty`) or with several
  colors (`coverage_multi`).
- `degree`: (cell, color) pairs with a wrong number of same-colored neighbors
  (terminal exactly 1, otherwise exactly 2). A multi-colored cell counts as a
  neighbor for each of its colors. A path that touches itself violates the
  degree, also in the edge encoding.
- `n_cycles`, `cycle_lengths`: **genuine cycles** = connected component of
  one color without a terminal in which every cell has exactly 2 same-colored
  neighbors (closed ring). Paths, fragments, blocks and rings attached to a
  path or terminal are not cycles.
- `disconnected_cells`: free (cell, color) pairs in a component that does not
  contain both terminals of its color and is not a genuine cycle (fragments,
  broken paths).
- edge only, view of the edges (what the edge QUBO penalizes): `edge_degree`
  counts (cell, color) pairs with a wrong number of active edges,
  `edge_cycles` genuine cycles on the active edges (`find_genuine_cycles`,
  exactly the trigger of CEGAR).
- `class`: `solution` if nothing on the board is violated; `cycle` if there
  is at least one genuine cycle; otherwise `invalid`. An edge read can be
  `solution` and still lie above E_min (missing edge, see `edge_degree`);
  solved therefore means `solution` **and** E = E_min.
- `correct_cells`: free cells with exactly the color of the solution;
  `hamming`: logical variables (without auxiliary variables and without fixed
  terminal variables) that differ from the solution.

The columns `best_read_valid` and `best_read_violations_*` in `iterations`
come from the old verifier of the experiments. Its category `cycle` counts
every cell unreachable from the first terminal (i.e. also fragments); for
cycles, use `n_cycles` or `best_n_cycles`.

**Metrics.** `p_gs` = fraction of reads at E_min. TTS99 = t * ln(0.01) /
ln(1 - p), with p = 0 -> infinite (`inf`); in the main run, t is the time per
read (QA: QPU access time, SA: CPU time) and p = p_gs pooled over the runs;
in `cycle_instance_arm`, t is the mean computing time of the extra iterations
of a run and p the fraction of solved runs. ARPD = (E - E_min) / |E_min| * 100
on the base QUBO; the ARPD per read can be computed from `base_energy` and
`E_min`.

## Bitstrings

`reads_samples.sample_packed` contains the bits of a read in the order
`sample_variables.variables` of the same iteration (`np.packbits`,
big-endian). Variable IDs < `instance_arm.n_logical` are logical (cell:
x_v,c with v = (y*W + x)*k + c; edge: edge variables in the order of
`qubo.qubo_edge.enumerate_edge_vars`), all others are auxiliary variables
(Rosenberg, cycle cascades). The solution is stored the same way in
`instance_arm.solution_packed` over `solution_variables`.

```python
import numpy as np, pandas as pd
d = "."   # folder of the dataset
it  = pd.read_parquet(f"{{d}}/iterations.parquet")
var = pd.read_parquet(f"{{d}}/sample_variables.parquet").set_index("iteration_uid")
smp = pd.read_parquet(f"{{d}}/reads_samples.parquet", filters=[("iteration_uid", "==", 0)])
order = var.loc[0, "variables"]
bits = np.unpackbits(np.frombuffer(smp.sample_packed[0], np.uint8))[:len(order)]
read0 = dict(zip(order, bits))          # {{variable: 0/1}} of the first read
```

Only `reads` and `reads_samples` are large; with `columns=[...]` and
`filters=[...]`, `pandas.read_parquet` loads only the part needed.

## meta/

All files of the run directories except the raw files (`raw/`): config.json
with all parameters, manifest.json, preflight.json, environment.json, the
original records (`runs_*.jsonl`, `triggers_*.jsonl`, `iterations_*.jsonl`),
the base QUBOs (`qubos/`), the base embeddings (`embeddings/`), the hardware
graph, budget and logs{analysis_note}.
In addition, `meta/docs/` holds the READMEs of the experiments and the code of
the violation and cycle definitions. The CEGAR QUBO of an iteration is the
base QUBO plus the cycle terms of all previous `cycles_added` of the branch
(`qubo.add_cycle_penalty`, P = A, M_ros = 2P).

## Data dictionary

{dictionary}
"""


def write_readme(out, manifest):
    t = manifest["tables"]
    files = ["| File | one row = | Rows | Key |", "|---|---|---|---|"]
    for name in TABLES:
        files.append(f"| `{name}.parquet` | {ONE_ROW[name]} | {t[name]['rows']} | "
                     f"{', '.join(KEYS[name])} |")
    cr = ["| Cycle run | Experiment | Arms | Variant | Main variant (primary) | SA temperature |",
          "|---|---|---|---|---|---|"]
    for k, v in manifest["sources"]["cycle_runs"].items():
        cr.append(f"| `{k}` | {v['dir']} | {', '.join(v['arms'])} | {v['variant']} | "
                  f"{'yes' if v['primary'] else 'no'} | {v['sa_temperature']} |")
    dic = []
    for name, cols in TABLES.items():
        dic += [f"### {name}", "", f"One row = {ONE_ROW[name]}. Key: "
                f"{', '.join(KEYS[name])}.", "", "| Column | Type | Description |",
                "|---|---|---|"]
        dic += [f"| `{c}` | {typ} | {desc} |" for c, typ, desc in cols]
        dic.append("")
    # mention the pre-registered analysis only if it is really in meta/
    has_analysis = (out / "meta" / manifest["sources"]["base_run"] / "analysis" / "analysis.json").exists()
    note = (", and the pre-registered analysis of the main run (`analysis/`: report.md, "
            "analysis.json)") if has_analysis else ""
    text = TEXT.format(files="\n".join(files), base_run=manifest["sources"]["base_run"],
                       cycle_runs="\n".join("  " + line for line in cr),
                       dictionary="\n".join(dic), analysis_note=note)
    (out / "README.md").write_text(text, encoding="utf-8")

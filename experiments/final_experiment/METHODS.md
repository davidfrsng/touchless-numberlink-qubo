# Final Experiment — Methods

This document specifies the final experiment exactly as it was run: benchmark,
QUBO and solver parameters, the run semantics with CEGAR, the stored records and
the analysis plan that was fixed before the run. The code that implements it is
listed in Section 14.

---

## 1 Design

One run answers the research questions RQ1–RQ3 with a full factorial design

```
{cell, edge}  x  {SA, QA}   = 4 arms: sa_cell, sa_edge, qa_cell, qa_edge
```

on the **same** 103 instances, with the **same** preprocessing, the **same**
penalties, the **same** embedding per (instance, encoding) and the **same**
verifier. All comparisons are therefore paired. QA additionally runs at five
annealing times.

The factorial design allows an interaction analysis: if the encoding advantage
appears only under QA, it is driven by the embedding; if it also appears under
SA, it lies in the formulation.

## 2 Research Questions and Pre-Registered Hypotheses

The hypotheses and the analysis plan (Section 13) were fixed before the run.

| RQ | Question | Hypothesis |
|---|---|---|
| RQ1 | How do the cell and the edge encoding compare in solution quality, embedding structure and performance? | **H1:** The edge encoding yields smaller QUBOs, shorter chains and, under QA, a higher success rate. Under SA the difference is small or absent, i.e. the advantage stems from the embedding. |
| RQ2 | How does quantum annealing compare to simulated annealing, and how do both scale? | **H2:** SA outperforms QA in success rate and TTS, and the gap grows with the hardness `L`. |
| RQ3 | Where is the limit of solving Flow Free with QA? | **H3:** The QA success rate drops to about 0 beyond a maximum chain length of about 4; the hardness `L` predicts success better than the grid size `N = n·m`. |

## 3 Pipeline

```
instance -> preprocessing -> encoding (cell|edge) -> build QUBO <- SAT reference (E_min)
         -> embedding (QA only) -> sampling (SA|QA) -> unembedding (QA only)
         -> decoding -> solution verifier -> minimal energy reached?
              no  -> run fails
              yes -> cycles contained? yes -> add cycle term to QUBO -> resample (CEGAR)
                                       no  -> solved Flow Free instance
```

Repetition happens over *independent runs*; within one run there is no retry
loop (Section 7).

`experiments/final_experiment/run.py` executes the phases in order
(`--phase=all`) or one at a time:

| # | Phase | QPU | Purpose | Output |
|---|---|---|---|---|
| 0 | `env` | 0 | check environment, token, versions | `environment.json` |
| 1 | `dataset` | 0 | build and freeze the instance manifest | `data/benchmark_v1.json`, `manifest.json` |
| 2 | `preflight` | 0 | hard correctness gates (Section 11) | `preflight.json` |
| 3 | `embed` | 0 | compute and cache all embeddings (parallel) | `embeddings/`, `embedding_stats.jsonl` |
| 4 | `estimate` | 0 | QPU budget estimate | `budget_estimate.json` |
| 5 | `sa` | 0 | arms `sa_cell`, `sa_edge` (parallel) | `runs_sa_*.jsonl` |
| 6 | `qa` | yes | arms `qa_cell`, `qa_edge` (sequential) | `runs_qa_*.jsonl` |
| 7 | `finalize` | 0 | merge all records into one file | `summary.json.gz` |

The statistical analysis is a separate script (`src/final_experiment/analyze.py`).

---

## 4 Benchmark

### 4.1 Source and exclusion list

Only instances copied 1:1 from the Flow Free game enter the benchmark. The
source is `data/<size>/normal/v*.py` minus a fixed exclusion list:

| Excluded | Reason |
|---|---|
| `data/4x4/normal/v1.py` | self-created proof-of-concept instance |
| `data/5x5/normal/v20.py` | self-created, degenerate (relaxation counterexample) |
| `data/6x5/normal/v1.py` | self-created cycle demonstration (used by `cycle_PoC`) |
| `data/6x6/normal/v1.py` | self-created, infeasible on purpose |
| `data/5x5/normal/v6.py` | duplicate of `5x5/normal/v5.py` |
| `data/6x7/normal/v5.py` | duplicate of `6x7/normal/v4.py` |
| `data/7x7/normal/v3.py` | duplicate of `7x7/normal/v2.py` |
| `data/8x8/normal/v2.py` | duplicate of `8x8/normal/v1.py` |
| all of `data/*/keine_loesung/` | infeasible |
| all of `data/*/mehrere_loesungen/` | multiple solutions |
| all of `data/*/with_cycle/` | self-created cycle instance |
| all of `data/*/reserve/` | valid game levels kept out to avoid inflating already dense (size, `k`, `L`) cells |

Result: **103 instances**.

| Size | N | Count | L min | L max |
|---|---|---|---|---|
| 5x5 | 25 | 18 | 3.00 | 4.25 |
| 5x6 | 30 | 5 | 4.00 | 5.50 |
| 5x7 | 35 | 5 | 3.83 | 9.67 |
| 6x6 | 36 | 28 | 3.14 | 10.00 |
| 5x8 | 40 | 5 | 4.67 | 8.00 |
| 6x7 | 42 | 5 | 5.00 | 8.50 |
| 6x8 | 48 | 2 | 4.86 | 7.60 |
| 7x7 | 49 | 17 | 4.12 | 7.80 |
| 6x9 | 54 | 1 | 4.75 | 4.75 |
| 7x8 | 56 | 5 | 5.00 | 7.33 |
| 8x8 | 64 | 9 | 5.11 | 10.80 |
| 9x9 | 81 | 2 | 6.10 | 7.00 |
| 10x10 | 100 | 1 | 8.00 | 8.00 |

Grid labels are `WIDTH x HEIGHT` (e.g. `6x8` = 6 columns, 8 rows). The header
comment `# Flow-Free Instanz (manuell erstellt)` in instance files is written by
the instance editor and means "entered with the editor", not "self-created";
provenance comes from the exclusion list only.

### 4.2 Validation, uniqueness and duplicates

An instance is rejected with a logged reason if any check fails:

1. `WIDTH`, `HEIGHT`, `NUM_COLORS` present and consistent with `ENDPOINTS`.
2. Exactly `NUM_COLORS` colours, each with exactly two terminals.
3. All `2k` terminal cells pairwise distinct and inside the grid.
4. SAT-feasible (Glucose3, `src/sat/sat_solver.py`).
5. **Unique solution:** for every free cell, its colour in the SAT solution is
   forbidden and the instance re-solved; every re-solve must be UNSAT. All 103
   benchmark instances have exactly one solution.
6. **No duplicates:** canonical signature (minimum over the 8 grid symmetries,
   colour-agnostic set of terminal pairs) over all categories; an unlisted
   duplicate aborts the phase.

### 4.3 Hardness features

The primary hardness scale is

```
L = (n·m − 2k) / k        = mean number of free cells per colour
```

Per instance the manifest stores: `width`, `height`, `N`, `k`, `L`, colour
density `2k/N`, free cells `N − 2k`; per encoding the logical, auxiliary and
total QUBO variables, quadratic terms, density and coefficient range before and
after preprocessing; SAT effort (wall time, conflicts, decisions,
propagations, CEGAR refinements); after `embed`, per encoding: embeddable,
physical qubits, max/mean/median/std chain length and the chain-length
histogram; file path and SHA-256 of the instance file.

The manifest is frozen in `data/benchmark_v1.json`. A changed instance file
(hash mismatch) aborts the run.

## 5 Preprocessing

Three sound filters (`src/heuristics/preprocessing.py`), applied to a fixpoint:

1. `endpoint_color_filter` — fixes each terminal to its own colour;
2. `manhattan_distance_filter` — removes a colour from a cell if the shortest
   terminal-to-terminal path through that cell exceeds the colour budget;
3. `degree_consistency_filter` — removes a colour if too few neighbours still
   allow it (one for a terminal, two for a path cell).

SA and QA use the identical preprocessed `allowed` set and therefore the
identical QUBO per (instance, encoding). Soundness gate: every (cell, colour)
pair of the SAT reference solution must still be allowed after preprocessing.

## 6 QUBO and Solver Parameters

Penalties and per-read solver settings come from the tuning experiments
(`experiments/*_tuning_*`). The annealing time is an experimental factor.

| | A | B | M | P (cycle) | M_ros | cs prefactor | annealing time | QA reads | SA reads × sweeps |
|---|---|---|---|---|---|---|---|---|---|
| cell | 2 | 1 | 4 | P = A | 2P | 1.2 | 20, 50, 100, 200, 400 µs | 1000 | 100 × 32000 |
| edge | 1 | 1 | — | P = A | 2P | 1.6 | 20, 50, 100, 200, 400 µs | 1000 | 100 × 32000 |

- `M = 4B` is the smallest exact Rosenberg bound for the cell encoding
  (checked in preflight).
- QA solver `Advantage2_system1` (no fallback); solver ID, `graph_id` and a
  snapshot of the solver properties are stored with every call.
- Forward annealing with the default schedule apart from `annealing_time`,
  `auto_scale=True`, no spin-reversal transforms, broken chains resolved by
  majority vote, `answer_mode="raw"` (one row per read).
- Chain strength: `uniform_torque_compensation(bqm.spin, prefactor=cs)`, i.e.
  evaluated on the SPIN form as `FixedEmbeddingComposite` does; the absolute
  value is stored per call.
- Sampler: `FixedEmbeddingComposite(DWaveSampler(...), embedding)` with the
  cached embedding.
- SA: `dwave.samplers.SimulatedAnnealingSampler`, default beta schedule derived
  from the BQM.
- Cell encoding: terminal variables are fixed in the BQM
  (`qubo_cell.fix_endpoints_cell`).
- `E_min` per (instance, encoding) is the energy of the SAT reference solution on
  exactly the sampled BQM (`qubo.theoretical_min_energy`); energies are
  compared with tolerance `eps = 1e-6`.
- Fairness: best-vs-best, each solver with its own tuned parameters; the
  budget-neutral per-read metric `p_gs` is recorded in addition.

## 7 Run Semantics

A run is one independent solving attempt for one (instance, arm) and, for QA,
one annealing time: **10 runs** each, `run_index = 0..9`.

```
Q   <- base QUBO of (instance, encoding)          # identical for all runs
emb <- cached embedding (QA only)
for it = 1 .. 5:
    S <- one sample call on Q                      # QA: 1000 reads, SA: 100 reads
    energies of all reads on the logical BQM (after unembedding)
    G <- distinct reads with E <= E_min + eps      # ground-state reads
    if G is empty:          status = no_ground_state;  stop
    decode and verify every read in G
    if any read in G valid: status = solved;           stop
    C <- genuine cycles of all reads in G (Section 8), deduplicated
    if C is empty:          status = ground_state_invalid_no_cycle; stop
    for each cycle in C: Q <- Q + H_cycle(cycle)
    QA: re-embed Q (warm start from emb, same parameters)
status = cegar_exhausted
```

Rules and invariants:

- A cycle term is only added for reads at `E_min`. For the cell encoding,
  `E = E_min` implies that all static constraints hold (all penalty terms are
  non-negative and zero exactly when satisfied, given `M >= 4B`), so the only
  possible defect is a disconnected cycle.
- **All** distinct reads at `E_min` are evaluated, not only the lowest one.
- Success = at least one read whose decoded board passes the verifier with zero
  violations. `ground_state_reached` is recorded separately.
- Adding cycle terms does not change `E_min`.
- Edge encoding: a read at `E_min` with a degree violation (relaxation) is a
  failed read, is counted, and never triggers a cycle term.
- Read counts use `num_occurrences`.
- Code-error aborts: any `E < E_min − eps`; a cell read at `E_min` with a
  non-cycle violation; an edge read at `E_min` with a coverage or endpoint
  violation.
- SAT ground-state census (preflight): on all 103 instances both QUBOs (with
  and without preprocessing) have exactly one ground state, the solution, so
  CEGAR cannot trigger in this run. It stays active as a safety net. Cycles at
  the ground state are studied in `experiments/cycle_PoC/`, cycles in failed
  runs in `experiments/cycle_static_local/`.

## 8 Genuine Cycles

`src/qubo/cycles.py::find_genuine_cycles` reports only closed rings:

- **Cell encoding:** a connected component `K` of cells of colour `c` that
  contains no terminal and in which every cell has exactly two neighbours of
  colour `c` inside `K`; returned as an ordered cell list (`r >= 4`).
- **Edge encoding:** a connected component of active edges of colour `c` that
  contains no terminal and in which every vertex has exactly two active
  incident edges of colour `c`; returned as the ordered list of its `r` edges.

Paths, fragments, components containing a terminal and single cells are never
reported. The no-good `H_cycle = P · prod(z_i)` over the cycle's variables (cell:
`x_{v,c}` of all cycle cells; edge: the `r` edge variables) is added with the
recursive Rosenberg cascade (`qubo.add_cycle_penalty`, `M_ros = 2P`, `r − 1`
auxiliaries).

## 9 Embedding

- The `Advantage2_system1` working graph is fetched once and stored as
  `hardware_graph.json` with its `graph_id`; all embeddings are computed offline
  against it. A different live `graph_id` stops QA.
- `minorminer.find_embedding` with seeds 0–4, `tries=20`,
  `chainlength_patience=30`, `timeout=100 s` per seed.
- Best seed: smallest max chain length → smallest chain-length standard
  deviation → fewest physical qubits. Every seed attempt is logged.
- One embedding per (instance, encoding), reused for all runs and annealing
  times. If no seed succeeds, the QA arms are skipped for that pair and flagged
  `not_embeddable` (this is not a proof of non-embeddability).
- CEGAR re-embedding uses the cached embedding as `initial_chains` with the
  same parameters.

## 10 Execution Order and Seeds

1. `env` → `dataset` → `preflight` → `embed` → `estimate` → `sa` → `qa` →
   `finalize`.
2. Embedding and SA run in parallel across instances, one thread per process.
3. QA runs sequentially. Instances are interleaved round-robin over the `L`
   strata; per instance the annealing times run in ascending order, and per
   time `qa_cell` and `qa_edge` run directly after each other, so an abort
   always leaves paired, representative data. The order is stored in
   `config.json`.

| What | Seed |
|---|---|
| SA, run `r`, CEGAR iteration `i` | `42 + r + 1000·(i − 1)` (identical for cell, edge and all instances → paired) |
| embedding | `0, 1, 2, 3, 4` |
| CEGAR re-embedding | seed of the selected base embedding |
| QA sampling | not seedable |

QPU time is booked in `results/qpu_budget_paper.json` (git-ignored). Phase
`estimate` predicts the QPU access time from the embeddings and the solver
timing model and aborts if `1.5 × estimate` exceeds the remaining budget.

## 11 Preflight Gates

Run on every instance and both encodings before any sampling:

| # | Check | Catches |
|---|---|---|
| 1 | instance validity (Section 4.2) | corrupt data |
| 2 | SAT reference exists and the verifier reports 0 violations | SAT/verifier mismatch |
| 3 | energy of the reference solution == `E_min` in both encodings | wrong coefficients or constants |
| 4 | **SAT ground-state census**: enumerate all zero-penalty assignments within the preprocessed `allowed` set and classify each as valid / cyclic / relaxed; expected exactly one (valid) | formal correctness of both encodings; exact relaxation gap of the edge encoding |
| 5 | decoder round trip: reference → bitstring → `reconstruct` → board == reference | decoder errors |
| 6 | preprocessing soundness (Section 5) | unsound filters |
| 7 | cycle-detection tests on constructed boards (genuine cycle found; fragment, open path and terminal component not found; cycle term keeps `E_min`) | false cycles |
| 8 | penalty bounds `M >= 4B`, `A, B, P > 0`, `M_ros = 2P` | invalid configuration |
| 9 | token present, solver reachable, versions recorded | broken setup |

## 12 Output and Records

```
results/final_experiment/<timestamp>/
  config.json            all parameters, seeds, exclusion list, QA order
  environment.json       host, OS, Python and package versions, git commit + dirty flag, solver properties
  manifest.json          frozen benchmark + embedding statistics
  preflight.json         every gate per (instance, encoding), incl. the ground-state census
  hardware_graph.json    Advantage2_system1 working graph + graph_id
  embedding_stats.jsonl  one line per (instance, encoding, seed)
  embeddings/            <instance>__<encoding>.json
  qubos/                 base BQMs
  budget_estimate.json
  runs_<arm>.jsonl       one record per run (append-only)
  raw/<arm>/<instance>/[T<t>_]run<r>_it<i>.json.gz   full SampleSet of every call
  summary.json.gz        all records merged (no statistics)
  log.txt
```

Per-run record (`runs_<arm>.jsonl`): instance, arm, solver, encoding,
run index, annealing time (QA), seed, status, success, `ground_state_reached`,
`E_min`, `eps`, and per CEGAR iteration: seed, number of reads, energy summary,
`E_best`, `n_reads_at_E_min`, `p_gs = n_reads_at_E_min / num_reads`, distinct
and valid ground states, violations of the best and of every ground-state read
by category, cycles found and cycle terms added, QUBO size before/after; QA:
chain strength, chain-break fraction, embedding hash, full
`sampleset.info["timing"]`, wall time, solver ID, `graph_id`, `problem_id`;
SA: CPU and wall time; stage timings; path of the raw SampleSet.

JSONL files are append-only and the basis for `--resume`; all other files are
written atomically. The execution script stores raw values only; every
aggregate is computed by the analysis.

Error handling: QPU or network errors are retried 4 times with exponential
backoff (10/20/40 s); afterwards the run is recorded as `error` (not as
unsolved), excluded from the statistics and re-run by `--resume`. Exit codes:
0 ok, 2 code error, 3 data error, 4 budget, 130 interrupted.

## 13 Pre-Registered Analysis

Implemented in `src/final_experiment/analyze.py <run_dir>`.

- **Metrics.**
  - `p_gs`: reads at `E_min` over all reads of all valid runs (iteration 1).
  - `t_read`: QA `qpu_access_time / num_reads`, SA `cpu_time / num_reads`
    (wall-time variant: `wall_time / num_reads`).
  - `TTS99 = t_read · ln(0.01) / ln(1 − p_gs)`; `p_gs = 0` → infinite.
  - Success rate = solved runs / valid runs (`error` excluded).
  - ARPD = mean `(E_best − E_min) / |E_min| · 100` (within one encoding).
- **Primary metrics:** `p_gs` and TTS99 for RQ2 and every comparison that
  involves SA; the success rate is primary for cell vs. edge under QA and
  reported everywhere else.
- **Annealing time in comparisons:** each encoding uses the annealing time with
  the lowest median TTS99 (QPU access time) over all instances (unsolved =
  infinite, ties → the shorter time). All five times are reported as a
  sensitivity analysis, and cell vs. edge is also compared at equal time.
- **Deviation in the paper analysis (annealing time):** with the data of this run
  the rule above is undefined (median TTS99 = ∞ at all five times, so it only breaks
  the tie towards 20 µs). The comparisons therefore use a fixed annealing time of
  400 µs (highest success rate in both encodings, same time as the CEGAR
  experiments): `analyze.py <run_dir> --qa-time=400` and `QA_T = 400` in
  `experiments/dataset/analysis.py` / `analysis_rq.py`. The rule is still computed
  and documented in the report.
- **Not embeddable** counts as not solved (success 0, `p_gs` 0, TTS infinite);
  a secondary analysis uses only instances embeddable in both encodings.
- **Tests** (paired): Wilcoxon signed-rank for continuous metrics (TTS on
  log10), exact McNemar for binary outcomes (solved at > 0 %, ≥ 50 %, 100 %),
  Holm correction within each RQ, Wilson 95 % CI for success rates.
  Differences are rounded to 12 decimals before ranking so that floating-point
  noise does not break ties.
- **Descriptive:** mean ± standard deviation; every result also per hardness
  stratum of `L` and per grid size.
- **RQ1 interaction:** cell–edge difference under SA vs. under QA.
- **RQ3:** success vs. max chain length, `L` and `N` (logistic fit, Spearman);
  predictive power of `L` vs. `N`; largest solved / first unsolved / largest
  embeddable instance per axis.
- Five benchmark instances were training instances of the tuning
  (5x5 v1, v3, v5; 6x6 v5, v6); they are not treated specially.

## 14 Code

| File | Role |
|---|---|
| `experiments/final_experiment/run.py` | CLI and phase dispatch |
| `src/final_experiment/config.py` | all fixed parameters |
| `src/final_experiment/dataset.py` | manifest, validation, uniqueness, duplicates, features |
| `src/final_experiment/preflight.py` | gates of Section 11 |
| `src/final_experiment/embed.py` | parallel embedding, cache, warm-start re-embedding |
| `src/final_experiment/estimate.py`, `budget.py` | QPU estimate and budget |
| `src/final_experiment/runner.py` | run semantics of Section 7 (SA and QA) |
| `src/final_experiment/model.py`, `io.py` | QUBO/BQM construction, JSONL, atomic writes, resume, raw storage |
| `src/qubo/cycles.py` | genuine cycle detection (Section 8) |
| `src/final_experiment/analyze.py` | analysis (Section 13) |
| `experiments/final_experiment/tests/audit_run.py` | recomputes every stored iteration-1 metric from the raw SampleSets |

Environment of the reported run: LMU CIP pool Slurm cluster (partition `All`,
12 cores), Python 3.12, package versions in `environment.json`. The D-Wave token
is read only from the environment variable `DWAVE_API_TOKEN` and never written
to any output.

## 15 Deviations from this plan

This plan was written before the main run. The paper deviates from it in the
points below. Each deviation is listed with its reason; nothing else was changed.
The original rules are still computed where possible, so both versions can be
compared in the repository.

| # | Plan | Paper | Reason | Where documented |
|---|---|---|---|---|
| 1 | Annealing time per encoding by the lowest median TTS99 (Section 13) | Fixed 400 µs in all QA comparisons | With the data of this run the rule is undefined (median TTS99 = ∞ at all five times, the tie-break would pick 20 µs). 400 µs has the highest success rate in both encodings and is also the time of the CEGAR experiments. The choice favours QA, so the finding that QA has no advantage is conservative. All five times are reported as sensitivity analysis. | Section 13; `results/final_dataset_analysis/annealing_experiment/` |
| 2 | Holm correction within each research question (Section 13) | Uncorrected p-values, stated as such in the paper | The paper has no research questions anymore and reports every test individually. The Holm-corrected values are still computed and listed next to the uncorrected ones. | Column `p (Holm)` in `results/final_dataset_analysis/RQ1/tabellen/`, `RQ2/tabellen/` |
| 3 | Research questions RQ1 to RQ3 (Section 2) | No research questions; RQ1 (cell vs. edge) → Sec. 6.3, RQ2 (SA vs. QA) and RQ3 (limits of QA) → Sec. 6.5, paragraph on quantum advantage | Structure of the workshop paper. The analysis folders keep the RQ names. | `results/final_dataset_analysis/RQ1/`, `RQ2/`, `limitations/` |
| 4 | Primary metrics of SA vs. QA: `p_gs` and TTS99 (Section 13) | The paper leads with the success rate; `p_gs` and TTS99 are reported as well | Presentation choice of the paper. `p_gs` is also significantly higher for SA (p < 0.001), and TTS99 does not differ significantly; both are stated in the paper or the tables. | `results/final_dataset_analysis/RQ2/tabellen/` |
| 5 | Hardness axes `L` (mean Manhattan distance of the terminal pairs) and `N` (cells) (Sections 4.3, 13) | Difficulty measured by the free cells `F = mn − 2k` in the figures | Presentation choice of the paper: `F` counts the cells a solution has to fill. The fits over `N` and `L` are still computed. | `experiments/dataset/paper_figures.py`; `results/final_dataset_analysis/scaling/` |
| 6 | (CEGAR on failed runs) SA temperature from the QUBO of each branch | Both branches use the fixed temperature range of the base QUBO | In the first run (`cycle_static_local/2026-10-19_15-19-14`) the cycle terms shifted the automatic range of the CEGAR branch (hot beta ×0.90 in the median), so the two branches would have sampled at different temperatures. | `src/cycle_static_local/config.py`, `experiments/cycle_static_local/README.md` |
| 7 | (CEGAR on failed runs) Control stops when CEGAR stops | Both branches always run up to iteration 10 (`iteration_rule = 'fixed'`) | Under the earlier rule the control ended whenever CEGAR ended, so the branches were not compared over the same iterations. | `experiments/cycle_static_local/README.md`, `experiments/dataset/README.md` |
| 8 | (CEGAR on failed runs) SA and QA | SA only | The only QA run used the earlier rule of row 7; no QPU budget was left for a rerun. It is not part of the dataset. | `src/dataset/config.py`, `experiments/dataset/README.md` |

# Final Experiment — Specification

> **Status:** specification only, **not implemented**. `run.py` is still a
> skeleton.
> **Last updated:** 2026-10-15.
> **Purpose of this document:** it is the complete implementation brief for the
> final paper experiment. It will be handed over as a prompt to implement the
> experiment. Every design decision taken so far is recorded here; every
> question that could not be answered yet is listed as **OPEN** (Section 20).
> **Rule for the implementer:** do not deviate from a DECIDED item. Before
> implementing anything that depends on an OPEN item, ask.

---

## 1 Purpose and Scope

One single, consistent run answers the research questions RQ1–RQ3 of the paper.
It is a full factorial design

```
{cell, edge}  x  {SA, QA}   = 4 arms: sa_cell, sa_edge, qa_cell, qa_edge
```

on the **same** instances, with the **same** preprocessing, the **same**
penalties, the **same** embedding per (instance, encoding) and the **same**
verifier. All comparisons are therefore paired.

It replaces the separate thesis experiments `cell_vs_edge_qa`, `sa_vs_qa` and
`limitations_edge`.

| In scope | Out of scope |
|---|---|
| RQ1 cell vs. edge (under SA **and** QA) | offline topology study Chimera/Pegasus/Zephyr (dropped) |
| RQ2 SA vs. QA (for both encodings); QA at five annealing times (Section 6) | annealing times above 400 µs |
| RQ3 limits of QA (wall: max chain length, hardness `L`, embeddability) | **cycle proof of concept** on constructed instances — a separate, later experiment (`experiments/cycle_experiment/`), not part of this run |
| corrected cycle handling (CEGAR) active in every run and counted | statistical analysis, tables, plots — a separate script, not part of the execution script |
| live monitoring dashboard | re-tuning of hyperparameters |
| laptop smoke test before the main run | |

Why one run: the factorial design additionally allows an **interaction
analysis**. If the encoding advantage appears only under QA, it is driven by
the embedding; if it also appears under SA, it lies in the formulation. This was
not derivable from the separate thesis experiments.

---

## 2 Research Questions and Pre-Registered Hypotheses

The hypotheses and the analysis plan (Section 17) are fixed **before** the run
(pre-registration) to rule out post-hoc selection of metrics or tests.

| RQ | Question | Hypothesis |
|---|---|---|
| RQ1 | How do the cell and the edge encoding compare in solution quality, embedding structure and performance? | **H1:** The edge encoding yields smaller QUBOs, shorter chains and, under QA, a higher success rate. Under SA the difference is small or absent, i.e. the advantage stems from the embedding. |
| RQ2 | How does quantum annealing compare to simulated annealing, and how do both scale? | **H2:** SA outperforms QA in success rate and TTS, and the gap grows with the hardness `L`. |
| RQ3 | Where is the limit of solving Flow Free with QA? | **H3:** The QA success rate drops to about 0 beyond a maximum chain length of about 4; the hardness `L` predicts success better than the grid size `N = n·m`. |

---

## 3 Pipeline Overview

The conceptual pipeline is the figure `PaperQUBOFlowFree/pipeline.png`
(paper Figure "Solving pipeline"):

```
instance -> preprocessing -> encoding (cell|edge) -> build QUBO <- SAT reference (E_min)
         -> embedding (QA only) -> sampling (SA|QA) -> unembedding (QA only)
         -> decoding -> solution verifier -> minimal energy reached?
              no  -> run fails (see note)
              yes -> cycles contained? yes -> add cycle term to QUBO -> resample (CEGAR)
                                       no  -> solved Flow Free instance
```

**Note on the "minimal energy? no -> sampling" arrow in the figure:** it is
conceptual only. It stands for the repetition over *independent runs*. Within
one run there is **no** retry loop; a run that does not reach the ground-state
energy simply fails (Section 7).

### Phases of the execution script

| # | Phase (`--phase=`) | Where | QPU | Purpose | Output |
|---|---|---|---|---|---|
| 0 | `env` | any | 0 | check environment, token, versions; write metadata | `environment.json` |
| 1 | `dataset` | any | 0 | build and freeze the instance manifest | `data/benchmark_v1.json` + copy in run dir |
| 2 | `preflight` | any | 0 | hard correctness gate (Section 12) | `preflight.json` |
| 3 | `embed` | cluster, parallel | 0 (token needed once for the hardware graph) | compute and cache all embeddings | `embeddings/`, `embedding_stats.jsonl` |
| 4 | `estimate` | any | 0 | QPU budget estimate (dry run) | `budget_estimate.json` |
| 5 | `sa` | cluster, parallel | 0 | arms `sa_cell`, `sa_edge` | `runs_sa_cell.jsonl`, `runs_sa_edge.jsonl` |
| 6 | `qa` | sequential | yes | arms `qa_cell`, `qa_edge` | `runs_qa_cell.jsonl`, `runs_qa_edge.jsonl` |
| 7 | `finalize` | any | 0 | merge everything into one summary | `summary.json` |

`--phase=all` runs 0–7 in order. The analysis (Section 17) is a separate
script and is **not** called by `run.py`.

---

## 4 Dataset (phase `dataset`)

### 4.1 Source and exclusion list (DECIDED)

Only **instances copied 1:1 from the Flow Free game** enter the benchmark. The
source is `data/<size>/normal/v*.py`.

Fixed exclusion list (self-created or not "normal"):

| Excluded | Reason |
|---|---|
| `data/4x4/normal/v1.py` | self-created proof-of-concept baseline |
| `data/5x5/normal/v20.py` | self-created, degenerate (relaxation counterexample) |
| `data/6x5/normal/v1.py` | self-created cycle demonstration |
| `data/6x6/normal/v1.py` | self-created, infeasible on purpose |
| `data/5x5/normal/v6.py` | duplicate of `5x5/normal/v5.py` |
| `data/6x7/normal/v5.py` | duplicate of `6x7/normal/v4.py` |
| `data/7x7/normal/v3.py` | duplicate of `7x7/normal/v2.py` |
| `data/8x8/normal/v2.py` | duplicate of `8x8/normal/v1.py` |
| all of `data/*/keine_loesung/` | infeasible |
| all of `data/*/mehrere_loesungen/` | multiple solutions |
| all of `data/*/with_cycle/` | self-created cycle instance |
| all of `data/*/reserve/` | valid game levels kept in reserve, deliberately **not** in the benchmark (see below) |

Result (audit of 2026-10-15): **103 instances** (111 in `normal/` minus 4
self-created minus 4 duplicates).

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

Grid size × hardness:

| | L < 4.5 | 4.5–6 | 6–8 | L ≥ 8 | sum |
|---|---|---|---|---|---|
| N ≤ 30 | 19 | 4 | 0 | 0 | 23 |
| N 31–45 | 14 | 13 | 9 | 7 | 43 |
| N 46–60 | 4 | 11 | 10 | 0 | 25 |
| N ≥ 61 | 0 | 4 | 5 | 3 | 12 |

Instances added on 2026-10-15 from screenshots (header comment records the
level number; pack not recorded): `9x9/normal/v1–v2`, `8x8/normal/v9–v10`,
`7x7/normal/v14–v18`, `6x8/normal/v1–v2`, `6x9/normal/v1`. Six further valid
game levels were transcribed but kept out of the benchmark to avoid inflating
already dense cells (four 6x6, one 6x8 and one 7x7 with the same `k` and `L`
as an included level); they live in `data/*/reserve/`.

Width and height: the folder name and the game label are `WIDTH x HEIGHT`
(e.g. `6x8` = 6 columns, 8 rows).

**Important:** the header comment `# Flow-Free Instanz (manuell erstellt)` in
many instance files is written automatically by the instance editor
(`src/instance_creator/editor.py:80`). It means "entered with the editor", **not**
"self-created". Provenance must therefore come from the exclusion list above,
never from parsing file headers.

OPEN-1: the exclusion list is believed complete but must be verified once by
the author before the run.

### 4.2 Validation of every instance file (DECIDED, hard)

An instance is rejected with a logged reason if any check fails:

1. `WIDTH`, `HEIGHT`, `NUM_COLORS` present and consistent with `ENDPOINTS`.
2. Exactly `NUM_COLORS` colours, each with exactly 2 terminals.
3. All `2k` terminal cells pairwise distinct and inside the grid.
4. SAT-feasible (Glucose3 via `src/sat/sat_solver.py`). Infeasible → excluded.

### 4.3 Uniqueness and duplicates

- **Uniqueness of the solution** — verified on 2026-10-15: all 103 benchmark
  instances (and the 6 reserve instances) have exactly one solution. Method:
  for every free cell, forbid its colour in the SAT solution and re-solve
  (`solve_sat(inst, allowed=...)`); all re-solves are UNSAT. The `dataset`
  phase repeats this check and records `unique_solution` per instance; a
  non-unique instance is excluded with a logged reason.
- **Duplicates** (same instance rotated, mirrored or with permuted colours) —
  **checked (DECIDED, hard).** The audit of 2026-10-15 found 4 duplicate pairs
  inside `normal/` (plus one inside `mehrere_loesungen/`) although all instances
  were copied from the game; the higher version of each pair is excluded
  (Section 4.1). The `dataset` phase must repeat this check with a canonical
  signature (minimum over the 8 grid symmetries, colour-agnostic set of
  terminal pairs) over **all** categories and abort if an unlisted duplicate
  appears in the benchmark.

### 4.4 Hardness features (DECIDED: store everything)

The new primary hardness scale is

```
L = (n·m − 2k) / k        = mean number of free cells per colour
```

because hardness depends not only on the grid size but also on the number of
colours. Per instance, the manifest stores **all** of the following:

- `width`, `height`, `N = n·m`, `k`, `L`, colour density `2k/N`,
  number of free cells `N − 2k`;
- per encoding: logical, auxiliary and total QUBO variables, quadratic terms,
  QUBO density, coefficient range (min/max |coefficient|) — both **before** and
  **after** preprocessing, plus the preprocessing reduction in percent;
- SAT effort: wall time, number of conflicts, decisions and propagations (as far
  as PySAT/Glucose3 exposes them), number of CEGAR refinements the SAT solver
  needed;
- after phase `embed` (added to the manifest copy in the run directory): per
  encoding embeddable yes/no, physical qubits, max/mean/median/std chain length,
  chain-length histogram;
- provenance (`game`), file path, SHA-256 of the instance file.

### 4.5 Size distribution

OPEN-2: the size distribution is still skewed (28× 6x6, 18× 5x5, 17× 7x7).
Partly addressed on 2026-10-15 by adding 8x8, 9x9 (max. 2, by decision), 7x7
and the new rectangular sizes 6x8 and 6x9; no further 10x10 by decision. Still
open: whether to cap per stratum. Note for QA: the informative region (QA
success between 0 and 1) is roughly 5x5–7x7, so small and medium instances are
the most valuable ones for RQ1/RQ3; large ones mainly serve RQ2 (SA scaling) and
the embeddability wall. Independently of this, every result is reported per
hardness stratum in addition to the global mean (Section 17).

### 4.6 Freezing

The manifest is written to `data/benchmark_v1.json` and frozen. It contains the
SHA-256 of every instance file; any later change of an instance file is
detected at start-up and aborts the run. Every run directory stores the
manifest version it used.

---

## 5 Preprocessing

### 5.1 Filters

Current (thesis) filters in `src/heuristics/preprocessing.py`, applied to a
fixpoint:

1. `endpoint_color_filter` — fixes each terminal to its own colour;
2. `manhattan_distance_filter` — removes a colour from a cell if the shortest
   terminal-to-terminal path through that cell exceeds the colour budget;
3. `degree_consistency_filter` — removes a colour if too few neighbours still
   allow it (one for a terminal, two for a path cell).

OPEN-4: whether to keep exactly these three filters or to add new ones is
undecided (brainstorming pending). Any new filter must be sound, i.e. pass the
soundness gate below. Candidate ideas to discuss: forced-cell propagation (a
cell with a single remaining colour fixes that colour and triggers
re-filtering), bottleneck/articulation reasoning, corner and dead-end rules.

### 5.2 Rules (DECIDED)

- SA and QA use the **identical** preprocessed `allowed` set and therefore the
  identical QUBO per (instance, encoding).
- **Soundness gate (hard):** every (cell, colour) pair of the SAT reference
  solution must still be allowed after preprocessing. Otherwise the run aborts
  with an error naming the instance and the filter. This is checked in
  `preflight`.
- Record per instance and encoding: number of (cell, colour) pairs before/after
  each filter, variables removed, time spent.

---

## 6 QUBO Construction and Solver Parameters (DECIDED)

Parameters are taken from the thesis tuning, with one deliberate change
(DECIDED 2026-10-18): the **annealing time is an experimental factor** for QA,
`T ∈ {20, 50, 100, 200, 400} µs`, instead of a single value. Reason: the only
evidence for a fixed value was the thesis sweep on a single instance (6x6/v19),
where longer anneals helped the edge encoding (p_gs per read ≈ 0.001 below
100 µs, ≈ 0.005 from 350 µs) while the cell encoding never reached the ground
state at any time; the thesis tuning winner (200 µs) lay at the edge of its
search range. With the paper budget the annealing time is therefore measured on
all instances. The chain-strength prefactors were tuned at 200 µs and are kept
for all times.

**Reads (DECIDED 2026-10-18):** QA 1000 reads per call (thesis: 250) and SA
100 reads per run (thesis: 31), sweeps unchanged at 32000. The tuned per-read
settings are unchanged; more reads only make the per-read ground-state
probability `p_gs` more precise on hard instances (with 250 × 10 reads a
`p_gs` below ~1/2500 is mostly measured as 0). 1000 reads at 400 µs take about
0.6 s, below the 1 s limit of `problem_run_duration_range`.

| | A | B | M | P (cycle) | M_ros (cascade) | cs prefactor | anneal | QA reads | SA reads × sweeps |
|---|---|---|---|---|---|---|---|---|---|
| cell | 2 | 1 | 4 | P = A | 2P | 1.2 | 20, 50, 100, 200, 400 µs | 1000 | 100 × 32000 |
| edge | 1 | 1 | — | P = A | 2P | 1.6 | 20, 50, 100, 200, 400 µs | 1000 | 100 × 32000 |

Further settings:

- QA solver: **`Advantage2_system1`, fixed.** If it is unavailable, the run
  stops (no silent fallback). Solver ID, `graph_id` and a snapshot of the
  solver properties are stored with **every** QPU call.
- Pure forward annealing, default schedule apart from `annealing_time`.
- `auto_scale=True` (only penalty ratios matter).
- Chain strength: `uniform_torque_compensation(bqm.spin, prefactor=cs)`, i.e.
  evaluated on the **SPIN** form of the BQM, exactly as `FixedEmbeddingComposite`
  evaluates the callable used in the thesis tuning (`embed_bqm` converts to SPIN
  first). Evaluating it on the BINARY form would give a 4x stronger chain
  (J = Q/4); this bug was found by the equivalence test and fixed on 2026-10-18.
  The resulting absolute chain strength is stored per call.
- Sampler: `FixedEmbeddingComposite(DWaveSampler(...), embedding)` with the
  cached embedding (never `EmbeddingComposite`).
- Broken chains are resolved by majority vote.
- No spin-reversal transforms.
- SA: `dwave.samplers.SimulatedAnnealingSampler`, default beta schedule
  (derived from the BQM), `num_reads=100`, `num_sweeps=32000`.
- Cell encoding: terminal variables are fixed in the BQM
  (`qubo_cell.fix_endpoints_cell`), exactly as in the thesis.
- `E_min` (theoretical ground-state energy) per (instance, encoding) from the
  SAT reference via `qubo.theoretical_min_energy(bqm, inst, encoding,
  ref_sol, allowed)`, computed on exactly the BQM that is sampled
  (including fixed terminals). Energy comparisons use a tolerance
  `eps = 1e-6`.
- Fairness: **best-vs-best** — each solver with its own tuned parameters.
  Budget-neutral per-read metrics (`p_gs`) are recorded in addition.

Known caveat for the paper: the SA and QA tuning winners lay at the edge of the
thesis search ranges, so better parameters may exist.

---

## 7 Run Semantics — Exact Definition (DECIDED, most important part)

A **run** is one independent solving attempt for one (instance, arm) and, for
QA, one annealing time. There are **10 runs** per (instance, arm) for SA and per
(instance, arm, annealing time) for QA, `run_index = 0..9`; every QA record
stores its `annealing_time_us`.

Each run executes the corrected CEGAR loop with `maxIter = 5`:

```
Q   <- base QUBO of (instance, encoding)          # identical for all runs
emb <- cached embedding (QA only)
for it = 1 .. 5:
    S <- one sample call on Q                      # QA: 1000 reads, SA: 100 reads
    energies of all reads are computed on the logical BQM (after unembedding)
    G <- distinct reads with E <= E_min + eps      # ground-state reads
    if G is empty:
        status = "no_ground_state"; stop           # run fails, NO retry
    for every read in G: decode -> board; verify(board)
    if any read in G is valid:
        status = "solved"; stop
    # here: G non-empty, but no read in G is valid
    for every read in G:
        cell encoding:
            the verifier MUST report only connectivity (cycle) violations.
            Anything else (coverage / endpoint / degree) at E_min is a BUG
            -> abort the whole experiment with a full dump of the read.
        edge encoding:
            degree violation (touching paths, relaxation) -> count
            "relaxation_violation_at_ground_state"; no cycle term for it
        cycles <- FindCycles(board)                 # genuine closed cycles only
    C <- union of all genuine cycles, deduplicated by (colour, cell set)
    if C is empty:
        status = "ground_state_invalid_no_cycle"; stop
    for each cycle in C: Q <- Q + H_cycle(cycle)   # Rosenberg cascade, M_ros = 2P
    QA only: re-embed Q (warm start from emb, same embedding parameters)
status = "cegar_exhausted"                          # 5 iterations used
```

Rules and invariants:

- **Trigger:** a cycle term may only be added for a read that reaches the
  ground-state energy `E_min`. For the cell encoding, `E = E_min` already
  implies that all static constraints (coverage, degree, Rosenberg) are
  satisfied (all penalty terms are non-negative and zero exactly for satisfied
  constraints; this relies on `M >= 4B`, checked in preflight). The only
  possible remaining defect is a disconnected cycle.
- **Which reads:** **all** distinct reads at `E_min` are evaluated, not only the
  single lowest-energy read (the thesis checked only `sampleset.first`; two
  reads can share `E_min`, one valid and one with a cycle).
- **Success** of a run = at least one read whose decoded board passes the
  verifier with zero violations (strict). `ground_state_reached` is recorded
  separately.
- `E_min` does not change when cycle terms are added (a valid solution sets
  every cycle product and every cascade auxiliary to 0).
- Edge relaxation case (DECIDED): a read at `E_min` with a degree violation is a
  failure for that read, is counted, and never triggers a cycle term.
- Expected behaviour: on genuine game instances no cycle term is expected to be
  triggered at all. Every trigger is nevertheless logged in full detail.
- **Proven beforehand (SAT ground-state census, 2026-10-15):** on all 103
  benchmark instances, both QUBOs (with and without preprocessing) have exactly
  **one** ground state, the solution. Cycle and relaxation ground states exist
  only on the self-created instances (6x5/v1, 5x5/v20). CEGAR therefore cannot
  trigger in this run; it stays active anyway (DECIDED) as a safety net.
- **Energy below the ground state:** any read with `E < E_min − eps` is a
  **BUG abort** (wrong formulation or wrong `E_min`).
- **Edge encoding, non-degree violation at `E_min`** (coverage / endpoint) is a
  **BUG abort** as for the cell encoding; only degree violations count as
  relaxation.
- **Counting reads:** QPU SampleSets are aggregated. All read counts (`p_gs`,
  `n_reads_at_E_min`) use `num_occurrences`, never the number of rows.

Author's note: the trigger rule was decided in the Q&A of 2026-10-15; the author
may still refine its wording.

---

## 8 FindCycles — Corrected Definition (DECIDED)

The thesis implementation (`src/sa/sa_solver.find_cycles` +
`src/qubo/cegar.cycle_components`) reports **every** cell that is not reachable
from the first terminal, including fragments. It must **not** be used by the
final experiment (keep it untouched for thesis reproducibility). Implement a
new function, e.g. `src/qubo/cycles.py::find_genuine_cycles`.

Definition of a genuine cycle of colour `c`:

- **Cell encoding:** a connected component `K` of cells of colour `c` (grid
  adjacency) such that `K` contains no terminal and every cell in `K` has
  exactly 2 neighbours of colour `c` inside `K`. Returned as an ordered cell
  list of length `r >= 4`.
- **Edge encoding:** a connected component of active edges of colour `c` that
  contains no terminal and in which every vertex has exactly 2 active incident
  edges of colour `c`. Returned as the ordered list of its `r` edges.

Never returned: paths, fragments, components containing a terminal, single
cells. The thesis special case `r = 1` (penalising a single cell) is removed.

No-good variables per cycle:

- cell: the variables `x_{v,c}` of all cycle cells;
- edge: the active edge variables `e_{uv,c}` along the cycle (exactly `r`).

`H_cycle = P · prod(z_i)` is added through the existing recursive Rosenberg
cascade (`qubo.add_cycle_penalty`) with `M_ros = 2P`. Record per term: colour,
cycle length `r`, auxiliaries added (`r − 1`), QUBO size before and after.

Note: under the trigger of Section 7 every terminal-free component is
automatically a closed cycle (all degrees equal 2), so fragments cannot occur.
The explicit cycle check is kept as a safety assertion.

---

## 9 Embedding (phase `embed`, DECIDED)

- Hardware graph: the `Advantage2_system1` working graph is fetched **once**
  (needs the token, no QPU time) and stored as `hardware_graph.json` together
  with its `graph_id`. All embeddings are then computed offline and in parallel
  against this file. If the live solver's `graph_id` differs at QA time, the run
  stops.
- `minorminer.find_embedding`, **5 seeds (0–4)**, `tries=20`,
  `chainlength_patience=30`, **`timeout=100 s` per seed**.
- Selection of the best seed: smallest max chain length → smallest chain-length
  standard deviation → fewest physical qubits.
- Logged per seed: success, `timeout_hit`, wall time, physical qubits, full list
  of chain lengths, max/mean/median/std.
- Stored per (instance, encoding) as `embeddings/<instance>__<encoding>.json`
  and reused unchanged for all 10 runs.
- Not embeddable (no seed succeeds) → QA arms are skipped for that
  (instance, encoding) and flagged `not_embeddable`; SA still runs. A failure is
  not a proof of non-embeddability (to be stated in the paper).
- CEGAR re-embedding at runtime (only if a cycle term is added): warm start with
  the cached embedding as `initial_chains`, same parameters; the new embedding
  is stored next to the run.

---

## 10 Execution Order, Parallelism and Seeds (DECIDED)

1. Laptop smoke test (Section 13) must have passed.
2. On the LMU machine: `env` → `dataset` → `preflight` → `embed` → `estimate`
   → `sa` → `qa` → `finalize`.
3. **SA** (`sa_cell`, `sa_edge`) for **all** instances first. Embeddings and SA
   run in parallel across instances, **one thread per process** (set
   `OMP_NUM_THREADS=1`, `MKL_NUM_THREADS=1`, `OPENBLAS_NUM_THREADS=1`).
4. **QA** runs strictly sequentially. For each instance, the annealing times
   run in ascending order; for each time, `qa_cell` (10 runs) and `qa_edge`
   (10 runs) run directly after each other, so an abort always leaves paired
   data per (instance, annealing time).
5. QA instance order: **stratified interleaving** across hardness strata (round
   robin over `L` strata), so that an abort leaves a representative rather
   than an easy subset. The exact order is computed once, deterministically,
   and stored in `config.json`.
6. No instance is skipped on QA because of the wall; all embeddable instances
   run all 10 runs.

Seeds:

| What | Seed |
|---|---|
| SA, run `r`, CEGAR iteration 1 | `42 + r` (identical for cell and edge and all instances → paired runs) |
| SA, run `r`, CEGAR iteration `i > 1` | `42 + r + 1000·(i − 1)` (no collision with other runs) |
| embedding seeds | `0, 1, 2, 3, 4` |
| CEGAR re-embedding | the seed of the selected base embedding |
| QA sampling | not seedable (QPU is stochastic); stated in the metadata |

All seeds are written to `config.json`.

OPEN-6: whether the LMU machine uses Slurm (array jobs for `embed`/`sa`, one
job for `qa`) or a plain multiprocessing pool is not decided yet.

---

## 11 QPU Budget

- **Available (DECIDED 2026-10-18): 50 h, valid only until 2026-10-31**
  (end of the current D-Wave contract). Tracked separately from the thesis
  tracker in `results/qpu_budget_paper.json` (`src/final_experiment/budget.py`,
  git-ignored, lives on the cluster because QPU is only used from there). After
  2026-10-31 every QPU call is refused (`estimate` aborts, `qa` stops cleanly);
  a new budget must then be entered in `config.py`. `--budget_s` can set a lower
  budget for a single run. The cycle PoC books into the same file.
- Rough estimate: 0.22–0.6 s QPU access time per call (1000 reads at 20–400 µs
  plus programming and readout), about 155 embeddable (instance, encoding)
  pairs × 5 annealing times × 10 runs ≈ 7,750 calls → **about 45 minutes** of
  QPU time and about 3.5–4 h of wall time (≈ 1.3 s network overhead per call).
- Phase `estimate` is **mandatory**: it computes the expected QPU access time
  from the cached embeddings and the solver timing model (programming +
  reads × (anneal + readout + delay)) and aborts if
  `1.5 × estimate > remaining budget`.
- Every QPU call records the full `sampleset.info["timing"]` and books into the
  paper budget (`results/qpu_budget_paper.json`). The thesis tracker
  `results/qpu_budget.json` is no longer updated (OPEN-10 resolved).
- The QA phase stops cleanly (and is resumable) if the remaining budget falls
  below the estimated cost of the next (instance, encoding) block.

---

## 12 Preflight — Hard Correctness Gate (phase `preflight`, DECIDED)

Runs on every instance and both encodings before any sampling. Any failure
excludes the instance with a logged reason, or aborts if it indicates a code bug.

| # | Check | Catches |
|---|---|---|
| 1 | instance validity (Section 4.2) | corrupt data |
| 2 | SAT reference exists and the verifier reports 0 violations on it | SAT/verifier mismatch |
| 3 | energy of the reference solution == `E_min` for each encoding | wrong coefficients or constants |
| 4 | **SAT ground-state census** on every instance and both encodings: enumerate all zero-penalty assignments (cell: one colour per cell + exact same-colour degree; edge: exact vertex degree + one colour per vertex), restricted to the preprocessed `allowed` set, and classify each as valid / cyclic / relaxed. Expected: exactly 1 (valid) per instance and encoding (result of 2026-10-15). `dimod.ExactSolver` is **not** usable: the smallest benchmark QUBO already has 48 (cell) / 31 (edge) variables | formal correctness of both encodings; exact relaxation gap of the edge encoding |
| 5 | **decoder round trip:** reference → bitstring → `reconstruct` → board == reference | decoder bugs, especially edge-to-cell derivation |
| 6 | **preprocessing soundness** (Section 5.2) | unsound filters |
| 7 | **FindCycles unit tests** on constructed boards: a genuine cycle is found; a fragment, an open path and a component containing a terminal are **not** found; the cycle term makes the cycle configuration non-optimal while the valid solution keeps `E_min` | regression of the old fragment bug |
| 8 | penalty bounds `M >= 4B`, `A, B, P > 0`, `M_ros = 2P` | invalid configuration |
| 9 | environment: token present (env var), solver reachable, versions recorded | broken setup |

---

## 13 Smoke Test (DECIDED)

Runs on the **CIP-pool Slurm cluster** (decision 2026-10-18, so that the
cluster setup is tested as well) before the main run and calls **every** step
of the pipeline, including real QPU calls. The laptop (Windows) is only used for
development and the mock mode.

- Instances (5): `4x4/normal/v1` (self-created baseline; allowed here because
  the smoke test needs no game provenance), `5x5/normal/v1`, `5x5/normal/v2`,
  `6x6/normal/v3`, `6x6/normal/v4`.
- All phases, all 4 arms, **1 run per arm** (≈ 10 QPU calls, a few seconds of
  QPU time).
- Output to `results/final_experiment_smoke/<timestamp>/`, never mixed with the
  main run.
- The live dashboard (Section 14) is used and checked during the smoke test.
- Windows specifics: run Python in UTF-8 mode (`PYTHONUTF8=1`), use `pathlib`
  everywhere.
- Manual checklist after the smoke test: all JSONL records complete, raw data
  readable, `E_min` consistent, no BUG abort, dashboard showed every phase,
  budget tracker updated.

Command: `python experiments/final_experiment/run.py --smoke --phase=all`.

**Tests** (`experiments/final_experiment/tests/`): `equivalence_old_vs_new.py`
compares the thesis code path (`cegar_sa`, `qa.sampling.solve_run_penalty`,
`build_bqm_fixed`) with the new runner for identical seeds/embeddings (SA, mock
QA, QUBO and E_min must be identical); `audit_run.py <run_dir>` recomputes every
stored iteration-1 metric from the raw SampleSets. The first real smoke run
(`results/final_experiment_smoke/2026-10-18_16-16-25`) still used the 4x chain
strength and is superseded.
The token must be set beforehand in the shell (PowerShell:
`$env:DWAVE_API_TOKEN = "..."`).

**Mock mode (development only):** `--mock-qpu` replaces the QPU with
`dwave.system.testing.MockDWaveSampler` (Zephyr topology, same shape as
Advantage2). It runs every phase including `qa` without a token and without QPU
time. Results go to `results/final_experiment_mock/<timestamp>/`, the budget
tracker is **not** updated, and mock results are never used for the paper.
Used to test the pipeline before the real smoke test.

---

## 14 Live Dashboard (DECIDED)

A separate, **read-only** local web dashboard (Flask, like `Test_Program/`),
not terminal output.

- Started separately: `python experiments/final_experiment/dashboard.py
  --run <run_dir>`; it only reads the run directory and never influences the run.
- Auto-refresh every few seconds.
- For the main run on the LMU machine: open via SSH tunnel
  (`ssh -L 5000:localhost:5000 <lmu-host>`) or on a synced copy of the run
  directory.
- The execution script writes a small heartbeat file `progress.json` (atomic
  write) after every run.
- Shows:
  - **progress + ETA:** phase, arm, instance, run x/10, CEGAR iteration,
    elapsed time, estimated remaining time;
  - **QPU budget:** consumed vs. dry-run estimate vs. remaining budget;
  - **live results:** success rate per arm so far, last energy vs. `E_min`,
    `p_gs`, number of CEGAR triggers;
  - **board + errors:** the last decoded board (rendered grid), its violations,
    warnings, exceptions, BUG aborts.

---

## 15 Output Layout and Record Schemas (DECIDED)

```
results/final_experiment/<timestamp>/
  config.json            all parameters, seeds, QA order, code version
  environment.json       hardware, OS, Python, package versions, git commit + dirty flag
  manifest.json          copy of the frozen benchmark + embedding stats
  preflight.json         result of every gate per (instance, encoding)
  hardware_graph.json    Advantage2_system1 working graph + graph_id
  embeddings/            <instance>__<encoding>.json
  embedding_stats.jsonl  one line per (instance, encoding, seed)
  qubos/                 <instance>__<encoding>.json (base BQM) + CEGAR-extended BQMs
  budget_estimate.json
  runs_sa_cell.jsonl     one line per run, append-only
  runs_sa_edge.jsonl
  runs_qa_cell.jsonl
  runs_qa_edge.jsonl
  raw/<arm>/<instance>/[T<t>_]run<r>_it<i>.json.gz   full SampleSet (T<t>_ for QA)
  progress.json          heartbeat for the dashboard
  log.txt                full log
  summary.json.gz        written by phase finalize (compact JSON, gzip)
```

- JSONL files are **append-only** (one complete JSON object per line, flushed
  and fsynced) and are the basis for **resume**: `--resume=<timestamp>` skips
  every (instance, arm, run) that already has a record with a status other than
  `error`.
- All other files are written atomically (write to a temp file, then rename).
- Git (DECIDED): `config.json`, `environment.json`, `manifest.json`,
  `preflight.json`, `budget_estimate.json`, all `runs_*.jsonl`,
  `embedding_stats.jsonl` and `summary.json.gz` are committed. `raw/`, `qubos/`,
  `embeddings/` are git-ignored and backed up externally — OPEN-7: where.

### 15.1 Per-run record (`runs_<arm>.jsonl`)

```
instance, arm, solver (SA|QA), encoding, run_index, annealing_time_us (QA), seed,
status: solved | no_ground_state | ground_state_invalid_no_cycle |
        cegar_exhausted | error,
success (bool), ground_state_reached (bool), E_min, eps,
iterations: [ per CEGAR iteration:
    it, seed, num_reads, energies summary (min, mean, median, max, std),
    E_best, n_reads_at_E_min, p_gs (= n_reads_at_E_min / num_reads),
    n_distinct_ground_states, n_valid_ground_states,
    violations of the best read by category (coverage, endpoint, degree, connectivity),
    violations of every ground-state read by category,
    relaxation_violation_at_ground_state (count),
    cycles_found: [ {colour, r, cells|edges, aux_added} ],
    qubo_size_before / after (vars, aux, quadratic terms),
    QA only: chain_strength, chain_break_fraction (mean, max, per-read in raw),
             embedding used (id/hash), re-embedding stats if any,
             timing: full sampleset.info["timing"] (qpu_access_time,
             qpu_programming_time, qpu_sampling_time, qpu_anneal_time_per_sample,
             qpu_readout_time_per_sample, qpu_delay_time_per_sample,
             post_processing times), wall_time, network/overhead time,
             solver_id, graph_id, problem_id,
    SA only: cpu_time, wall_time,
    stage timings: build, sample, unembed, decode, verify, find_cycles,
    raw_file (path to the stored SampleSet) ],
best board (decoded) and its verifier violations,
error (type + message + traceback) if status == error,
timestamp_start, timestamp_end
```

### 15.2 What the execution script computes vs. the analysis (DECIDED)

The execution script stores **raw values only** (everything in 15.1 plus the
manifest and embedding stats). All aggregates — success rates, TTS99, ARPD,
confidence intervals, tests, plots, tables — are computed by the separate
analysis script from the stored files. The goal: **never re-run the experiment
because a metric is missing.**

`summary.json` (phase `finalize`) only merges the records into one file
(per instance, per arm, all runs) without statistics.

---

## 16 Error Handling (DECIDED)

- QPU/network errors: 4 attempts with exponential backoff (as in
  `qa.sampling.solve_run_penalty_resilient`). After the last attempt the run is
  recorded with status `error` — **not** as unsolved — and the experiment
  continues. `error` runs are excluded from success statistics and are re-run
  by `--resume`.
- QPU time consumed by failed attempts is still recorded in the budget tracker.
- **BUG aborts** (stop everything, write a full dump): a cell-encoding read at
  `E_min` with a non-cycle violation; a preflight gate failure that indicates a
  code error; a `graph_id` mismatch; a changed instance file hash.
- `KeyboardInterrupt` and crashes leave consistent files (atomic writes,
  append-only JSONL), so `--resume` always works.

---

## 17 Pre-Registered Analysis Plan (separate script, DECIDED)

Not part of `run.py`. Planned as `src/final_experiment/analyze.py <run_dir>`.

- **Annealing time used in comparisons (DECIDED 2026-10-18, fixed before the
  run):** for every comparison that involves QA (RQ1 under QA, the RQ1
  interaction, RQ2, RQ3), each encoding uses the annealing time with the
  **lowest median TTS99 in QPU access time over all benchmark instances**
  (unsolved instance = infinite TTS; ties → the shorter time). All five times
  are reported in addition as a sensitivity analysis, and cell vs. edge is also
  compared at equal annealing time.
- **Primary metrics (DECIDED 2026-10-15):** `p_gs` per read and TTS99 for RQ2
  and for every comparison that involves SA, including the RQ1 interaction
  (SA almost surely solves nearly everything at 31 × 32000, and a run of 31 SA
  reads is not comparable to a run of 250 QA reads). Success rate per
  (instance, arm) = solved runs / valid runs (`error` excluded) is primary only
  for cell vs. edge under QA and is reported everywhere else.
- **Not embeddable (DECIDED):** primary analysis counts an (instance, encoding)
  without embedding as **not solved** (success 0); secondary analysis uses only
  instances embeddable in both encodings.
- **Tuning instances (DECIDED):** five benchmark instances were training
  instances of the thesis tuning (5x5 v1, v3, v5; 6x6 v5, v6); no special
  handling.
- **Secondary metrics:** TTS99 wall time (interpreted with caution because of
  network overhead), ARPD (only
  within one encoding), violations per run by category, chain-break fraction,
  max/mean chain length, physical qubits, QUBO size, CEGAR triggers.
- **Tests:** paired throughout. Wilcoxon signed-rank for continuous metrics,
  McNemar exact for binary outcomes (solved at > 0 %, >= 50 %, 100 %), Holm
  correction within each RQ, Wilson 95 % CI for success rates. TTS only on
  instances solved by both arms (stated wherever reported).
- **Descriptive:** mean ± standard deviation as in the supervisors' papers.
- **Strata:** every result also per hardness stratum of `L` (e.g. terciles) and
  per grid size.
- **RQ1 interaction:** compare the cell–edge difference under SA with the one
  under QA.
- **RQ3:** success vs. max chain length, vs. `L`, vs. `N` (logistic fit,
  Spearman); compare the predictive power of `L` and `N`; report the largest
  solved / first unsolved / largest embeddable instance per axis.

---

## 18 Environment (partly OPEN)

- Main run: LMU machine, Linux. Slurm availability and setup: OPEN-6.
- **CIP-pool Slurm, verified 2026-10-18** (`slurm/test_env.sbatch`, job 224619):
  login `fersing@remote.cip.ifi.lmu.de` (login servers only for submitting);
  partition `All` (no default partition, always pass `-p`/`--partition`);
  nodes with 10–14 cores and ~121 GB RAM, but Slurm reports memory as 1 MB, so
  job scripts must **not** use `--mem`; compute nodes reach the D-Wave cloud
  (`Advantage2_system1`, `graph_id` 01971b5a0f, 4575 qubits); Python 3.12.3,
  venv `~/venvs/flowfree` with the same pinned packages as locally (python-sat
  1.9.dev16 on the cluster vs. 1.9.dev2 locally); code in `~/paper-flowfreeQUBO`
  via a read-only deploy key; token file `~/.dwave_token` (mode 600) is exported
  to `DWAVE_API_TOKEN` inside the job script only. Limits: max 15 running /
  30 submitted jobs per user; a job is suspended while a local user is logged in
  on its node (use CPU time, not wall time, for SA timing). Harmless warning:
  `Unable to create TMPDIR` (falls back to `/tmp`). The login shell is zsh with
  `noclobber` (`>>` does not create files; use `touch` first or `>|`).
  SA results are bit-identical to the laptop for the same seeds.
- Python version and a pinned lock file (`requirements-lock.txt` via
  `pip freeze`): OPEN-6. Regardless, all package versions are written to
  `environment.json`.
- D-Wave token: **only** via the environment variable `DWAVE_API_TOKEN`. The
  new code must not read `.env` files (the thesis scripts use `load_dotenv`).
  The token is never logged or written to any output file.
- Recorded metadata: hostname, CPU model, number of cores, RAM, OS, Python
  version, versions of dwave-ocean-sdk / dimod / dwave-system /
  dwave-samplers / minorminer / pysat / networkx / numpy, git commit and dirty
  flag, solver ID, `graph_id`, solver properties snapshot, start/end time.

---

## 19 Code Layout and Reuse

New code (proposal):

```
experiments/final_experiment/run.py        CLI, phase dispatch
experiments/final_experiment/dashboard.py  live dashboard (Flask, read-only)
src/final_experiment/dataset.py            manifest, validation, hardness features
src/final_experiment/preflight.py          gate checks of Section 12
src/final_experiment/embed.py              parallel embedding + cache
src/final_experiment/estimate.py           QPU budget estimate
src/final_experiment/runner.py             run semantics of Section 7 (SA + QA)
src/final_experiment/io.py                 JSONL, atomic writes, resume, raw storage
src/qubo/cycles.py                         find_genuine_cycles (Section 8)
src/final_experiment/analyze.py            analysis (separate, Section 17)
```

Reuse (do not duplicate):

| Module | Functions |
|---|---|
| `src/qubo/__init__.py` | `build_qubo`, `build_bqm_fixed`, `qubo_stats`, `reconstruct`, `theoretical_min_energy`, `reference_solution`, `add_cycle_penalty` |
| `src/qubo/qubo_cell.py`, `qubo_edge.py` | encodings, `fix_endpoints_cell`, `enumerate_edge_vars` |
| `src/heuristics/preprocessing.py` | `endpoint_color_filter`, `manhattan_distance_filter`, `degree_consistency_filter`, `filter_stats` |
| `src/sat/sat_solver.py` | `solve_sat` |
| `experiments/solution_verifier/solution_verifier.py` | `verify` |
| `src/benchmark_stats.py` | `categorize_violations`, `classify_violation` |
| `src/qa/sampling.py` | `make_sampler`, `embed_warm`, retry logic of `solve_run_penalty_resilient` |
| `src/qpu_budget.py` | `load`, `update` |

Do **not** reuse for the final experiment: `src/sa/sa_solver.find_cycles`,
`src/qubo/cegar.cycle_components` (fragment bug), and the `.env`/`load_dotenv`
token handling.

---

## 20 Open Decisions

| ID | Topic | Status / options |
|---|---|---|
| OPEN-1 | exclusion list (Section 4.1) | RESOLVED 2026-10-18: confirmed complete by the author (103 instances) |
| OPEN-2 | skewed size distribution | RESOLVED 2026-10-18: no cap, all 103 instances; results are reported per hardness stratum and grid size |
| OPEN-3 | uniqueness of solutions | RESOLVED 2026-10-15: all 103 unique (SAT check per free cell); repeated in `dataset` |
| OPEN-4 | preprocessing extensions | RESOLVED 2026-10-18: keep exactly the three thesis filters |
| OPEN-5 | QPU budget for the paper | RESOLVED 2026-10-16 (supervisor): about 50 h are left in the current D-Wave contract, valid until **2026-10-31**; the next contract from 2026-11-01 may have fewer hours per month. QA runs should therefore finish before 2026-10-31 |
| OPEN-6 | LMU environment | supervisor (2026-10-16): Slurm cluster of the CIP pool; the chair's workstations are possible if the compute is too large (needs a compute estimate). Python version, lock file, job layout still open |
| OPEN-7 | external backup location for `raw/`, `qubos/`, `embeddings/` | RESOLVED 2026-10-18: two copies, cluster home + laptop (copied back with scp after each run); an extra archive is optional |
| OPEN-8 | tuned parameters | thesis tuning kept; annealing time measured as a factor {20, 50, 100, 200, 400} µs (decided 2026-10-18); no other re-tuning |
| OPEN-9 | duplicates | RESOLVED 2026-10-15: checked, 4 duplicates excluded, check is a hard gate in `dataset` |
| OPEN-10 | budget tracker | RESOLVED 2026-10-18: separate paper budget, 50 h valid until 2026-10-31 (Section 11) |
| OPEN-11 | trigger wording | rule decided (Section 7); the author may refine the formulation |
| OPEN-12 | cycle proof of concept | separate later experiment; whether it reuses this runner is undecided |

---

## 21 Pitfalls Checklist for the Implementer

- [ ] Never use the old `find_cycles` (fragment bug).
- [ ] Evaluate **all** reads at `E_min`, not only `sampleset.first`.
- [ ] Compute `E_min` on exactly the sampled BQM (fixed terminals for cell).
- [ ] Compare energies with `eps`, never with `==`; `E < E_min − eps` is a BUG.
- [ ] Count QA reads with `num_occurrences` (aggregated SampleSets).
- [ ] Energies from QA must be the logical energies after unembedding.
- [ ] Same `allowed` set, same QUBO, same embedding for all runs of an
      (instance, encoding).
- [ ] QA cell and edge of one instance directly after each other.
- [ ] `error` ≠ unsolved.
- [ ] Token only from `DWAVE_API_TOKEN`; never logged.
- [ ] Append-only JSONL + atomic writes; resume tested in the smoke test.
- [ ] One thread per process for SA/embedding workers.
- [ ] Check `graph_id` before QA; stop on mismatch.
- [ ] The dashboard is read-only.
- [ ] Store raw SampleSets; nothing that the analysis might need is computed
      only in memory.

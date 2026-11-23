"""All tables of the dataset: columns, types, descriptions.

The schema is binding: build.py writes exactly these columns in this order,
and every field of a record that is missing here aborts the build
(records.UnknownField). So nothing is lost silently while flattening. The
data dictionary in the README is also generated from the schema.

Types: str, bool, int8, int16, int32, int64, float32, float64,
       json (text with JSON), binary, list_int16, list_int32, list_float64
"""
import pyarrow as pa

PA_TYPES = {
    "str": pa.string(), "bool": pa.bool_(), "int8": pa.int8(), "int16": pa.int16(),
    "int32": pa.int32(), "int64": pa.int64(), "float32": pa.float32(),
    "float64": pa.float64(), "json": pa.string(), "binary": pa.binary(),
    "list_int16": pa.list_(pa.int16()), "list_int32": pa.list_(pa.int32()),
    "list_float64": pa.list_(pa.float64()),
}


def C(name, typ, desc):
    assert typ in PA_TYPES, typ
    return (name, typ, desc)


# ------------------------------------------------------------ building blocks

ARM_KEY = [
    C("instance", "str", "instance ID, e.g. 7x7_normal_v1 (file data/7x7/normal/v1.py)"),
    C("arm", "str", "sa_cell, sa_edge, qa_cell or qa_edge (solver x encoding)"),
    C("annealing_time_us", "int32", "QA: annealing time in µs (20, 50, 100, 200, 400); SA: empty"),
]
RUN_KEY = ARM_KEY + [
    C("run_index", "int16", "run number 0-9 within (instance, arm, time)"),
]
CYCLE_RUN = C("cycle_run", "str", "cycle run (run ID of the cycle experiment, e.g. "
              "2026-11-14_16-03-10_job228753) or 'base' for the main run (final_experiment)")
ITER_KEY = RUN_KEY + [
    CYCLE_RUN,
    C("branch", "str", "base (iteration 1 from the main run), cegar or control"),
    C("it", "int16", "iteration; 1 = base iteration of the main run, 2-10 = extra "
      "iterations of the cycle run"),
]
SOLVER_ENC = [
    C("solver", "str", "SA or QA"),
    C("encoding", "str", "cell or edge"),
]
UIDS_RUN = [C("run_uid", "int32", "integer key of the base run (runs.run_uid); "
              "for joins without empty annealing_time_us")]
UID_ITER = [C("iteration_uid", "int32", "integer key of the iteration "
              "(iterations.iteration_uid)")]
CYCLE_META = [
    C("sa_temperature", "str", "SA only: 'base' = in both branches the fixed default beta_range "
      "of the base QUBO (identical to the main run); QA: empty"),
    C("primary", "bool", "True for the main variant of the paper (cycle_variant 'cascade', "
      "CEGAR-C) and the main run; False for the supporting variants"),
    C("cycle_variant", "str", "cycle runs: 'cascade' (Rosenberg cascade, cycle_static_local, "
      "CEGAR-C), 'log' (logarithmic cycle term, cycle_static_log, CEGAR-L), 'log_allcolors' "
      "(log term, every cycle in all colors, cycle_static_log_allcolors, CEGAR-LA); "
      "main run: empty"),
    C("iteration_rule", "str", "cycle runs: 'fixed' = both branches always run all iterations "
      "2..max_iter; main run: empty"),
]
QUBO_SIZE = lambda pre, what: [  # noqa: E731
    C(f"{pre}_variables", "int32", f"{what}: total variables"),
    C(f"{pre}_logical", "int32", f"{what}: logical variables (x_v,c or e_uv,c)"),
    C(f"{pre}_aux", "int32", f"{what}: auxiliary variables (Rosenberg, cycle cascades)"),
    C(f"{pre}_quadratic_terms", "int32", f"{what}: quadratic terms"),
    C(f"{pre}_density", "float64", f"{what}: density = terms / (n(n-1)/2)"),
    C(f"{pre}_coef_min_abs", "float64", f"{what}: smallest absolute value of a coefficient != 0"),
    C(f"{pre}_coef_max_abs", "float64", f"{what}: largest absolute value of a coefficient"),
]
NEW_VIOLATIONS = lambda pre, what: [  # noqa: E731
    C(f"{pre}class", "str", f"{what}: solution (board valid), cycle (at least one genuine "
      "cycle) or invalid; see the violation definitions in the README"),
    C(f"{pre}coverage", "int16", f"{what}: free cells without a color + with several colors"),
    C(f"{pre}coverage_empty", "int16", f"{what}: free cells without a color"),
    C(f"{pre}coverage_multi", "int16", f"{what}: free cells with several colors"),
    C(f"{pre}degree", "int16", f"{what}: (cell, color) pairs with a wrong number of same-colored "
      "neighbors (terminal 1, otherwise 2)"),
    C(f"{pre}n_cycles", "int16", f"{what}: genuine cycles (closed rings without a terminal)"),
    C(f"{pre}cycle_lengths", "list_int16", f"{what}: length of each genuine cycle (cells)"),
    C(f"{pre}disconnected_cells", "int16", f"{what}: free (cell, color) pairs in components "
      "without both terminals that are not a genuine cycle (fragments)"),
    C(f"{pre}correct_cells", "int16", f"{what}: free cells with exactly the color of the solution"),
    C(f"{pre}hamming", "int32", f"{what}: logical variables that differ from the solution"),
    C(f"{pre}edge_degree", "int16", f"{what}: edge only: (cell, color) pairs with a wrong number "
      "of active edges (terminal 1, otherwise 2)"),
    C(f"{pre}edge_cycles", "int16", f"{what}: edge only: genuine cycles on the active edges "
      "(find_genuine_cycles, as the CEGAR trigger)"),
]
LOWEST = lambda pre, what: [  # noqa: E731
    C(f"{pre}lowest_energy_reads_E_lowest", "float64", f"{what}: lowest energy"),
    C(f"{pre}lowest_energy_reads_n_distinct_reads", "int32",
      f"{what}: distinct reads (logical variables) at the lowest energy"),
    C(f"{pre}lowest_energy_reads_n_distinct_with_cycle", "int32",
      f"{what}: of these, with at least one genuine cycle (encoding view as in CEGAR)"),
    C(f"{pre}lowest_energy_reads_n_reads", "int32", f"{what}: reads at the lowest energy"),
    C(f"{pre}lowest_energy_reads_n_reads_with_cycle", "int32", f"{what}: of these, with a cycle"),
    C(f"{pre}lowest_energy_reads_n_cycles", "int32",
      f"{what}: distinct genuine cycles in these reads (deduplicated)"),
]
BRANCH = lambda b: [  # noqa: E731
    C(f"{b}_status", "str", f"{b}: final status of the branch (cegar: solved, exhausted; "
      "control: solved, unsolved); solved from the first solved iteration"),
    C(f"{b}_success", "bool", f"{b}: the branch found a valid read at E_min"),
    C(f"{b}_iterations_used", "int16", f"{b}: extra iterations of the branch"),
    C(f"{b}_best_board", "json", f"{b}: best board of the branch (rows y, -1 = multi-colored, "
      "null = no color)"),
    C(f"{b}_best_board_violations", "json", f"{b}: messages of the old verifier for the best board"),
] + ([
    C(f"{b}_cycle_terms_total", "int16", f"{b}: cycle terms in the QUBO at the end"),
] + QUBO_SIZE(f"{b}_qubo_size_final", f"{b}: QUBO at the end") + [
    C(f"{b}_events", "json", f"{b}: events (e.g. failed re-embedding)"),
] if b == "cegar" else []) + [
    C(f"{b}_solved_it", "int16", f"{b}: iteration of the solution (empty = unsolved)"),
    C(f"{b}_qpu_access_time_us_total", "int64", f"{b}: QPU time of the extra iterations [µs]"),
    C(f"{b}_cpu_time_s_total", "float64", f"{b}: SA CPU time of the extra iterations [s]"),
    C(f"{b}_qpu_access_time_us_to_solve", "int64", f"{b}: QPU time of the extra iterations up to "
      "and including the first solved one (unsolved: all) [µs]"),
    C(f"{b}_cpu_time_s_to_solve", "float64", f"{b}: SA CPU time of the extra iterations up to "
      "and including the first solved one (unsolved: all) [s]"),
    C(f"{b}_wall_time_s_total", "float64", f"{b}: wall time of the extra iterations [s]"),
    C(f"{b}_best_base_energy", "float64", f"{b}: lowest energy on the base QUBO over "
      "iteration 1 and all extra iterations of the branch"),
    C(f"{b}_mean_base_energy", "float64", f"{b}: mean over the extra iterations of the "
      "mean base energy per iteration (empty without an extra iteration)"),
]

# ------------------------------------------------------------ tables

TABLES = {}

TABLES["instances"] = [
    C("instance", "str", "instance ID (key)"),
    C("path", "str", "path of the instance file in the repository"),
    C("sha256", "str", "SHA-256 of the instance file (LF line endings)"),
    C("category", "str", "category (normal)"),
    C("provenance", "str", "origin (game = from the Flow Free app)"),
    C("header", "str", "header line of the instance file"),
    C("width", "int16", "width W"),
    C("height", "int16", "height H"),
    C("N", "int16", "cells W*H"),
    C("k", "int16", "colors"),
    C("L", "float64", "mean Manhattan distance of the terminal pairs"),
    C("color_density", "float64", "k / N"),
    C("free_cells", "int16", "cells without a terminal (N - 2k)"),
    C("stratum", "int8", "L stratum 0-3 (bounds 4.5, 6, 8)"),
    C("color_hex", "json", "display colors per color"),
    C("endpoints", "json", "terminals {color: [[x1, y1], [x2, y2]]}, x = column, y = row, "
      "(0, 0) top left"),
    C("reference_solution", "json", "unique solution as rows y with the color index per cell"),
    C("unique_solution", "bool", "the solution is unique (SAT check)"),
    C("uniqueness_witness_cell", "json", "cell at which a second solution differs (empty)"),
    C("uniqueness_check_wall_s", "float64", "duration of the uniqueness check [s]"),
    C("sat_feasible", "bool", "SAT: feasible"),
    C("sat_wall_s", "float64", "SAT: run time [s]"),
    C("sat_cegar_iterations", "int32", "SAT: CEGAR iterations"),
    C("sat_restarts", "int64", "SAT: restarts"),
    C("sat_conflicts", "int64", "SAT: conflicts"),
    C("sat_decisions", "int64", "SAT: decisions"),
    C("sat_propagations", "int64", "SAT: propagations"),
    C("preprocessing_pairs_full", "int32", "preprocessing: (cell, color) pairs before (N*k)"),
    C("preprocessing_pairs_after_endpoint", "int32", "after the terminal filter"),
    C("preprocessing_pairs_after_manhattan", "int32", "after the Manhattan filter"),
    C("preprocessing_pairs_after_degree", "int32", "after the degree filter (used)"),
    C("preprocessing_time_endpoint_s", "float64", "duration of the terminal filter [s]"),
    C("preprocessing_time_manhattan_s", "float64", "duration of the Manhattan filter [s]"),
    C("preprocessing_time_degree_s", "float64", "duration of the degree filter [s]"),
    C("preprocessing_time_total_s", "float64", "total duration of the preprocessing [s]"),
    C("preprocessing_reduction_pct", "float64", "reduction of the (cell, color) pairs by the "
      "Manhattan and degree filters, relative to the state after the terminal filter [%]"),
    C("validation_problems", "json", "problems of the instance validation (empty)"),
    C("dataset_job_wall_s", "float64", "duration of the manifest creation for this instance [s]"),
    C("duplicates_other_categories", "json", "duplicates in other categories"),
    C("instance_source", "str", "content of the instance file (Python, LF)"),
]

TABLES["instance_arm"] = ARM_KEY + SOLVER_ENC + [
    C("A", "float64", "QUBO parameter A (constraint weight)"),
    C("B", "float64", "QUBO parameter B"),
    C("M", "float64", "QUBO parameter M (Rosenberg; edge: 0)"),
    C("cs_prefactor", "float64", "QA: prefactor of the chain strength (uniform_torque_compensation)"),
    C("cycle_penalty_P", "float64", "weight P of a cycle term (= A, cascade M_ros = 2P)"),
    C("E_min", "float64", "energy of the solution = ground-state energy of the base QUBO"),
] + QUBO_SIZE("qubo_before", "base QUBO without preprocessing") \
  + QUBO_SIZE("qubo_after", "base QUBO after preprocessing (sampled)") + [
    C("qubo_variable_reduction_pct", "float64", "variable reduction by the preprocessing [%]"),
    C("bqm_sha256", "str", "hash of the sampled base BQM (checked before every sampling call)"),
    C("preflight_check3_reference_energy", "float64", "preflight: energy of the reference solution"),
    C("preflight_check5_round_trip", "bool", "preflight: board -> bits -> board identical"),
    C("census_valid", "int32", "ground-state census: valid states at E_min"),
    C("census_cyclic", "int32", "census: cyclic states at E_min"),
    C("census_relaxed", "int32", "census: relaxed states at E_min"),
    C("census_other", "int32", "census: other states at E_min"),
    C("census_cap_hit", "bool", "census: upper limit reached"),
    C("census_wall_s", "float64", "census: duration [s]"),
    C("n_logical", "int32", "variable IDs < n_logical are logical, >= n_logical auxiliary"),
    C("solution_variables", "list_int32", "variables of the base QUBO (ascending), order of "
      "the bits in solution_packed"),
    C("solution_packed", "binary", "solution as a bitstring over solution_variables, "
      "np.packbits (big-endian), incl. exact auxiliary variables"),
    C("embeddable", "bool", "QA: embedding found (SA: empty)"),
    C("embedding_seed", "int16", "QA: seed of the chosen base embedding"),
    C("embedding_sha256", "str", "QA: hash of the base embedding (embeddings.embedding_sha256)"),
    C("embedding_physical_qubits", "int32", "QA: physical qubits of the base embedding"),
    C("embedding_max_chain_length", "int16", "QA: longest chain"),
    C("embedding_mean_chain_length", "float64", "QA: mean chain length"),
    C("embedding_median_chain_length", "float64", "QA: median chain length"),
    C("embedding_std_chain_length", "float64", "QA: standard deviation of the chain length"),
    C("n_runs", "int16", "main run: valid runs (without error)"),
    C("n_solved", "int16", "main run: solved runs"),
    C("success_rate", "float64", "main run: n_solved / n_runs (not embeddable: 0)"),
    C("p_gs", "float64", "main run: fraction of reads at E_min, pooled over all runs"),
    C("t_read_s", "float64", "main run: time per read [s] (QA: QPU access time/reads, "
      "SA: CPU time/reads), mean over runs"),
    C("tts99_s", "float64", "main run: TTS99 = t_read * ln(0.01)/ln(1 - p_gs) [s]; "
      "p_gs = 0 -> inf"),
    C("tts99_wall_s", "float64", "main run: TTS99 with wall time per read [s]"),
    C("arpd_best_pct", "float64", "main run: mean over runs of (E_best - E_min)/|E_min|*100"),
    C("chain_break_fraction_mean", "float64", "main run QA: mean chain break fraction"),
    C("qpu_access_time_us_total", "int64", "main run QA: QPU time of all runs [µs]"),
]

TABLES["runs"] = UIDS_RUN + RUN_KEY + SOLVER_ENC + [
    C("seed", "int32", "SA: seed of iteration 1 (42 + run_index); QA: empty"),
    C("E_min", "float64", "energy of the solution"),
    C("eps", "float64", "tolerance for E <= E_min"),
    C("host", "str", "machine"),
    C("slurm_job_id", "str", "Slurm job"),
    C("timestamp_start", "str", "start (UTC, ISO 8601)"),
    C("timestamp_end", "str", "end (UTC)"),
    C("status", "str", "solved, no_ground_state, not_embeddable, ... (run semantics of the main run)"),
    C("success", "bool", "valid read at E_min found"),
    C("ground_state_reached", "bool", "a read at E_min"),
    C("cegar_iterations_used", "int16", "iterations of the main run (always 1: E_min CEGAR never "
      "triggered; not embeddable: empty)"),
    C("cycle_terms_added", "int16", "cycle terms in the main run (always 0; not embeddable: empty)"),
    C("best_board", "json", "best board (rows y, -1 = multi-colored, null = no color)"),
    C("best_board_violations", "json", "messages of the old verifier for the best board"),
    C("error", "json", "error (empty)"),
    C("n_iterations", "int16", "iterations with sampling (not_embeddable: 0)"),
    C("best_energy", "float64", "iteration 1: lowest energy"),
    C("best_read", "int32", "iteration 1: row of the read with the lowest energy (first)"),
] + NEW_VIOLATIONS("best_", "iteration 1, read with the lowest energy")

TABLES["cycle_runs"] = UIDS_RUN + RUN_KEY + [CYCLE_RUN] + CYCLE_META + SOLVER_ENC + [
    C("E_min", "float64", "energy of the solution"),
    C("eps", "float64", "tolerance for E <= E_min"),
    C("max_iter", "int16", "maximum iterations per run (incl. iteration 1)"),
    C("base_run", "str", "run directory of the main run (cluster path)"),
    C("base_status", "str", "status in the main run (always no_ground_state)"),
    C("host", "str", "machine"),
    C("slurm_job_id", "str", "Slurm job"),
    C("timestamp_start", "str", "start (UTC)"),
    C("timestamp_end", "str", "end (UTC)"),
    C("status", "str", "no_trigger (no genuine cycle in iteration 1) or done"),
    C("extra_iterations", "int16", "extra iterations (shared by both branches)"),
    C("error", "json", "error (empty)"),
    C("trigger_triggered", "bool", "iteration 1 had genuine cycles in the lowest-energy reads"),
    C("trigger_base_raw_file", "str", "raw file of iteration 1 (relative to the main run)"),
] + LOWEST("trigger_", "trigger (iteration 1)") + [
    C("trigger_cycles", "json", "cycles of the trigger (color, length r, cells, edges, var_ids)"),
] + BRANCH("cegar") + BRANCH("control")

TABLES["iterations"] = UID_ITER + UIDS_RUN + ITER_KEY + CYCLE_META + SOLVER_ENC + [
    C("seed", "int32", "SA: seed 42 + r + 1000(it - 1), the same in both branches; QA: empty"),
    C("num_reads_requested", "int32", "requested reads"),
    C("num_reads", "int32", "received reads"),
    C("n_rows", "int32", "rows of the raw file (= rows in reads)"),
    C("n_variables", "int32", "variables in the sampled QUBO"),
    C("num_sweeps", "int32", "SA: sweeps per read"),
    C("beta_range", "list_float64", "SA: [beta_hot, beta_cold] of the run (from the raw file)"),
    C("beta_schedule_type", "str", "SA: temperature schedule (geometric)"),
    C("cpu_time_s", "float64", "SA: CPU time of the call [s]"),
    C("wall_time_s", "float64", "wall time of the call [s]"),
    C("chain_strength", "float64", "QA: chain strength"),
    C("chain_strength_prefactor", "float64", "QA: prefactor of the chain strength"),
    C("chain_break_fraction_mean", "float64", "QA: mean chain break fraction of the reads"),
    C("chain_break_fraction_max", "float64", "QA: largest chain break fraction"),
    C("embedding_sha256", "str", "QA: hash of the embedding used (embeddings)"),
    C("embedding_max_chain", "int16", "QA: longest chain"),
    C("embedding_physical_qubits", "int32", "QA: physical qubits"),
    C("embedding_file", "str", "QA extra iteration: embedding file of the run (relative)"),
    C("reembedding_warm_start", "bool", "QA extra iteration: warm start from the previous embedding"),
    C("reembedding_wall_s", "float64", "duration of the re-embedding [s]"),
    C("reembedding_success", "bool", "re-embedding successful"),
    C("reembedding_physical_qubits", "int32", "qubits after re-embedding"),
    C("reembedding_max_chain_length", "int16", "longest chain after re-embedding"),
    C("reembedding_mean_chain_length", "float64", "mean chain length"),
    C("reembedding_median_chain_length", "float64", "median chain length"),
    C("reembedding_std_chain_length", "float64", "standard deviation of the chain length"),
    C("reembedding_chain_length_histogram", "json", "histogram {length: count}"),
    C("timing_qpu_sampling_time", "float64", "QA: QPU sampling time [µs]"),
    C("timing_qpu_anneal_time_per_sample", "float64", "QA: annealing time per sample [µs]"),
    C("timing_qpu_readout_time_per_sample", "float64", "QA: readout per sample [µs]"),
    C("timing_qpu_access_time", "float64", "QA: QPU access time [µs]"),
    C("timing_qpu_access_overhead_time", "float64", "QA: access overhead [µs]"),
    C("timing_qpu_programming_time", "float64", "QA: programming time [µs]"),
    C("timing_qpu_delay_time_per_sample", "float64", "QA: delay per sample [µs]"),
    C("timing_post_processing_overhead_time", "float64", "QA: post-processing overhead [µs]"),
    C("timing_total_post_processing_time", "float64", "QA: total post-processing [µs]"),
    C("qpu_access_time_us", "int64", "QA: QPU access time (charged) [µs]"),
    C("network_overhead_s", "float64", "QA: wall time minus QPU time [s]"),
    C("solver_id", "str", "QA: QPU (Advantage2_system1)"),
    C("graph_id", "str", "QA: hardware graph"),
    C("solver_properties_sha256", "str", "QA: hash of the solver properties"),
    C("problem_id", "str", "QA: D-Wave problem ID"),
    C("attempts", "int16", "QA: attempts until the answer"),
    C("sampler_timing", "json", "SA: times from the raw file (preprocessing/sampling/"
      "postprocessing in ns)"),
    C("energies_min", "float64", "energy on the sampled QUBO: minimum over all reads"),
    C("energies_mean", "float64", "mean"),
    C("energies_median", "float64", "median"),
    C("energies_max", "float64", "maximum"),
    C("energies_std", "float64", "standard deviation"),
    C("base_energy_min", "float64", "energy on the base QUBO (without cycle terms): minimum"),
    C("base_energy_mean", "float64", "energy on the base QUBO: mean over all reads"),
    C("E_best", "float64", "lowest energy (sampled QUBO)"),
    C("n_reads_at_E_min", "int32", "reads at E_min"),
    C("p_gs", "float64", "n_reads_at_E_min / num_reads"),
    C("solved", "bool", "at least one valid read at E_min"),
    C("n_distinct_ground_states", "int32", "distinct reads at E_min"),
    C("n_valid_ground_states", "int32", "of these, valid (old verifier)"),
    C("n_cyclic_ground_states", "int32", "of these, cyclic"),
    C("n_relaxed_ground_states", "int32", "of these, relaxed"),
    C("reads_at_E_min_by_class_valid", "int32", "reads at E_min: valid"),
    C("reads_at_E_min_by_class_cyclic", "int32", "reads at E_min: cyclic"),
    C("reads_at_E_min_by_class_relaxed", "int32", "reads at E_min: relaxed"),
    C("relaxation_violation_at_ground_state", "int32", "reads at E_min with a degree violation"),
    C("ground_state_reads", "json", "reads at E_min (up to 50): frequency, class, cycles"),
    C("best_read_valid", "bool", "old verifier: read with the lowest energy is valid"),
    C("best_read_violations_coverage", "int16", "old verifier, best read: coverage messages"),
    C("best_read_violations_endpoint", "int16", "old verifier: terminal messages (always 0)"),
    C("best_read_violations_degree", "int16", "old verifier: degree messages"),
    C("best_read_violations_cycle", "int16", "old verifier: 'cycle/disconnect' (also counts "
      "fragments, NOT genuine cycles)"),
    C("best_read_violations_other", "int16", "old verifier: other messages"),
] + LOWEST("", "extra iteration, lowest-energy reads (sampled QUBO)") \
  + QUBO_SIZE("qubo_size", "sampled QUBO of this iteration") + [
    C("cycles_found", "json", "main run: cycles in the reads at E_min (always empty)"),
    C("cycles_added", "json", "cegar: cycles newly penalized after this iteration"),
    C("status_after", "str", "status of the branch after this iteration (empty = continue)"),
    C("stage_timings_build_s", "float64", "duration of the QUBO construction [s]"),
    C("stage_timings_sample_s", "float64", "duration of the sampling incl. unembedding [s]"),
    C("stage_timings_unembed_s", "float64", "duration of the unembedding [s] (included in sample_s)"),
    C("stage_timings_decode_s", "float64", "duration of the decoding [s]"),
    C("stage_timings_verify_s", "float64", "duration of the verifier [s]"),
    C("stage_timings_find_cycles_s", "float64", "duration of the cycle search [s]"),
    C("stage_timings_lowest_energy_cycles_s", "float64", "duration of the cycle search at the "
      "lowest energy [s]"),
    C("raw_file", "str", "raw file (relative to results/)"),
    C("best_energy", "float64", "lowest energy (sampled QUBO)"),
    C("best_read", "int32", "row of the first read with the lowest energy"),
] + NEW_VIOLATIONS("best_", "read with the lowest energy (sampled QUBO)")

TABLES["cycle_instance_arm"] = ARM_KEY + [CYCLE_RUN] + CYCLE_META + SOLVER_ENC + [
    C("n_base_failed", "int16", "failed base runs (no_ground_state) in the run"),
    C("n_no_trigger", "int16", "of these, without a genuine cycle in iteration 1"),
    C("n_triggered", "int16", "of these, with a trigger (population of the comparisons)"),
    C("n_cegar_solved", "int16", "solved by CEGAR"),
    C("n_control_solved", "int16", "solved by the control"),
    C("n_both_solved", "int16", "solved by both"),
    C("n_only_cegar", "int16", "solved only by CEGAR"),
    C("n_only_control", "int16", "solved only by the control"),
    C("n_neither", "int16", "solved by neither"),
    C("n_cegar_no_cycle", "int16", "CEGAR status no_cycle"),
    C("n_cegar_no_new_cycle", "int16", "CEGAR status no_new_cycle"),
    C("n_cegar_exhausted", "int16", "CEGAR status exhausted"),
    C("n_cegar_reembed_failed", "int16", "CEGAR status reembed_failed"),
    C("mean_extra_iterations", "float64", "mean extra iterations"),
    C("mean_cycle_terms", "float64", "mean cycle terms at the end (cegar)"),
    C("success_cegar", "float64", "n_cegar_solved / n_triggered"),
    C("success_control", "float64", "n_control_solved / n_triggered"),
    C("arpd_best_cegar_pct", "float64", "mean over runs: ARPD of cegar_best_base_energy [%]"),
    C("arpd_best_control_pct", "float64", "the same for the control [%]"),
    C("arpd_mean_cegar_pct", "float64", "mean over runs with an extra iteration: ARPD of "
      "cegar_mean_base_energy [%]"),
    C("arpd_mean_control_pct", "float64", "the same for the control [%]"),
    C("t_run_cegar_s", "float64", "mean computing time of the extra iterations per run up to "
      "and including the branch's own first solution, unsolved: all (SA CPU, QA QPU) [s]"),
    C("t_run_control_s", "float64", "the same for the control [s]"),
    C("tts99_cegar_s", "float64", "t_run * ln(0.01)/ln(1 - success); success = 0 -> inf [s]"),
    C("tts99_control_s", "float64", "the same for the control [s]"),
]

TABLES["reads"] = UID_ITER + ITER_KEY + [
    C("read", "int32", "row in the raw file (0-based); every row = one read"),
    C("energy", "float64", "energy on the sampled QUBO (cegar: with cycle terms)"),
    C("base_energy", "float64", "energy on the base QUBO (comparable across all branches)"),
    C("num_occurrences", "int32", "frequency of the row (SA and QA: 1)"),
    C("chain_break_fraction", "float32", "QA: fraction of broken chains; SA: empty"),
] + NEW_VIOLATIONS("", "read")

TABLES["reads_samples"] = UID_ITER + ITER_KEY + [
    C("read", "int32", "row in the raw file"),
    C("sample_packed", "binary", "bitstring of the read over sample_variables.variables, "
      "np.packbits (big-endian)"),
]

TABLES["sample_variables"] = UID_ITER + ITER_KEY + [
    C("n_variables", "int32", "variables"),
    C("variables", "list_int32", "variable IDs in the order of the bits in sample_packed"),
]

TABLES["embeddings"] = [
    C("embedding_sha256", "str", "hash over sorted (variable, sorted qubits) (key)"),
    C("instance", "str", "instance"),
    C("encoding", "str", "cell or edge"),
    C("origin", "str", "base (main run, chosen embedding) or reembedding (cycle run)"),
    C("seed", "int16", "base: seed of the chosen embedding"),
    C("first_file", "str", "reembedding: first file with this embedding (relative to results/)"),
    C("n_uses", "int32", "iterations that use this embedding"),
    C("n_logical_variables", "int32", "embedded variables"),
    C("physical_qubits", "int32", "physical qubits"),
    C("max_chain_length", "int16", "longest chain"),
    C("chains", "json", "{variable: [qubits]}"),
    C("per_seed", "json", "base: statistics of all 5 embedding seeds"),
]

KEYS = {
    "instances": ["instance"],
    "instance_arm": ["instance", "arm", "annealing_time_us"],
    "runs": ["instance", "arm", "annealing_time_us", "run_index"],
    "cycle_runs": ["instance", "arm", "annealing_time_us", "run_index", "cycle_run"],
    "iterations": ["instance", "arm", "annealing_time_us", "run_index", "cycle_run", "branch", "it"],
    "cycle_instance_arm": ["instance", "arm", "annealing_time_us", "cycle_run"],
    "reads": ["iteration_uid", "read"],
    "reads_samples": ["iteration_uid", "read"],
    "sample_variables": ["iteration_uid"],
    "embeddings": ["embedding_sha256"],
}
# small tables also as CSV
CSV_TABLES = ("instances", "instance_arm", "runs", "cycle_runs", "iterations",
              "cycle_instance_arm", "embeddings")


def columns(table):
    return [c[0] for c in TABLES[table]]


def arrow_schema(table):
    return pa.schema([(n, PA_TYPES[t]) for n, t, _ in TABLES[table]])


for _t, _cols in TABLES.items():
    _names = [c[0] for c in _cols]
    assert len(_names) == len(set(_names)), (_t, [n for n in _names if _names.count(n) > 1])

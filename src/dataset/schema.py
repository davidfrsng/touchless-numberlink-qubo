"""Alle Tabellen des Datensatzes: Spalten, Typen, Beschreibungen.

Das Schema ist verbindlich: build.py schreibt genau diese Spalten in dieser
Reihenfolge, und jedes Feld eines Records, das hier fehlt, bricht den Build
ab (records.UnknownField). So geht beim Flatten nichts stillschweigend
verloren. Aus dem Schema entsteht auch das Datenverzeichnis im README.

Typen: str, bool, int8, int16, int32, int64, float32, float64,
       json (Text mit JSON), binary, list_int16, list_int32, list_float64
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


# ------------------------------------------------------------ Bausteine

ARM_KEY = [
    C("instance", "str", "Instanz-ID, z. B. 7x7_normal_v1 (Datei data/7x7/normal/v1.py)"),
    C("arm", "str", "sa_cell, sa_edge, qa_cell oder qa_edge (Solver x Encoding)"),
    C("annealing_time_us", "int32", "QA: Annealing-Zeit in µs (20, 50, 100, 200, 400); SA: leer"),
]
RUN_KEY = ARM_KEY + [
    C("run_index", "int16", "Run-Nummer 0-9 innerhalb von (Instanz, Arm, Zeit)"),
]
CYCLE_RUN = C("cycle_run", "str", "Zyklus-Lauf (Run-ID von cycle_static_local, z. B. "
              "2026-10-19_15-19-14) oder 'base' fuer den Hauptlauf (final_experiment)")
ITER_KEY = RUN_KEY + [
    CYCLE_RUN,
    C("branch", "str", "base (Iteration 1 aus dem Hauptlauf), cegar oder control"),
    C("it", "int16", "Iteration; 1 = Basis-Iteration des Hauptlaufs, 2-10 = Zusatz-"
      "iterationen des Zyklus-Laufs"),
]
SOLVER_ENC = [
    C("solver", "str", "SA oder QA"),
    C("encoding", "str", "cell oder edge"),
]
UIDS_RUN = [C("run_uid", "int32", "Ganzzahliger Schluessel des Basis-Runs (runs.run_uid); "
              "fuer Joins ohne leere annealing_time_us")]
UID_ITER = [C("iteration_uid", "int32", "Ganzzahliger Schluessel der Iteration "
              "(iterations.iteration_uid)")]
CYCLE_META = [
    C("sa_temperature", "str", "Nur SA in Zyklus-Laeufen: 'auto' = beta_range aus dem jeweils "
      "gesampelten (CEGAR-)QUBO, 'base' = in beiden Zweigen fest der Standard-beta_range "
      "des Basis-QUBOs; Hauptlauf: 'base' (identisch); QA: leer"),
    C("primary", "bool", "True, wenn dieser Zyklus-Lauf fuer den Arm der gueltige ist "
      "(QA: 2026-10-19_15-19-14, SA: die Laeufe mit fester Temperatur); Hauptlauf: True"),
]
QUBO_SIZE = lambda pre, what: [  # noqa: E731
    C(f"{pre}_variables", "int32", f"{what}: Variablen gesamt"),
    C(f"{pre}_logical", "int32", f"{what}: logische Variablen (x_v,c bzw. e_uv,c)"),
    C(f"{pre}_aux", "int32", f"{what}: Hilfsvariablen (Rosenberg, Zyklus-Kaskaden)"),
    C(f"{pre}_quadratic_terms", "int32", f"{what}: quadratische Terme"),
    C(f"{pre}_density", "float64", f"{what}: Dichte = Terme / (n(n-1)/2)"),
    C(f"{pre}_coef_min_abs", "float64", f"{what}: kleinster Betrag eines Koeffizienten != 0"),
    C(f"{pre}_coef_max_abs", "float64", f"{what}: groesster Betrag eines Koeffizienten"),
]
NEW_VIOLATIONS = lambda pre, what: [  # noqa: E731
    C(f"{pre}class", "str", f"{what}: solution (Spielfeld gueltig), cycle (mind. ein echter "
      "Zyklus) oder invalid; siehe Verletzungs-Definitionen im README"),
    C(f"{pre}coverage", "int16", f"{what}: freie Zellen ohne Farbe + mit mehreren Farben"),
    C(f"{pre}coverage_empty", "int16", f"{what}: freie Zellen ohne Farbe"),
    C(f"{pre}coverage_multi", "int16", f"{what}: freie Zellen mit mehreren Farben"),
    C(f"{pre}degree", "int16", f"{what}: (Zelle, Farbe)-Paare mit falscher Zahl gleichfarbiger "
      "Nachbarn (Endpunkt 1, sonst 2)"),
    C(f"{pre}n_cycles", "int16", f"{what}: echte Zyklen (geschlossene Ringe ohne Endpunkt)"),
    C(f"{pre}cycle_lengths", "list_int16", f"{what}: Laenge jedes echten Zyklus (Zellen)"),
    C(f"{pre}disconnected_cells", "int16", f"{what}: freie (Zelle, Farbe)-Paare in Komponenten "
      "ohne beide Endpunkte, die kein echter Zyklus sind (Bruchstuecke)"),
    C(f"{pre}correct_cells", "int16", f"{what}: freie Zellen mit genau der Farbe der Loesung"),
    C(f"{pre}hamming", "int32", f"{what}: logische Variablen, die von der Loesung abweichen"),
    C(f"{pre}edge_degree", "int16", f"{what}: nur edge: (Zelle, Farbe)-Paare mit falscher Zahl "
      "aktiver Kanten (Endpunkt 1, sonst 2)"),
    C(f"{pre}edge_cycles", "int16", f"{what}: nur edge: echte Zyklen auf den aktiven Kanten "
      "(find_genuine_cycles, wie der CEGAR-Ausloeser)"),
]
LOWEST = lambda pre, what: [  # noqa: E731
    C(f"{pre}lowest_energy_reads_E_lowest", "float64", f"{what}: niedrigste Energie"),
    C(f"{pre}lowest_energy_reads_n_distinct_reads", "int32",
      f"{what}: verschiedene Reads (logische Variablen) bei der niedrigsten Energie"),
    C(f"{pre}lowest_energy_reads_n_distinct_with_cycle", "int32",
      f"{what}: davon mit mindestens einem echten Zyklus (Encoding-Sicht wie CEGAR)"),
    C(f"{pre}lowest_energy_reads_n_reads", "int32", f"{what}: Reads bei der niedrigsten Energie"),
    C(f"{pre}lowest_energy_reads_n_reads_with_cycle", "int32", f"{what}: davon mit Zyklus"),
    C(f"{pre}lowest_energy_reads_n_cycles", "int32",
      f"{what}: verschiedene echte Zyklen in diesen Reads (dedupliziert)"),
]
BRANCH = lambda b: [  # noqa: E731
    C(f"{b}_status", "str", f"{b}: Endstatus des Zweigs "
      "(cegar: solved, no_cycle, no_new_cycle, exhausted, reembed_failed; control: solved, unsolved)"),
    C(f"{b}_success", "bool", f"{b}: Zweig hat einen gueltigen Read bei E_min gefunden"),
    C(f"{b}_iterations_used", "int16", f"{b}: Zusatziterationen des Zweigs"),
    C(f"{b}_best_board", "json", f"{b}: bestes Board des Zweigs (Zeilen y, -1 = mehrfarbig, "
      "null = ohne Farbe)"),
    C(f"{b}_best_board_violations", "json", f"{b}: Meldungen des alten Verifiers zum besten Board"),
] + ([
    C(f"{b}_cycle_terms_total", "int16", f"{b}: Zyklus-Terme im QUBO am Ende"),
] + QUBO_SIZE(f"{b}_qubo_size_final", f"{b}: QUBO am Ende") + [
    C(f"{b}_events", "json", f"{b}: Ereignisse (z. B. fehlgeschlagenes Re-Embedding)"),
] if b == "cegar" else []) + [
    C(f"{b}_solved_it", "int16", f"{b}: Iteration der Loesung (leer = ungeloest)"),
    C(f"{b}_qpu_access_time_us_total", "int64", f"{b}: QPU-Zeit der Zusatziterationen [µs]"),
    C(f"{b}_cpu_time_s_total", "float64", f"{b}: SA-CPU-Zeit der Zusatziterationen [s]"),
    C(f"{b}_wall_time_s_total", "float64", f"{b}: Wall-Zeit der Zusatziterationen [s]"),
    C(f"{b}_best_base_energy", "float64", f"{b}: niedrigste Energie auf dem Basis-QUBO ueber "
      "Iteration 1 und alle Zusatziterationen des Zweigs"),
    C(f"{b}_mean_base_energy", "float64", f"{b}: Mittel ueber die Zusatziterationen der "
      "mittleren Basis-Energie je Iteration (leer ohne Zusatziteration)"),
]

# ------------------------------------------------------------ Tabellen

TABLES = {}

TABLES["instances"] = [
    C("instance", "str", "Instanz-ID (Schluessel)"),
    C("path", "str", "Pfad der Instanzdatei im Repo"),
    C("sha256", "str", "SHA-256 der Instanzdatei (LF-Zeilenenden)"),
    C("category", "str", "Kategorie (normal)"),
    C("provenance", "str", "Herkunft (game = aus der Flow-Free-App)"),
    C("header", "str", "Kopfzeile der Instanzdatei"),
    C("width", "int16", "Breite W"),
    C("height", "int16", "Hoehe H"),
    C("N", "int16", "Zellen W*H"),
    C("k", "int16", "Farben"),
    C("L", "float64", "mittlere Manhattan-Distanz der Endpunktpaare"),
    C("color_density", "float64", "k / N"),
    C("free_cells", "int16", "Zellen ohne Endpunkt (N - 2k)"),
    C("stratum", "int8", "L-Stratum 0-3 (Grenzen 4.5, 6, 8)"),
    C("color_hex", "json", "Anzeigefarben je Farbe"),
    C("endpoints", "json", "Endpunkte {farbe: [[x1, y1], [x2, y2]]}, x = Spalte, y = Zeile, "
      "(0, 0) oben links"),
    C("reference_solution", "json", "eindeutige Loesung als Zeilen y mit Farbindex je Zelle"),
    C("unique_solution", "bool", "Loesung ist eindeutig (SAT-Pruefung)"),
    C("uniqueness_witness_cell", "json", "Zelle, an der eine zweite Loesung abweicht (leer)"),
    C("uniqueness_check_wall_s", "float64", "Dauer der Eindeutigkeitspruefung [s]"),
    C("sat_feasible", "bool", "SAT: loesbar"),
    C("sat_wall_s", "float64", "SAT: Laufzeit [s]"),
    C("sat_cegar_iterations", "int32", "SAT: CEGAR-Iterationen"),
    C("sat_restarts", "int64", "SAT: Restarts"),
    C("sat_conflicts", "int64", "SAT: Konflikte"),
    C("sat_decisions", "int64", "SAT: Entscheidungen"),
    C("sat_propagations", "int64", "SAT: Propagationen"),
    C("preprocessing_pairs_full", "int32", "Preprocessing: (Zelle, Farbe)-Paare vorher (N*k)"),
    C("preprocessing_pairs_after_endpoint", "int32", "nach dem Endpunkt-Filter"),
    C("preprocessing_pairs_after_manhattan", "int32", "nach dem Manhattan-Filter"),
    C("preprocessing_pairs_after_degree", "int32", "nach dem Grad-Filter (verwendet)"),
    C("preprocessing_time_endpoint_s", "float64", "Dauer Endpunkt-Filter [s]"),
    C("preprocessing_time_manhattan_s", "float64", "Dauer Manhattan-Filter [s]"),
    C("preprocessing_time_degree_s", "float64", "Dauer Grad-Filter [s]"),
    C("preprocessing_time_total_s", "float64", "Dauer Preprocessing gesamt [s]"),
    C("preprocessing_reduction_pct", "float64", "Reduktion der (Zelle, Farbe)-Paare durch Manhattan- "
      "und Grad-Filter, relativ zum Stand nach dem Endpunkt-Filter [%]"),
    C("validation_problems", "json", "Probleme der Instanzvalidierung (leer)"),
    C("dataset_job_wall_s", "float64", "Dauer der Manifest-Erstellung fuer diese Instanz [s]"),
    C("duplicates_other_categories", "json", "Duplikate in anderen Kategorien"),
    C("instance_source", "str", "Inhalt der Instanzdatei (Python, LF)"),
]

TABLES["instance_arm"] = ARM_KEY + SOLVER_ENC + [
    C("A", "float64", "QUBO-Parameter A (Constraint-Gewicht)"),
    C("B", "float64", "QUBO-Parameter B"),
    C("M", "float64", "QUBO-Parameter M (Rosenberg; edge: 0)"),
    C("cs_prefactor", "float64", "QA: Vorfaktor der Chain-Strength (uniform_torque_compensation)"),
    C("cycle_penalty_P", "float64", "Gewicht P eines Zyklus-Terms (= A, Kaskade M_ros = 2P)"),
    C("E_min", "float64", "Energie der Loesung = Grundzustandsenergie des Basis-QUBOs"),
] + QUBO_SIZE("qubo_before", "Basis-QUBO ohne Preprocessing") \
  + QUBO_SIZE("qubo_after", "Basis-QUBO nach Preprocessing (gesampelt)") + [
    C("qubo_variable_reduction_pct", "float64", "Variablen-Reduktion durch Preprocessing [%]"),
    C("bqm_sha256", "str", "Hash des gesampelten Basis-BQM (vor jedem Sampling geprueft)"),
    C("preflight_check3_reference_energy", "float64", "Preflight: Energie der Referenzloesung"),
    C("preflight_check5_round_trip", "bool", "Preflight: Board -> Bits -> Board identisch"),
    C("census_valid", "int32", "Grundzustands-Zensus: gueltige Zustaende bei E_min"),
    C("census_cyclic", "int32", "Zensus: zyklische Zustaende bei E_min"),
    C("census_relaxed", "int32", "Zensus: relaxierte Zustaende bei E_min"),
    C("census_other", "int32", "Zensus: sonstige Zustaende bei E_min"),
    C("census_cap_hit", "bool", "Zensus: Obergrenze erreicht"),
    C("census_wall_s", "float64", "Zensus: Dauer [s]"),
    C("n_logical", "int32", "Variablen-IDs < n_logical sind logisch, >= n_logical Hilfsvariablen"),
    C("solution_variables", "list_int32", "Variablen des Basis-QUBOs (aufsteigend), Reihenfolge "
      "der Bits in solution_packed"),
    C("solution_packed", "binary", "Loesung als Bitstring ueber solution_variables, "
      "np.packbits (big-endian), inkl. exakter Hilfsvariablen"),
    C("embeddable", "bool", "QA: Embedding gefunden (SA: leer)"),
    C("embedding_seed", "int16", "QA: Seed des gewaehlten Basis-Embeddings"),
    C("embedding_sha256", "str", "QA: Hash des Basis-Embeddings (embeddings.embedding_sha256)"),
    C("embedding_physical_qubits", "int32", "QA: physikalische Qubits des Basis-Embeddings"),
    C("embedding_max_chain_length", "int16", "QA: laengste Chain"),
    C("embedding_mean_chain_length", "float64", "QA: mittlere Chain-Laenge"),
    C("embedding_median_chain_length", "float64", "QA: Median der Chain-Laenge"),
    C("embedding_std_chain_length", "float64", "QA: Standardabweichung der Chain-Laenge"),
    C("n_runs", "int16", "Hauptlauf: gueltige Runs (ohne error)"),
    C("n_solved", "int16", "Hauptlauf: geloeste Runs"),
    C("success_rate", "float64", "Hauptlauf: n_solved / n_runs (nicht einbettbar: 0)"),
    C("p_gs", "float64", "Hauptlauf: Anteil der Reads bei E_min, gepoolt ueber alle Runs"),
    C("t_read_s", "float64", "Hauptlauf: Zeit pro Read [s] (QA: QPU-Access-Zeit/Reads, "
      "SA: CPU-Zeit/Reads), Mittel ueber Runs"),
    C("tts99_s", "float64", "Hauptlauf: TTS99 = t_read * ln(0.01)/ln(1 - p_gs) [s]; "
      "p_gs = 0 -> inf"),
    C("tts99_wall_s", "float64", "Hauptlauf: TTS99 mit Wall-Zeit pro Read [s]"),
    C("arpd_best_pct", "float64", "Hauptlauf: Mittel ueber Runs von (E_best - E_min)/|E_min|*100"),
    C("chain_break_fraction_mean", "float64", "Hauptlauf QA: mittlerer Chain-Break-Anteil"),
    C("qpu_access_time_us_total", "int64", "Hauptlauf QA: QPU-Zeit aller Runs [µs]"),
]

TABLES["runs"] = UIDS_RUN + RUN_KEY + SOLVER_ENC + [
    C("seed", "int32", "SA: Seed der Iteration 1 (42 + run_index); QA: leer"),
    C("E_min", "float64", "Energie der Loesung"),
    C("eps", "float64", "Toleranz fuer E <= E_min"),
    C("host", "str", "Rechner"),
    C("slurm_job_id", "str", "Slurm-Job"),
    C("timestamp_start", "str", "Start (UTC, ISO 8601)"),
    C("timestamp_end", "str", "Ende (UTC)"),
    C("status", "str", "solved, no_ground_state, not_embeddable, ... (Run-Semantik des Hauptlaufs)"),
    C("success", "bool", "gueltiger Read bei E_min gefunden"),
    C("ground_state_reached", "bool", "ein Read bei E_min"),
    C("cegar_iterations_used", "int16", "Iterationen des Hauptlaufs (immer 1: E_min-CEGAR griff nie; "
      "nicht einbettbar: leer)"),
    C("cycle_terms_added", "int16", "Zyklus-Terme im Hauptlauf (immer 0; nicht einbettbar: leer)"),
    C("best_board", "json", "bestes Board (Zeilen y, -1 = mehrfarbig, null = ohne Farbe)"),
    C("best_board_violations", "json", "Meldungen des alten Verifiers zum besten Board"),
    C("error", "json", "Fehler (leer)"),
    C("n_iterations", "int16", "Iterationen mit Sampling (not_embeddable: 0)"),
    C("best_energy", "float64", "Iteration 1: niedrigste Energie"),
    C("best_read", "int32", "Iteration 1: Zeile des Reads mit der niedrigsten Energie (erste)"),
] + NEW_VIOLATIONS("best_", "Iteration 1, Read mit der niedrigsten Energie")

TABLES["cycle_runs"] = UIDS_RUN + RUN_KEY + [CYCLE_RUN] + CYCLE_META + SOLVER_ENC + [
    C("E_min", "float64", "Energie der Loesung"),
    C("eps", "float64", "Toleranz fuer E <= E_min"),
    C("max_iter", "int16", "hoechstens Iterationen pro Run (inkl. Iteration 1)"),
    C("base_run", "str", "Run-Verzeichnis des Hauptlaufs (Cluster-Pfad)"),
    C("base_status", "str", "Status im Hauptlauf (immer no_ground_state)"),
    C("host", "str", "Rechner"),
    C("slurm_job_id", "str", "Slurm-Job"),
    C("timestamp_start", "str", "Start (UTC)"),
    C("timestamp_end", "str", "Ende (UTC)"),
    C("status", "str", "no_trigger (kein echter Zyklus in Iteration 1) oder done"),
    C("extra_iterations", "int16", "Zusatziterationen (gemeinsam fuer beide Zweige)"),
    C("error", "json", "Fehler (leer)"),
    C("trigger_triggered", "bool", "Iteration 1 hatte echte Zyklen in den Reads niedrigster Energie"),
    C("trigger_base_raw_file", "str", "Rohdatei der Iteration 1 (relativ zum Hauptlauf)"),
] + LOWEST("trigger_", "Ausloeser (Iteration 1)") + [
    C("trigger_cycles", "json", "Zyklen des Ausloesers (Farbe, Laenge r, Zellen, Kanten, var_ids)"),
] + BRANCH("cegar") + BRANCH("control")

TABLES["iterations"] = UID_ITER + UIDS_RUN + ITER_KEY + CYCLE_META + SOLVER_ENC + [
    C("seed", "int32", "SA: Seed 42 + r + 1000(it - 1), in beiden Zweigen gleich; QA: leer"),
    C("num_reads_requested", "int32", "angeforderte Reads"),
    C("num_reads", "int32", "erhaltene Reads"),
    C("n_rows", "int32", "Zeilen der Rohdatei (= Zeilen in reads)"),
    C("n_variables", "int32", "Variablen im gesampelten QUBO"),
    C("num_sweeps", "int32", "SA: Sweeps pro Read"),
    C("beta_range", "list_float64", "SA: [beta_heiss, beta_kalt] des Laufs (aus der Rohdatei)"),
    C("beta_schedule_type", "str", "SA: Temperaturverlauf (geometric)"),
    C("cpu_time_s", "float64", "SA: CPU-Zeit des Aufrufs [s]"),
    C("wall_time_s", "float64", "Wall-Zeit des Aufrufs [s]"),
    C("chain_strength", "float64", "QA: Chain-Strength"),
    C("chain_strength_prefactor", "float64", "QA: Vorfaktor der Chain-Strength"),
    C("chain_break_fraction_mean", "float64", "QA: mittlerer Chain-Break-Anteil der Reads"),
    C("chain_break_fraction_max", "float64", "QA: groesster Chain-Break-Anteil"),
    C("embedding_sha256", "str", "QA: Hash des verwendeten Embeddings (embeddings)"),
    C("embedding_max_chain", "int16", "QA: laengste Chain"),
    C("embedding_physical_qubits", "int32", "QA: physikalische Qubits"),
    C("embedding_file", "str", "QA Zusatziteration: Embedding-Datei des Laufs (relativ)"),
    C("reembedding_warm_start", "bool", "QA Zusatziteration: Warmstart vom bisherigen Embedding"),
    C("reembedding_wall_s", "float64", "Dauer des Re-Embeddings [s]"),
    C("reembedding_success", "bool", "Re-Embedding erfolgreich"),
    C("reembedding_physical_qubits", "int32", "Qubits nach Re-Embedding"),
    C("reembedding_max_chain_length", "int16", "laengste Chain nach Re-Embedding"),
    C("reembedding_mean_chain_length", "float64", "mittlere Chain-Laenge"),
    C("reembedding_median_chain_length", "float64", "Median der Chain-Laenge"),
    C("reembedding_std_chain_length", "float64", "Standardabweichung der Chain-Laenge"),
    C("reembedding_chain_length_histogram", "json", "Histogramm {laenge: anzahl}"),
    C("timing_qpu_sampling_time", "float64", "QA: QPU-Sampling-Zeit [µs]"),
    C("timing_qpu_anneal_time_per_sample", "float64", "QA: Annealing-Zeit pro Sample [µs]"),
    C("timing_qpu_readout_time_per_sample", "float64", "QA: Readout pro Sample [µs]"),
    C("timing_qpu_access_time", "float64", "QA: QPU-Access-Zeit [µs]"),
    C("timing_qpu_access_overhead_time", "float64", "QA: Access-Overhead [µs]"),
    C("timing_qpu_programming_time", "float64", "QA: Programmierzeit [µs]"),
    C("timing_qpu_delay_time_per_sample", "float64", "QA: Delay pro Sample [µs]"),
    C("timing_post_processing_overhead_time", "float64", "QA: Post-Processing-Overhead [µs]"),
    C("timing_total_post_processing_time", "float64", "QA: Post-Processing gesamt [µs]"),
    C("qpu_access_time_us", "int64", "QA: QPU-Access-Zeit (gebucht) [µs]"),
    C("network_overhead_s", "float64", "QA: Wall-Zeit minus QPU-Zeit [s]"),
    C("solver_id", "str", "QA: QPU (Advantage2_system1)"),
    C("graph_id", "str", "QA: Hardware-Graph"),
    C("solver_properties_sha256", "str", "QA: Hash der Solver-Eigenschaften"),
    C("problem_id", "str", "QA: D-Wave-Problem-ID"),
    C("attempts", "int16", "QA: Versuche bis zur Antwort"),
    C("sampler_timing", "json", "SA: Zeiten aus der Rohdatei (preprocessing/sampling/"
      "postprocessing in ns)"),
    C("energies_min", "float64", "Energie auf dem gesampelten QUBO: Minimum ueber alle Reads"),
    C("energies_mean", "float64", "Mittelwert"),
    C("energies_median", "float64", "Median"),
    C("energies_max", "float64", "Maximum"),
    C("energies_std", "float64", "Standardabweichung"),
    C("base_energy_min", "float64", "Energie auf dem Basis-QUBO (ohne Zyklus-Terme): Minimum"),
    C("base_energy_mean", "float64", "Energie auf dem Basis-QUBO: Mittel ueber alle Reads"),
    C("E_best", "float64", "niedrigste Energie (gesampeltes QUBO)"),
    C("n_reads_at_E_min", "int32", "Reads bei E_min"),
    C("p_gs", "float64", "n_reads_at_E_min / num_reads"),
    C("solved", "bool", "mindestens ein gueltiger Read bei E_min"),
    C("n_distinct_ground_states", "int32", "verschiedene Reads bei E_min"),
    C("n_valid_ground_states", "int32", "davon gueltig (alter Verifier)"),
    C("n_cyclic_ground_states", "int32", "davon zyklisch"),
    C("n_relaxed_ground_states", "int32", "davon relaxiert"),
    C("reads_at_E_min_by_class_valid", "int32", "Reads bei E_min: gueltig"),
    C("reads_at_E_min_by_class_cyclic", "int32", "Reads bei E_min: zyklisch"),
    C("reads_at_E_min_by_class_relaxed", "int32", "Reads bei E_min: relaxiert"),
    C("relaxation_violation_at_ground_state", "int32", "Reads bei E_min mit Grad-Verletzung"),
    C("ground_state_reads", "json", "Reads bei E_min (bis 50): Haeufigkeit, Klasse, Zyklen"),
    C("best_read_valid", "bool", "alter Verifier: Read mit niedrigster Energie gueltig"),
    C("best_read_violations_coverage", "int16", "alter Verifier, bester Read: Coverage-Meldungen"),
    C("best_read_violations_endpoint", "int16", "alter Verifier: Endpunkt-Meldungen (immer 0)"),
    C("best_read_violations_degree", "int16", "alter Verifier: Grad-Meldungen"),
    C("best_read_violations_cycle", "int16", "alter Verifier: 'Zyklus/Disconnect' (zaehlt auch "
      "Bruchstuecke, NICHT echte Zyklen)"),
    C("best_read_violations_other", "int16", "alter Verifier: sonstige Meldungen"),
] + LOWEST("", "Zusatziteration, Reads niedrigster Energie (gesampeltes QUBO)") \
  + QUBO_SIZE("qubo_size", "gesampeltes QUBO dieser Iteration") + [
    C("cycles_found", "json", "Hauptlauf: Zyklen in den Reads bei E_min (immer leer)"),
    C("cycles_added", "json", "cegar: nach dieser Iteration neu bestrafte Zyklen"),
    C("status_after", "str", "Status des Zweigs nach dieser Iteration (leer = weiter)"),
    C("stage_timings_build_s", "float64", "Dauer QUBO-Aufbau [s]"),
    C("stage_timings_sample_s", "float64", "Dauer Sampling inkl. Unembedding [s]"),
    C("stage_timings_unembed_s", "float64", "Dauer Unembedding [s] (in sample_s enthalten)"),
    C("stage_timings_decode_s", "float64", "Dauer Dekodieren [s]"),
    C("stage_timings_verify_s", "float64", "Dauer Verifier [s]"),
    C("stage_timings_find_cycles_s", "float64", "Dauer Zyklensuche [s]"),
    C("stage_timings_lowest_energy_cycles_s", "float64", "Dauer Zyklensuche niedrigste Energie [s]"),
    C("raw_file", "str", "Rohdatei (relativ zu results/)"),
    C("best_energy", "float64", "niedrigste Energie (gesampeltes QUBO)"),
    C("best_read", "int32", "Zeile des ersten Reads mit der niedrigsten Energie"),
] + NEW_VIOLATIONS("best_", "Read mit der niedrigsten Energie (gesampeltes QUBO)")

TABLES["cycle_instance_arm"] = ARM_KEY + [CYCLE_RUN] + CYCLE_META + SOLVER_ENC + [
    C("n_base_failed", "int16", "gescheiterte Basis-Runs (no_ground_state) im Lauf"),
    C("n_no_trigger", "int16", "davon ohne echten Zyklus in Iteration 1"),
    C("n_triggered", "int16", "davon mit Ausloeser (Grundgesamtheit der Vergleiche)"),
    C("n_cegar_solved", "int16", "von CEGAR geloest"),
    C("n_control_solved", "int16", "von der Kontrolle geloest"),
    C("n_both_solved", "int16", "von beiden geloest"),
    C("n_only_cegar", "int16", "nur von CEGAR geloest"),
    C("n_only_control", "int16", "nur von der Kontrolle geloest"),
    C("n_neither", "int16", "von keinem geloest"),
    C("n_cegar_no_cycle", "int16", "CEGAR-Status no_cycle"),
    C("n_cegar_no_new_cycle", "int16", "CEGAR-Status no_new_cycle"),
    C("n_cegar_exhausted", "int16", "CEGAR-Status exhausted"),
    C("n_cegar_reembed_failed", "int16", "CEGAR-Status reembed_failed"),
    C("mean_extra_iterations", "float64", "mittlere Zusatziterationen"),
    C("mean_cycle_terms", "float64", "mittlere Zyklus-Terme am Ende (cegar)"),
    C("success_cegar", "float64", "n_cegar_solved / n_triggered"),
    C("success_control", "float64", "n_control_solved / n_triggered"),
    C("arpd_best_cegar_pct", "float64", "Mittel ueber Runs: ARPD von cegar_best_base_energy [%]"),
    C("arpd_best_control_pct", "float64", "dasselbe fuer die Kontrolle [%]"),
    C("arpd_mean_cegar_pct", "float64", "Mittel ueber Runs mit Zusatziteration: ARPD von "
      "cegar_mean_base_energy [%]"),
    C("arpd_mean_control_pct", "float64", "dasselbe fuer die Kontrolle [%]"),
    C("t_run_cegar_s", "float64", "mittlere Rechenzeit der Zusatziterationen pro Run (SA CPU, QA QPU) [s]"),
    C("t_run_control_s", "float64", "dasselbe fuer die Kontrolle [s]"),
    C("tts99_cegar_s", "float64", "t_run * ln(0.01)/ln(1 - success); success = 0 -> inf [s]"),
    C("tts99_control_s", "float64", "dasselbe fuer die Kontrolle [s]"),
]

TABLES["reads"] = UID_ITER + ITER_KEY + [
    C("read", "int32", "Zeile in der Rohdatei (0-basiert); jede Zeile = ein Read"),
    C("energy", "float64", "Energie auf dem gesampelten QUBO (cegar: mit Zyklus-Termen)"),
    C("base_energy", "float64", "Energie auf dem Basis-QUBO (fuer alle Zweige vergleichbar)"),
    C("num_occurrences", "int32", "Haeufigkeit der Zeile (SA und QA: 1)"),
    C("chain_break_fraction", "float32", "QA: Anteil gebrochener Chains; SA: leer"),
] + NEW_VIOLATIONS("", "Read")

TABLES["reads_samples"] = UID_ITER + ITER_KEY + [
    C("read", "int32", "Zeile in der Rohdatei"),
    C("sample_packed", "binary", "Bitstring des Reads ueber sample_variables.variables, "
      "np.packbits (big-endian)"),
]

TABLES["sample_variables"] = UID_ITER + ITER_KEY + [
    C("n_variables", "int32", "Variablen"),
    C("variables", "list_int32", "Variablen-IDs in der Reihenfolge der Bits in sample_packed"),
]

TABLES["embeddings"] = [
    C("embedding_sha256", "str", "Hash ueber sortierte (Variable, sortierte Qubits) (Schluessel)"),
    C("instance", "str", "Instanz"),
    C("encoding", "str", "cell oder edge"),
    C("origin", "str", "base (Hauptlauf, gewaehltes Embedding) oder reembedding (Zyklus-Lauf)"),
    C("seed", "int16", "base: Seed des gewaehlten Embeddings"),
    C("first_file", "str", "reembedding: erste Datei mit diesem Embedding (relativ zu results/)"),
    C("n_uses", "int32", "Iterationen, die dieses Embedding nutzen"),
    C("n_logical_variables", "int32", "eingebettete Variablen"),
    C("physical_qubits", "int32", "physikalische Qubits"),
    C("max_chain_length", "int16", "laengste Chain"),
    C("chains", "json", "{variable: [qubits]}"),
    C("per_seed", "json", "base: Statistik aller 5 Embedding-Seeds"),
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
# kleine Tabellen zusaetzlich als CSV
CSV_TABLES = ("instances", "instance_arm", "runs", "cycle_runs", "iterations",
              "cycle_instance_arm", "embeddings")


def columns(table):
    return [c[0] for c in TABLES[table]]


def arrow_schema(table):
    return pa.schema([(n, PA_TYPES[t]) for n, t, _ in TABLES[table]])


for _t, _cols in TABLES.items():
    _names = [c[0] for c in _cols]
    assert len(_names) == len(set(_names)), (_t, [n for n in _names if _names.count(n) > 1])

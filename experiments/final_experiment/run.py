"""final_experiment - EIN grosses Experiment fuer alle Forschungsfragen.

Faehrt den gesamten Benchmark als 2x2-Faktorplan {cell, edge} x {QA, SA} auf
IDENTISCHEN QUBOs, OHNE Zyklusbehandlung (Basis-QUBO, cycle_max_iter=1), mit
einem vorgeschalteten Korrektheits-Gate. Ersetzt die getrennten Experimente
cell_vs_edge_qa, sa_vs_qa und limitations_edge durch einen einzigen Lauf, der
alle drei Forschungsfragen aus demselben Datensatz beantwortet.

Die Zyklusbehandlung (CEGAR) ist NICHT Teil dieses Laufs, sondern eines
eigenen Proof-of-Concept-Experiments (experiments/cycle_experiment/), weil sie
einen eigenen, selbst konstruierten Instanz-Satz braucht.

Parameter-Quelle: HARDGECODET aus der Tuning-Pipeline der Thesis
(penalty_tuning_*, sa_tuning_*, qa_tuning_*). In diesem Lauf wird NICHT
getunt - die Konfiguration ist fix und reproduzierbar.

-------------------------------------------------------------------------------
Phasen (--phase)
-------------------------------------------------------------------------------
  dataset    Datensatz bereinigen + Manifest schreiben (0 QPU)
             Validierung der Instanzdateien, SAT-Feasibility, Dedup ueber
             Dihedral-/Farbsymmetrie, Provenance (game|self), Kategorie,
             Stratifizierung -> data/benchmark_<version>.json (eingefroren)
  preflight  Korrektheits-Gate (0 QPU)
             SAT-Referenz, Verifier-Gegenpruefung, E(ref) == theo_min je
             Encoding, Grundzustands-Enumeration auf kleinen Instanzen,
             Penalty-Schranke M >= 4B, Preprocessing-Soundness, Decoder-
             Round-Trip, Embeddbarkeit -> preflight.json (Gate: harte Fehler
             schliessen die Instanz begruendet aus)
  run        Hauptlauf: 4 Arme (sa_cell, sa_edge, qa_cell, qa_edge)
  analyze    Statistik + Tabellen + Plots je Forschungsfrage
  all        dataset -> preflight -> run -> analyze (Default)

-------------------------------------------------------------------------------
Aufruf
-------------------------------------------------------------------------------
  python run.py [--phase=all|dataset|preflight|run|analyze]
                [--benchmark=v1] [--arms=sa_cell,sa_edge,qa_cell,qa_edge]
                [--num_runs=10] [--dry-run] [--resume=<timestamp>]
                [--instances=<name,...>] [--no-filter]
                [--A=.. --B=.. --M=.. --cs_prefactor=.. --num_reads=..]

  --dry-run  rechnet Embedding + QPU-Budget-Schaetzung, ohne die QPU zu
             beruehren. VOR jedem echten Lauf verpflichtend.
  --resume   setzt einen abgebrochenen Lauf fort; bereits in summary.json
             vorhandene (Instanz, Arm)-Zellen werden uebersprungen.

-------------------------------------------------------------------------------
Outputs (results/final_experiment/<timestamp>/)
-------------------------------------------------------------------------------
  manifest.json    gefahrener Datensatz + Datensatz-Version + Ausschlussgruende
  preflight.json   Korrektheits-Gate je (Instanz, Encoding)
  summary.json     volles Metrik-Set je (Instanz, Arm), inkrementell gesichert
  analysis.json    gepaarte Tests je Forschungsfrage (RQ1/RQ2/RQ3 + Interaktion)
  tables/*.tex     paper-fertige Tabellen
  *.png            Plots

-------------------------------------------------------------------------------
Benutzte Tools aus src/ (kein Code wird hier dupliziert)
-------------------------------------------------------------------------------
  qubo/               build_qubo, build_bqm_fixed, qubo_stats, reconstruct,
                      theoretical_min_energy, reference_solution, ENCODINGS
  qa/sampling.py      solve_run_penalty_resilient, build_schedule
  sa/cegar_sa.py      solve_run_cegar_sa
  sat/sat_solver.py   solve_sat
  heuristics/         endpoint_color_filter, manhattan_distance_filter,
                      degree_consistency_filter, filter_stats
  solution_verifier   verify
  benchmark_stats.py  categorize_violations, tts_99, ci95, quantile
  experiment_utils.py parse_cli, lib_version, resolve_instance_arg
  qpu_budget.py       update, load, format_summary
  flowfree/           load_instance, draw_instance

-------------------------------------------------------------------------------
STATUS: Geruest. Implementierung folgt (siehe TODO-Bloecke).
-------------------------------------------------------------------------------
"""

# TODO(dataset)   src/final_experiment/dataset.py  - Bereinigung + Manifest
# TODO(preflight) src/final_experiment/preflight.py - Korrektheits-Gate
# TODO(arms)      src/final_experiment/arms.py     - ein (Instanz, Arm)-Block
# TODO(budget)    QPU-Schaetzung + Abbruch vor dem Lauf, --dry-run
# TODO(run)       Orchestrierung: Reihenfolge klassisch -> QPU, stratifiziert
# TODO(io)        write_manifest / write_summary (inkrementell) / write_analysis
# TODO(analyze)   src/final_experiment/analyze.py  - RQ1/RQ2/RQ3 + Interaktion
# TODO(visualize) src/final_experiment/visualize.py - Plots + LaTeX-Tabellen
# TODO(cli)       parse_cli-Anbindung, --phase, --resume, --arms

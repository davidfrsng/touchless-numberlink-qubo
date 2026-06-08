QA-Solver Iterationen auf der Instanz data/4x4/normal/v1 (4x4, 3 Farben, QUBO mit 150 Variablen und 582 quadratischen Termen). Die SA-Baseline findet den Grundzustand E=-800 bei 60 Prozent Erfolgsrate. Ziel war, mit pure Quantum Annealing auf einer D-Wave-QPU eine gleichwertige Loesung zu finden. Insgesamt sieben Laeufe.


Lauf 1 (21:44)
- Erste Pipeline mit A=50, B=20, M=300, 100 reads, 20 Mikrosekunden Annealing, chain_strength=auto, Default-Solver
- D-Wave hat als Default Advantage_system4.1 zugewiesen, also die aelteste verfuegbare QPU
- Best E = -590, keine gueltige Loesung
- Pipeline laeuft technisch, aber Loesungsqualitaet weit unter SA


Lauf 2 (21:49)
- Diagnose-Bug gefixt: return_embedding=True an sampler.sample uebergeben und chain_break_fraction aus ss.record statt aus ss.first lesen
- Vorher waren die Embedding- und Chain-Break-Felder alle 0, also blind
- Jetzt sichtbar: 219 physische Qubits, Chain-Break-Fraction unter 3 Prozent
- Best E weiter bei -590, keine gueltige Loesung
- Wichtige Erkenntnis: das Embedding war nie das Problem, da muss ich nicht weiter optimieren


Lauf 3 (22:08)
- Solver explizit auf Advantage2_system1 umgestellt (Zephyr-Topologie, neueste Generation)
- Begruendung: Zephyr hat hoehere Konnektivitaet als Pegasus, dadurch effizientere Embeddings und potenziell weniger Rauschen
- Embedding wird tatsaechlich kompakter: 215 statt 219 Qubits
- Best E = -640, keine gueltige Loesung
- Hardware-Generation allein loest das Problem also nicht


Lauf 4 (22:17, Test A)
- Penalties auf A=5, B=2, M=30 reduziert, also Faktor 10 kleiner mit identischen Ratios
- Begruendung: die QPU skaliert die QUBO-Koeffizienten auf einen festen Coupler-Bereich, und bei grossem M wird der kleine A-Wert nach Normalisierung so klein, dass er im analogen Hardware-Rauschen untergeht
- Best E = -72 (relativer Gap nur noch 10 Prozent statt 20 Prozent vorher)
- Mean Violations sinken von 13.3 auf 9.7
- Coverage-Verstoesse gehen zurueck
- Engerer Wertebereich hilft tatsaechlich


Lauf 5 (22:20, Test B)
- Zusaetzlich zu Test A: 1000 reads statt 100 und 100 Mikrosekunden Annealing statt 20
- Begruendung: mehr Samples pro Call und laengere adiabatische Evolution sollten dem System helfen, den Grundzustand zu finden
- Standardabweichung sinkt von 5.2 auf 2.9, Variance also besser
- Aber: Best E stagniert bei -68
- Mehr Reads und laengeres Annealing allein reichen nicht


Lauf 6 (22:24, Test C)
- chain_strength explizit auf 10 gesetzt statt auto
- Begruendung: die auto-Heuristik koennte chain_strength zu hoch waehlen, sodass die Chains die Energielandschaft dominieren statt das eigentliche Problem
- Ergebnis war eine Katastrophe: Chain-Break-Fraction sprang auf 13 Prozent, Best E faellt auf -44, Coverage-Verstoesse in allen 3 Runs
- chain_strength=10 war deutlich zu niedrig fuer M=30
- Lehre: chain_strength nicht raten, sondern berechnen lassen


Lauf 7 (22:40, kompletter Rewrite mit allen D-Wave-Best-Practices kombiniert)
- Recherche in der offiziellen D-Wave-Doku hat ergeben, dass kein einzelner Hebel reicht, sondern fuer heterogene Penalty-QUBOs die Kombination mehrerer Techniken empfohlen wird
- FixedEmbeddingComposite mit einmaligem find_embedding(tries=20, seed=42): Embedding wird einmal optimal berechnet und in allen Runs wiederverwendet, das eliminiert Embedding-Varianz zwischen Runs
- SpinReversalTransformComposite mit 5 Gauges: jeder Run laeuft mit 5 verschiedenen Spin-Reversal-Transformationen (je 200 reads, insgesamt 1000 effektive Samples), das mittelt die analogen ICE-Biases der Hardware aus
- Pause-and-Quench Anneal-Schedule [[0,0],[40,0.4],[140,0.4],[142,1.0]]: 40 Mikrosekunden Ramp-up, dann 100 Mikrosekunden Pause bei s=0.4, dann schneller Quench. Gibt dem System Zeit am schmalen Spektral-Gap zu verweilen
- chain_strength via uniform_torque_compensation(prefactor=1.6) statt fester Wert: D-Waves berechnete Heuristik, robust gegen zu niedrig (Lehre aus Test C)
- Penalties weiter auf A=2, B=1, M=5 reduziert, wobei M > 4*B knapp erfuellt bleibt (5 > 4): maximale Hardware-Aufloesung bei minimaler Range
- Ergebnis: Best E = -32, in einem der drei Runs Null Verstoesse, also erste gueltige Loesung gefunden
- Die anderen beiden Runs bei E=-28 mit je 9 Verstoessen (degree und cycle, aber keine Coverage-Verstoesse mehr)
- Embedding: 201 Qubits, max Chain Length 5, Chain-Break-Fraction max 0.8 Prozent
- QPU-Verbrauch wird vom SRT-Composite leider nicht durchgereicht (Feld qpu_access_time ist 0), Wall-Zeit pro Run nur 24 Millisekunden


Wichtigste Erkenntnisse aus den 7 Iterationen
- Das Embedding ist nicht der Engpass, das hatte sich schon in Lauf 2 gezeigt
- Die Penalty-Range ist zentral: heterogene QUBOs (also M deutlich groesser als B) brauchen kleine Absolutwerte, damit die Hardware-Aufloesung die kleinen Coverage-Penalties nicht unterdrueckt
- Einzelne Hebel bringen nur graduelle Verbesserungen (Laeufe 3 bis 6 verbessern Best E von -590 auf -68, aber keine gueltige Loesung)
- Erst die Kombination aus FixedEmbedding, SpinReversalTransforms, Pause-and-Quench und skalierten Penalties in Lauf 7 fuehrt zur ersten echten Loesung
- chain_strength sollte nie geraten, sondern via uniform_torque_compensation berechnet werden


Vergleich mit SA-Baseline
- SA bei 2000 reads x 8000 sweeps x 30 runs: Erfolgsrate 60 Prozent, mittlere CPU-Zeit 44 Sekunden pro Run
- QA in Lauf 7: Erfolgsrate 33 Prozent, Wall-Zeit 24 Millisekunden pro Run
- QA ist dramatisch schneller pro Run, aber pure-QA-Erfolgsrate liegt unter SA
- Pure-QA-Architektur ist damit erstmals validiert, fuer ein faires Benchmark sind mehr Runs und Gauges noetig


Kumulativer QPU-Verbrauch der ganzen BA
- Stand nach Lauf 7: 2.05 Sekunden von 3600 Sekunden Gesamtbudget verbraucht
- Das entspricht 0.06 Prozent
- Ausreichend Budget fuer ausgiebige Hyperparameter-Studien



==========================================================================
Session 2 (18.05.2026) - Minimal-Reset, Preprocessing-Pipeline, 5x5+7x7
==========================================================================

Ausgangslage: Lauf 7 hatte die erste gueltige 4x4-Loesung mit allen Tricks
gefunden (FixedEmbedding + SRT + Pause-and-Quench + uniform_torque), aber
die Erfolgsrate war nur 33 Prozent und der Code schwer wartbar.
Strategieaenderung: zurueck zur einfachsten moeglichen Pipeline, dann
Schritt fuer Schritt nur dort optimieren wo es nachweislich noetig ist.


Architektur-Umbau
- Das alte qa_solver_experiment.py geloescht
- Neues run.py mit minimaler Pipeline: EmbeddingComposite + Default-Annealing
- Modulstruktur eingefuehrt: pro Instanzgroesse ein Unter-Ordner
  qa_solver_4x4/, qa_solver_5x5/, qa_solver_7x7/ jeweils mit eigener run.py
- analyze.py nach src/qa/ verschoben - mathematische Auswertung (Energie-
  Statistik, Wilson-CI fuer success_rate, TTS_99, Chain-Quality, Verstoss-
  Kategorisierung) als separate Funktion analyze_runs(runs, best_energy),
  die von jedem run.py aufgerufen wird und analysis.json schreibt
- QPU-Budget-Tracker (src/qpu_budget.py) in alle 3 run.py eingebaut,
  schreibt nach results/qpu_budget.json mit Per-Solver-Aufschluesselung


Penalty-Tuning auf 4x4 (Wiederentdeckung der Regeln A>2B, M>4B)
- A=1, B=1, M=4: Best E=-12, 8 Verstoesse, 0 Prozent Erfolg. M=4*B verletzt
  die strikte Bedingung, gueltige Loesung war nicht der QUBO-Grundzustand
- A=2, B=1, M=5: Best E=-32 in einem Single-Sample-Lauf, gueltig.
  Reproduzierbarkeit jedoch katastrophal - 5 Folgelaeufe alle bei E=-28
  (invalid), Streuung std=0. Diagnose: Embedding-Lotterie. EmbeddingComposite
  sucht bei jedem sample() ein neues random Embedding via minorminer, dadurch
  hatte jeder Run effektiv eine andere Chain-Topologie und damit eine andere
  Energielandschaft
- A=4, B=2, M=5: 0 Prozent Erfolg, alle 10 Runs identisch bei E=-70.
  Endpoint-Verstoesse explodieren von 11 auf 40. Grund: die Bedingung
  A > 2B war verletzt (4 = 2*2, nicht strikt groesser), gleichzeitig
  M > 4B verletzt (5 < 8). Bestes Beispiel was passiert wenn die Regeln
  ignoriert werden
- A=6, B=2, M=10 (Option C, sauberer Skalierungs-Faktor 3:1:5): 50 Prozent
  Erfolg. Erste solide Quote


Reproduzierbarkeit erzwingen
- FixedEmbeddingComposite + find_embedding(random_seed=42) eingefuehrt:
  Embedding wird einmal mit festem Seed gesucht und in allen Runs
  wiederverwendet
- Damit ist die Embedding-Lotterie elimitiert: gleiche Run-Bedingungen
  produzieren statistisch reproduzierbare Verteilungen


Embedding-Bug bei 5x5 (find_embedding mit unvollstaendigem Graph)
- Erster 5x5-Versuch crashte mit MissingChainError: chain for 129 is empty
- Diagnose: find_embedding(bqm.quadratic, ...) bekam nur Kanten, nicht
  Knoten. Variablen die nur in linearen Termen vorkommen (keine quadratischen
  Verbindungen) wurden gar nicht eingebettet
- Fix: stattdessen einen NetworkX-Graph uebergeben, der explizit ALLE
  bqm.variables als Knoten enthaelt
- Nebenwirkung: minorminer findet mit NetworkX-Input ein etwas anderes
  Embedding mit kuerzerer max_chain_length (4 statt 5 auf 4x4). Erfolgsrate
  auf 4x4 sprang dadurch von 50 auf 100 Prozent ohne jede Parameter-Aenderung
- Erkenntnis: max_chain_length ist der staerkste Hebel fuer Erfolgsrate.
  Reihenfolge der Wichtigkeit: Embedding > Anneal-Parameter > Penalties


Neue heuristische Preprocessing-Schicht in src/heuristics/preprocessing.py
- Drei Filter, die VOR dem QUBO-Build die Menge der erlaubten Farben
  pro Zelle reduzieren. Output ist immer {(x, y): set(erlaubte_farben)}
- endpoint_color_filter: Endpunkte als Singleton {c} fixieren,
  freie Zellen mit voller Farbmenge. Beschreibt den k^(n*n - 2k)
  Suchraum nach Coverage-Constraint
- manhattan_distance_filter: geometrisch unmoegliche (cell, color)
  Paare entfernen. Eine Farbe c kann nicht auf Zelle (x,y) liegen wenn
  Manhattan(ep1, (x,y)) + Manhattan((x,y), ep2) + 1 > max_cells(c),
  wobei max_cells(c) = n*n - Summe der min-Pfad-Zellen aller anderen
  Farben. Notwendige aber nicht hinreichende Bedingung. Wirft ValueError
  falls Summe der Min-Pfade > n*n (Instanz infeasible)
- degree_consistency_filter: iterative Arc-Konsistenz auf der Degree-
  Constraint. Fuer jedes (cell, color)-Paar: required = 1 falls Endpunkt
  von c, sonst 2; possible = Anzahl Nachbarn die c noch erlauben. Wenn
  possible < required, c eliminieren. Iteriert bis Fixpunkt. Subsumiert
  Dead-End-Ecken (zwei Nachbarn muessen beide die Farbe erlauben) und
  umzingelte Zellen (Farbe braucht mindestens 2 erlaubte Nachbarn)
- filter_stats(inst, allowed): Diagnose-Helper, gibt Vorher-/Nachher-
  Variablenzahl, Suchraum-Reduktion, infeasible Zellen aus
- src/sa/qubo.py erweitert: build_qubo und qubo_stats akzeptieren
  optionalen allowed-Parameter. Ausgefilterte Variablen werden gar nicht
  erst erzeugt - keine x_{cell,color}-Variable, kein H_cover-Term,
  kein H_deg-Term. Rueckwaerts-kompatibel (Default None = keine Filterung)


Effekt des Preprocessings (mit allen 3 Filtern Default-Pipeline)
- 4x4/3-Farben: 30 -> 22 Variablen, Suchraum 5.9e+04 -> 2.3e+03,
  max_chain_length 4 -> 3, Chain-Break 1.5 -> 0 Prozent.
  Erfolg bleibt 100 Prozent, aber TTS_99 sinkt auf 2.7 Millisekunden
- 5x5/5-Farben: 75 -> 27 Variablen, Suchraum 3.05e+10 -> 1.7e+03
  (Faktor 17 Millionen!), max_chain_length 11 -> 2.
  Embedding-Suchzeit sinkt von 13.4 Sekunden auf 0.24 Sekunden
  (55x schneller), Chain-Break-Fraction komplett 0 Prozent.
  Erfolgsrate 100 Prozent, TTS_99 = 3 Millisekunden
- Erkenntnis: das Preprocessing macht den groessten Qualitaetssprung
  der gesamten BA. Ohne Filter scheitert 5x5 strukturell, mit Filter
  ist es schneller als 4x4 vorher


Neue 7x7-Instanz und neue Skala-Probleme
- Instanz data/7x7/normal/v1 angelegt: 7 Farben (gelb, blau, rot,
  orange, pink, gruen, hellblau), 14 Endpunkte, 35 freie Zellen,
  Suchraum 7^35 = 3.8e+29
- Nach Preprocessing: 245 -> 73 Variablen, Suchraum 3.9e+09
- Erste Laeufe mit A=6/B=2/M=10 (5x5-Setup): 0/10 valide, best E=-270.
  Cycle-Verstoesse dominant (157 von 220)
- Versuch A=8/B=3/M=14 (B erhoeht, A und M nachgezogen): keine Verbesserung.
  Energien streuen breit (std=8), p_gs=0.1
- Versuch + Anneal=100us + num_reads=2000 + NUM_RUNS=5: 0/5 valide,
  best E=-356, Streuung kollabiert auf std=1.1. Beobachtung: laengere
  Anneal-Zeit macht die QA konvergent in EIN bestimmtes Becken, aber das
  Becken ist suboptimal - das Tunneln zu tieferen Becken hoert auf
- Strukturelle Erkenntnis: Cycle-Verstoesse sind in unserer QUBO-
  Formulierung NICHT direkt bestraft. Eine geschlossene Schleife aus
  Farbe c, getrennt von den c-Endpunkten, erfuellt H_cover und H_deg
  lokal vollstaendig. QA findet diese Zyklen als energetisch gleichwertig
  zur validen Loesung. Penalty-Tuning kann das nicht beheben. Loesungen
  waeren SRT-Gauges, iterative Cycle-Penalty (add_cycle_penalty) oder
  ein anderes QUBO-Encoding


Wichtige neue Erkenntnisse aus Session 2
- Embedding > Anneal-Parameter > Penalties (Wichtigkeits-Reihenfolge
  fuer Erfolgsrate)
- Kuerzere Chains schlagen laengere Anneal-Zeit: max_chain=2 mit 20us
  ist besser als max_chain=11 mit 100us
- Preprocessing-Filter sind QPU-frei, billig (CPU-Millisekunden) und
  schrumpfen den Suchraum bei groesseren Instanzen um Faktoren bis
  17 Millionen. Sie ermoeglichen erst, dass 5x5 ueberhaupt embeddable
  und reproduzierbar wird
- Penalty-Regeln A > 2B und M > 4B strikt einhalten - die Verletzung
  bei (A=4, B=2, M=5) hat ein Lehrbuch-Failure-Modus produziert
- Sauberes Skalierungs-Verhaeltnis A:B:M = 3:1:5 ist robuster als
  knapp ueber den Mindestbedingungen
- Network-Overhead pro D-Wave-Call ist ca. 1.7-2 Sekunden konstant,
  unabhaengig von num_reads. Das limitiert die effektive Sample-Dichte
  pro Sekunde Wall-Zeit
- Cycles auf 7x7 sind strukturell und nicht durch reines Parameter-Tuning
  zu beheben. Fuer 7x7-Loesungen sind SRT-Gauges + iterative
  Cycle-Penalty als naechste Stufe noetig


Endergebnis Session 2 (Stand 18.05.2026 ca. 23:30)
- 4x4/3-Farben: 100 Prozent Erfolg, TTS_99 = 2.7 ms, std=0
- 5x5/5-Farben: 100 Prozent Erfolg, TTS_99 = 3 ms, Chain-Break 0 Prozent
- 7x7/7-Farben: 0 Prozent Erfolg, best E=-356 (tight basin), Cycle-Problem
  strukturell offen
- Kumulativer QPU-Verbrauch: 25.40 Sekunden von 3600 (0.71 Prozent),
  Rest 3574.60 Sekunden - Budget fuer SRT/Cycle-Penalty-Experimente
  weiterhin reichlich vorhanden



==========================================================================
Session 3 (20.05.2026) - Edge-Color-Encoding, Builder-Paket, neue 6x6
==========================================================================

Ausgangslage: Cell-Color-QUBO funktioniert auf 4x4/5x5, scheitert auf
6x6/7x7. Hypothese: ein alternatives Encoding mit weniger Variablen und
ohne Rosenberg-Aux koennte die Embedding-Qualitaet verbessern. Die in der
Thesis (Abschnitt 6.4) skizzierte Edge-Color-Formulierung versprach das,
hatte aber zwei Korrektheitsfehler die zuerst analysiert werden mussten.


Architektur-Konsistenz SA vs QA geprueft
- sa_solver/run.py und qa_solver/run.py haben dasselbe Grundgeruest:
  PROFILES + DEFAULT_PROFILE pro Groesse, gleicher CLI-Parser, gleiche
  Filter-Pipeline, gleiche analyze_runs-/summary-Struktur
- Unterschiede sind sachlich: QA hat zusaetzlich Embedding-Suche,
  Chain-Strength, QPU-Budget, Chain-Break-Statistik
- ABER: Penalty-Gewichte sind in den Profilen unterschiedlich. SA nutzt
  A=50/B=20/M=300, QA A=6/B=2/M=10 (4x4/5x5) bzw. A=8/B=3/M=14 (6x6/7x7).
  Verhaeltnisse weichen ab (SA 2.5:1:15 vs QA 3:1:5). Damit sind SA- und
  QA-Energien NICHT direkt vergleichbar - es sind unterschiedliche
  Energielandschaften
- Auch num_reads unterschiedlich: SA 2000, QA 1000/2500. Sampling-Budget
  pro Run ist also nicht gematcht


Analyse der Thesis-Edge-Formulierung (Sektion 6.4) - zwei Fehler
- Fehler 1: H'_deg = sum_c sum_v s_{v,c}*(s_{v,c} - d_v) wird negativ.
  Fuer einen Pfad-Innenknoten (d_v=2) und nur einer aktiven Kante einer
  Farbe (s_{v,c}=1) ergibt sich 1*(1-2) = -1. Damit ist H'_deg KEINE
  gueltige Penalty - sie BELOHNT halben Knotengrad
- Fehler 2 (Folge): Grundzustand ist ein perfektes Matching des Gitter-
  graphen. Bei S_v=1 pro Knoten ist H_cover=0 und H_deg = -B'*(#Innenknoten)
  strikt negativ. Eine gueltige Flow-Free-Loesung (Energie 0) ist energetisch
  schlechter als ein Matching. SA/QA wuerden auf Matchings konvergieren,
  nicht auf Loesungen. Reparatur durch A'/B'-Skalierung ist unmoeglich,
  weil das Matching beide Penalties gleichzeitig minimiert
- Konsequenz: die Thesis-Variante kann nicht verbatim implementiert werden
- Korrigierter Ansatz (rein quadratisch, keine Aux): H_deg = A * sum_v
  (S_v - d_v)^2 fuer den GESAMTGRAD S_v = sum_c s_{v,c} (verbietet das
  Matching, weil S_v=1 != d_v=2 bestraft wird), plus H_col = B * sum_v
  sum_{c<c'} s_{v,c}*s_{v,c'} (Farb-Disjunktheit). Beide Terme sind
  nicht-negativ, beide nehmen genau bei einer gueltigen Loesung Wert 0 an


Neues QUBO-Builder-Paket src/qubo/
- src/sa/qubo.py geloescht, neuer Ordner src/qubo/ mit drei Dateien:
  - qubo_cell.py: byte-identische Cell-Logik, Funktionen umbenannt zu
    build_qubo_cell, qubo_stats_cell. Zusaetzlich fix_endpoints_cell und
    reconstruct_cell aus den run.py-Skripten zentralisiert
  - qubo_edge.py: korrekte Edge-Color-Formulierung mit H_deg + H_col.
    enumerate_edge_vars filtert Fremdfarb-Kanten an Terminals direkt
    weg (d_T=1 erzwingt automatisch genau eine aktive Eigenfarb-Kante).
    reconstruct_edge mappt aktive Kanten zurueck auf Zellfarben
  - __init__.py Dispatcher: build_qubo(encoding=...), qubo_stats(...),
    build_bqm_fixed(...), reconstruct(...). Default-Encoding ist "edge"
- CLI --qubo=cell|edge ergaenzt in qa_solver/run.py, sa_solver/run.py,
  landscape_analysis.py, qubo_builder.py
- sa_solver/sa_solver_easy.solve(encoding=...) durchgereicht. sa_solver.py
  (Tabu+Polish+CEGAR-Stub) bleibt auf "cell" gepinnt, da add_cycle_penalty
  nur fuer Cell definiert ist
- Profile in qa_solver/run.py nach Encoding aufgespalten: PROFILES["cell"]
  behaelt die alten Gewichte (6/2/10 bzw. 8/3/14), PROFILES["edge"] nutzt
  A=B (6/6/0 bzw. 8/8/0) damit Farbdisjunktheit gleich stark wie Grad
  gewichtet wird. M=0 in Edge-Profilen damit Log/Summary deutlich macht,
  dass Rosenberg nicht greift


Effizienz-Messung Cell vs Edge (mit Preprocessing-Filter)
  Groesse | Encoding | Used | Aux | Total | Quad | Dichte
  4x4     | cell     |   48 | 102 |  150  |  582 |  6.5%
  4x4     | edge     |   40 |   0 |   40  |  180 | 26.8%
  5x5     | cell     |  125 | 310 |  435  | 1850 |  2.4%
  5x5     | edge     |   90 |   0 |   90  |  760 | 20.8%
  6x6     | cell     |  144 | 392 |  536  | 2224 |  1.9%
  6x6     | edge     |  170 |   0 |  170  | 1579 | 12.0%
  7x7     | cell     |  343 | 994 | 1337  | 6097 |  0.8%
  7x7     | edge     |  349 |   0 |  349  | 5645 |  9.8%
- Edge konsistent -68% bis -80% Gesamtvariablen, -7% bis -69% Quad-Terme
- 0 Aux-Variablen in Edge (kein Rosenberg, also auch keine M-Skala)
- Edge-QUBOs sind dichter (~10-25% statt ~1-7%) - relevant fuer Embedding,
  weil dichtere Graphen tendenziell laengere Chains brauchen


Neue 6x6-Instanz und CLI-Komfort
- data/6x6/normal/v3.py angelegt: 5 Farben (Green/Red/Violet/Orange/Blue),
  Pattern xxxxxx,xgxrvx,xoxxxx,xxxrxx,xxgvxx,bobxxx
- Kurzform-Expansion im qa_solver-CLI: nur "6x6" als Argument expandiert
  zu data/6x6/normal/v3.py via DEFAULT_INSTANCE_VERSION = {"4x4":"v1",
  "5x5":"v1", "6x6":"v3", "7x7":"v1"}
- Result-Pfad bekommt Encoding-Zwischenebene:
  results/qa_solver/<size>/<encoding>/<timestamp>/, analog sa_solver.
  Damit liegen Cell- und Edge-Laeufe sauber getrennt


sa_visualizer.py-Cleanup
- experiments/analyses/sa_solver/sa_visualizer.py war fuer ein altes
  Schema geschrieben (data["results"] mit energy/time/violations),
  passte nicht zum aktuellen summary.json/analysis.json
- Nach src/sa/sa_visualizer.py verschoben und auf das neue Schema
  umgestellt (liest aggregate + per_run aus summary.json, statistische
  Felder aus analysis.json)


Erste QA-Vergleichslaeufe (20.05.2026)
- 5x5 v1 (5 Farben), 10 Runs je 1000 reads, A=6, B=2/6, anneal 20us:
  Cell:  65 Vars/163 Quad nach Fixing, 82 phys. Qubits, max_chain=2,
         mean_chain=1.26, Chain-Break 0%, 10/10 valide
  Edge:  40 Vars/128 Quad nach Fixing, 57 phys. Qubits, max_chain=2,
         mean_chain=1.43, Chain-Break 0%, 10/10 valide
  -> Beide loesen 5x5 perfekt. Edge bringt -38% Vars, -30% phys. Qubits
- 6x6 v3 (5 Farben), 10 Runs je 2500 reads, A=8, B=3/8:
  Cell:  357 Vars/1297 Quad nach Fixing, 1012 phys. Qubits, max_chain=10,
         mean_chain=2.83, Chain-Break max 0.6%, 0/10 valide, 43.1 viol/run
  Edge:  174 Vars/1697 Quad nach Fixing, 731 phys. Qubits, max_chain=10,
         mean_chain=4.20, Chain-Break max 1.1%, 0/10 valide, 36.5 viol/run
  -> Beide loesen 6x6 NICHT. Edge braucht -51% Vars und -28% Qubits,
     produziert aber laengere mean_chain (dichteres QUBO) und +31% mehr
     Quad-Terme nach Fixing. Lediglich -15% Verstoesse pro Run


Erkenntnisse aus Session 3
- Edge-Encoding skaliert die Variablenzahl deutlich besser als Cell,
  ist aber strukturell DICHTER. Bei wachsender Instanzgroesse frisst die
  hoehere Dichte einen Teil des Variablen-Vorteils auf, weil das
  Embedding mehr Couplings durchreichen muss
- Bei 5x5 ist Edge eine reine Verbesserung. Bei 6x6 reichen die naiven
  Penalty-Gewichte A=B=8 fuer keine der beiden Encodings - Edge ist
  marginal besser, aber beide weit von gueltig
- Die Thesis-Edge-Formulierung wuerde verbatim NICHT funktionieren
  (Matching-Grundzustand). Die korrigierte Gesamtgrad-plus-Farbdisjunktheit-
  Variante ist die brauchbare Form
- Penalty-Gewichte fuer Edge muessen neu getunt werden. Ein A=B-Setup ist
  ein konservativer Startpunkt, aber wahrscheinlich nicht optimal -
  Hyperparameter-Sweep auf 6x6 ist die nahliegende naechste Stufe



==========================================================================
Session 4 (30.05.2026) - CEGAR als Default, dynamische Zyklen, erste 6x6
==========================================================================

Ausgangslage: 6x6 v3 blieb bei 0/10 (Cycle-Problem aus Session 2/3 noch
offen). Sanity-Check des qa_solver/run.py + Korrektheit der QUBO-Mathematik
ergab: Cell- und Edge-Hamiltonians sind korrekt. Drei Aenderungen:

- Zyklen jetzt VOLL dynamisch per CEGAR (Default cycle_mode=penalty fuer
  beide Encodings): nach jedem Sample werden gefundene Zyklen als No-Good
  ins QUBO nachgereicht und neu gesampelt. Das statische 2x2-Block-Verbot
  in qubo_cell wurde entfernt - so werden auch groessere Zyklen erfasst.
- Bugfix No-Good: pro EINZELNEM Zyklus (zusammenhaengende Komponente) ein
  Penalty. Vorher wurden alle Zyklus-Zellen einer Farbe zu einem Produkt
  verschmolzen - dann konnte der Annealer durch Kippen einer Zelle einen
  zweiten Zyklus bestehen lassen.
- CEGAR auch fuer Edge: No-Good ueber die aktiven Kanten-Variablen entlang
  des Zyklus (statt Zell-Variablen wie bei Cell).

Neue Instanz data/6x6/normal/v4.py (6 Farben r/h/o/g/m/d), per SAT als
loesbar verifiziert und als 6x6-Default gesetzt. Summe der Minimalpfade
= 36 = Gridgroesse -> der Filter prunt extrem stark.

QPU gedrosselt: 6x6 num_reads 2500 -> 1000, cycle_max_iter Default 10 -> 5
(Worst Case ~0.9 s QPU/Run, normal ~0.18 s).

Ergebnis 6x6 v4 (cell), 10 Runs je 1000 reads, A=8/B=3/M=14:
- 88 Vars/235 Quad nach Fixing, 115 phys. Qubits, max_chain=3, Chain-Break 0%
- Filter 144 -> 36 Vars, Suchraum 4.7e18 -> 2.3e3
- 10/10 valide, best E=-288 (Grundzustand), CEGAR konvergiert in 1 Iteration
- ~0.18 s QPU/Run -> ERSTE geloeste 6x6

Erkenntnisse Session 4
- Das 6x6-Problem aus Session 2/3 war primaer die Instanz, nicht die Params:
  v3 war zu dicht (Filter 130->127), v4 prunt auf 36 Vars und loest sofort.
- Dynamisches CEGAR loest das in Session 2 offen gebliebene Cycle-Problem
  sauber - die kleine, gefilterte v4 braucht dafuer nur 1 Iteration.
- Offen: Edge-CEGAR auf v4 noch nicht gemessen (fairer Cell-vs-Edge-
  Vergleich auf einer loesbaren 6x6 ist der naechste Schritt).

Nachtrag: Flag --num_spin_reversal_transforms (Gauge-Averaging) eingebaut,
reads werden auf die Gauges aufgeteilt (Gesamt-QPU konstant). Test auf 7x7
(4 Gauges) brachte NICHTS: weiterhin 0/10, best E=-276, cyc_iter=5 in allen
Runs. SRT hilft nur nahe am Grundzustand - 7x7 ist mit 24-50 Verstoessen/Run
zu weit weg, der Engpass ist die Problemhaerte, nicht der Bias. Zudem geht
beim SRT-Composite das QPU-Timing verloren (qpu zeigt 0.00 ms, Budget zaehlt
SRT-Laeufe nicht). Naechste 7x7-Hebel: M hoch (14 -> 18-20), loesbare/stark
filterbare 7x7-Instanz (analog 6x6 v4), nicht SRT.

Durchbruch 7x7 via Reverse Annealing: Flags --pause (Mid-Anneal-Pause) und
--reverse (Reverse Annealing, klassisch per SA geseedet, kostet kein Seed-QPU)
eingebaut. Davor war diagnostiziert: gueltige Loesung IST der QUBO-Grundzustand
(E=-441), die normale QA blieb aber bei E=-336 stecken (105 ueber Grund) -> reines
Sampling-/Haerteproblem, kein Penalty-Problem. Reverse Annealing loest es:
7x7 v1 (cell), --reverse=true --anneal_s=0.35, A=9/B=3/M=18, 1000 reads:
**10/10 gueltig, best=mean E=-441 (exakter Grundzustand), ~0.28 s QPU/Run.**
Der SA-Seed bringt die QPU nah ans Ziel, das Re-Melting auf s=0.35 korrigiert
den Rest. Erste geloeste 7x7 - pure/hybrid QA. Lehre: bei grossem Energie-Gap
ist Reverse Annealing (guter klassischer Seed + Verfeinerung) der Hebel, nicht
Penalty-Tuning oder mehr reads.



==========================================================================
Session 5 (31.05.2026) - 8x8-Instanz, SA/QA-Vergleichbarkeit, CEGAR fuer SA
==========================================================================

Ausgangslage: SA-Baseline und QA nicht direkt vergleichbar (verschiedene
Penalties, kein Cycle-Handling in SA, verschiedene Verzeichnisstruktur).
Ziel: fairen Vergleich herstellen und erste 8x8-Instanz anlegen.


Neue Instanz data/8x8/normal/v1.py
- 8x8, 9 Farben: Cyan (h), Green (g), Red (r), Violet (v), Pink (p),
  Blue (b), Magenta (m), Orange (o), Salmon (s)
- 18 Endpunkte, 46 freie Zellen, Suchraum 9^46
- Struktur identisch zu 7x7/normal/v1.py (cell_index, variable_index,
  neighbors, is_endpoint, get_endpoint_color, __main__-Block)
- Grid-Pattern: hxxhgxxx / xxrvpxpx / xxbxxxxx / xxmxosxx /
               xxxxvxxx / xxxrxxxx / xbxmxxog / xxxxxxxs


Bugfix QPU-Budget-Tracker (src/qpu_budget.py)
- update() wurde bisher NUR nach Abschluss aller Runs aufgerufen (nach
  der for-Schleife). Bei Abbruch waehrend eines Laufs ging die gesamte
  QPU-Zeit verloren - nicht verbucht, nicht nachvollziehbar.
- Fix: update() wird jetzt nach JEDEM einzelnen Run innerhalb der Schleife
  aufgerufen. Abbruch nach Run k verbucht k vollstaendige Runs korrekt.
  Der finale Aufruf am Ende wurde durch qpu_budget.load() ersetzt (nur
  noch Anzeige, keine Doppelzaehlung).


8x8-Ergebnisse QA (beide Encodings scheitern strukturell)
- Preprocessing: 414 -> 352 Vars (nur 15% Reduktion, kaum Filtering).
  Zum Vergleich: 6x6 v4 hatte 144 -> 36 (75%), 5x5 hatte 75 -> 27 (64%).
  Die 8x8-Instanz ist zu offen - 46 freie Zellen fuer 9 Farben, fast
  alle Routen geometrisch plausibel, Filter greift kaum.
- Embedding: max_chain=18, mean_chain=6.54 (edge) / 3.36 (cell).
  Zum Vergleich: 6x6 v4 max_chain=3, 5x5 max_chain=2.
  Das ist der eigentliche Engpass - nicht die Penalties.

Edge (10 Runs, A=6/B=6/M=0, Reverse Annealing s=0.35):
- 494 Vars / 8749 Quad, 3229 phys. Qubits, Embedding-Suche 163 s
- 0/10 valide, Coverage-Violations dominant (19-26/Run)
- Coverage-Fehler bedeuten: Zellen bekommen gar keine Farbe -> dichte
  QUBO-Struktur (7.6%) + lange Chains zerstoeren Variablen physisch

Cell (10 Runs, A=6/B=2/M=10, Reverse Annealing s=0.35):
- 1040 Vars nach Fixing / 4487 Quad, 3493 phys. Qubits, Embedding 113 s
- 0/10 valide, Cycle-Violations dominant (26-37/Run), Coverage nur 1-10
- Cell ist strukturell naeher an valider Loesung: alle Zellen belegt,
  aber Pfade bilden Zyklen die CEGAR nicht konvergiert (cyc_iter=5 immer)

Kernerkenntnisse 8x8:
- Beide Encodings scheitern primaer am Embedding (max_chain=18), nicht
  an den Penalties. Penalty-Tuning kann das nicht loesen.
- Instanz-Design ist entscheidend: eine "dichte" 8x8 (Summe der
  Minimalpfade nahe 64) wuerde den Filter stark aktivieren und
  max_chain drastisch reduzieren - analog 6x6 v4.
- Reverse Annealing ist NICHT pure QA: D-Wave bezeichnet es als
  "quantum-classical hybrid". Der SA-Seed dominiert das Ergebnis,
  die QPU verfeinert lokal im Intervall [s=0.35, s=1]. Fuer die BA
  muss RA als eigene Kategorie (Hybrid-QA) von pure forward QA getrennt
  werden. Pure forward QA loest 4x4/5x5/6x6 ohne Hybrid-Techniken.


SA-Solver refaktoriert fuer Vergleichbarkeit mit QA
Problem: SA und QA waren nicht direkt vergleichbar:
- SA nutzte A=50/B=20/M=300 (alle Groessen gleich), QA A=6/B=2/M=10
  bis A=9/B=3/M=18 je nach Groesse -> verschiedene Energielandschaften,
  Energiewerte nicht auf derselben Skala
- SA hatte keine per-Encoding-Profile (cell/edge getrennt)
- SA hatte keine Instanz-Kurzformen (z.B. "6x6" -> v4.py)
- Result-Verzeichnis fehlte Encoding-Unterebene (sa_solver/6x6/cell/...)
- cycle_mode fehlte im summary.json

Aenderungen in experiments/analyses/sa_solver/run.py:
- PROFILES aufgespalten in PROFILES["cell"] und PROFILES["edge"],
  A/B/M identisch zu qa_solver/run.py pro Encoding und Groesse
- DEFAULT_INSTANCE_VERSION + _resolve_instance_arg identisch zu QA
- Result-Pfad: results/sa_solver/<size>/<encoding>/<timestamp>/
- cycle_mode, cycle_max_iter, cycle_penalty ins summary.json
- cycle_iterations und repaired_by_sat in per_run (wie QA)
- 8x8-Profile ergaenzt (cell: A=9/B=3/M=18, edge: A=8/B=8/M=0)


CEGAR fuer SA implementiert (sa_solver/run.py)
Problem: SA loeste bisher ein QUBO OHNE Cycle-Strafterm (cycle_mode=none).
Zyklen sind in H_cover + H_deg energetisch gleichwertig zur gueltigen
Loesung - SA findet sie bevorzugt. QA hat CEGAR; ohne CEGAR in SA loesen
beide ein strukturell unterschiedliches Optimierungsproblem.

Implementierung (_solve_run_cegar_sa):
- Identische Logik wie _solve_run_penalty in qa_solver/run.py
- Baut Q via build_qubo, loopt bis max_iter:
  SA sampelt -> find_cycles -> _cycle_components -> _cycle_no_good_vars
  -> add_cycle_penalty ins Q -> neu sampeln
- Seed wird pro CEGAR-Iteration um 1 erhoeht (deterministisch, divers)
- _cycle_components und _cycle_no_good_vars 1:1 aus qa_solver/run.py
  uebernommen (cell: Zell-Variablen, edge: aktive Kanten-Variablen)
- CLI-Flag --cycles=none|penalty (Default: penalty), analog zu QA
- --cycle_max_iter=N und --cycle_penalty=X als Overrides

Erster Vergleich SA vs QA auf 6x6/v1 (cell, A=8/B=3/M=14, kein CEGAR):
- QA: 0/10, Coverage 9-12/Run, Cycles 11-18/Run, Degree 9-14/Run
- SA: 0/10, Coverage 0/Run (!), Cycles 4-21/Run, Degree 2-4/Run
- SA belegt ALLE Zellen (kein Coverage-Fehler), QA laesst viele leer.
  Erklaerung QA: max_chain=14 auf dieser Instanz (Filter 112->108,
  nur 3.6% Reduktion) zerstoert Variablen physisch via Chain-Breaks.
  SA hat dieses Problem nicht.
- Energien nicht direkt vergleichbar: QA ruft fix_endpoints_cell auf
  (Endpunkt-Variablen entfernt, Energie-Offset verschiebt sich),
  SA bekommt das volle QUBO -> andere Nullpunkte (QA -74, SA -282).
- Lehre: 6x6/v1 ist die falsche Vergleichsinstanz fuer QA - zu wenig
  Filtering. Fairer Vergleich SA vs QA auf 6x6 erfordert v4.

Kumulativer QPU-Verbrauch nach Session 5
- Stand: wird beim naechsten QA-Lauf in qpu_budget.json aktualisiert.
  (Budget-Tracker war bis heute nicht abort-sicher - nun gefixt)



==========================================================================
Session 6 (01.06.2026) - 6x6 v5, SA/QA-Vergleich, Code-Cleanup
==========================================================================

Ausgangslage: SA und QA nach Session 5 methodisch vergleichbar.
Ziel: ersten echten fairen SA-vs-QA-Vergleich auf einer neuen Instanz,
Code-Qualitaet verbessern, Infrastruktur konsolidieren.


Neue Instanz data/6x6/normal/v5.py
- 6x6, 5 Farben: Green (g), Red (r), Orange (o), Magenta (m), Blue (b)
- Grid-Pattern: xxxxxo / xxxxxx / xgrxxx / oxxmxx / mxxbrx / bxxgxx
- 10 Endpunkte, 26 freie Zellen
- Summe der Minimalpfade = 30 (Gridgroesse 36, Slack = 6)
- Wichtig: nicht so eng wie v4 (Slack=0) -> Filter schwaecher als v4


Code-Verbesserungen

Terminal-Output optimiert (QA und SA):
- Pro-Run-Zeile neu: E={n} ★ / qpu={n}ms / cbf={n}% / [NV: cov=X ep=X deg=X cyc=X] / cyc_iter=N
- Stern (★) markiert neues Best waehrend des Experiments (sofort sichtbar)
- Violation-Aufschluesselung inline statt nur Gesamtzahl -> direkte Diagnostik
- wall-Zeit aus QA-Output entfernt (von Netzwerk-Overhead dominiert, wenig informativ)

QUBO-Groesse im Terminal vereinheitlicht (SA):
- SA zeigte bisher qubo_stats-Zahlen (VOR fix_endpoints_cell) -> zu gross
- Fix: SA baut jetzt ebenfalls build_bqm_fixed und zeigt echte BQM-Groesse
  nach Fixing - identisch zu QA. Beispiel 5x5: vorher "37 logische Vars (von 125)",
  jetzt "65 Variablen, 163 quadratische Terme" (gleich wie QA)

Versionsunterverzeichnis in Result-Pfad ergaenzt:
- Alt: results/<solver>/<size>/<encoding>/<timestamp>/
- Neu: results/<solver>/<size>/<version>/<encoding>/<timestamp>/
- Version wird dynamisch aus Instanz-Dateiname extrahiert (Path(inst_arg).stem)
- Gilt fuer QA, SA und SAT-Solver gleichermassen
- Alle 60 bestehenden Ergebnis-Ordner per Migrationsskript in neue
  Struktur verschoben (migrate_results.py, danach geloescht)
- Leere Ordner (abgebrochene Runs) bereinigt

SAT-Solver-Experiment modernisiert (sat_solver_experiment.py):
- RUN_DIR jetzt dynamisch in main() (war vorher Modul-Level -> falsche Zeit)
- Gleiche Verzeichnisstruktur wie QA/SA: results/sat_solver/<size>/<version>/<timestamp>/
- DEFAULT_INSTANCE_VERSION + _resolve_instance_arg ergaenzt (Kurzformen)
- show=False (kein interaktiver Plot), summary.json mit Grid-Metadaten

SA CEGAR: build_bqm_fixed importiert, QUBO-Log korrekt
SA Terminal: wall-Zeit behalten (SA hat kein QPU-Aequivalent)


Erster fairer SA vs. QA Vergleich: 6x6/v5/cell

Instanz-Parameter (beide identisch):
- A=8, B=3, M=14, Filter endpoint+manhattan+degree_consistency
- 130 -> 98 Vars (24.6% Reduktion), 290 Vars / 1035 Quad nach Fixing
- Embedding: 648 phys. Qubits, max_chain=9, mean_chain=2.23

QA (10 Runs, 1000 reads, 20us, forward annealing, CEGAR max_iter=5):
- 0/10 valide, best E=-132, mean E=-113
- cyc_iter=5 immer (CEGAR konvergiert NIE)
- cbf_max=0.3-0.6% (sehr niedrig - Chains halten)
- Coverage 4-8/Run, Cycle 10-23/Run, Degree 9-14/Run

SA (10 Runs, 2000 reads, 8000 sweeps, CEGAR max_iter=5):
- 9/10 valide, best E=-288 (Grundzustand), mean E=-284.6
- cyc_iter=1 bei allen validen Runs (CEGAR konvergiert sofort)
- Run 6 (Seed 47): einziger Fehler, cyc_iter=5, wall=430s
- Coverage 0/Run (!), Cycle 14/Run nur bei Run 6

Analyse: Warum ist QA schlechter als SA?
- Implementierungsfehler: NEIN. Vergleich ist methodisch korrekt, gleiches QUBO.
- Ursache: max_chain=9. Bei 290 Chains und cbf=0.6% sind 1-2 Chains pro
  Sample gebrochen -> direkte Coverage-Violations (Zellen ohne Farbe).
  SA hat dieses Problem strukturell nicht.
- v5 filtert zu schwach (Slack=6, 130->98 Vars, nur 25% Reduktion).
  v4 hatte Slack=0, 144->36 Vars (75% Reduktion), max_chain=3, QA 10/10.
- CEGAR verschlimmert QA: jede Penalty-Iteration fuehrt Aux-Variablen ein
  -> Warm-Restart-Embedding schlechter -> max_chain waechst pro Iteration.
- Kernbotschaft fuer BA: pure QA scheitert bei v5 NICHT wegen falscher
  Penalties, sondern wegen zu langer Chains. Penalty-Tuning hilft nicht.

Chain-Strength-Analyse:
- uniform_torque_compensation(prefactor=1.6) ist korrekt und gut kalibriert.
- D-Wave-Empfehlung: adaptiv fuer heterogene QUBOs, prefactor 1.5-2.0.
- cbf=0.6% bestaetigt: Chains halten, Chain Strength passt.
- Marginale Verbesserung durch prefactor=1.8 moeglich (0.6% -> ~0%),
  aber reicht nicht um 0/10 -> 10/10 zu loesen. Engpass bleibt max_chain.

Zyklus-Erkennungsalgorithmus: BFS (Breadth-First Search)
- Implementiert in src/sa/sa_solver.py, Funktion find_cycles (Zeile 27)
- Pro Farbe: BFS vom ersten Endpunkt -> alle nicht-erreichbaren
  gleichfarbigen Zellen sind Zyklus/Disconnect
- Ergebnis: Liste von (x, y, farbe) Tupeln -> weiter an _cycle_components

add_cycle_penalty intern: kaskadierende Rosenberg-Reduktion
- No-Good v1*v2*...*vk -> (k-1) neue Aux-Variablen
- M_ros = 2*cycle_penalty (doppelt um Kaskaden-Bruch zu verhindern)
- Q-Dict wird in-place erweitert, altes QUBO bleibt erhalten

QUBO-Aufbau: build_qubo(inst, encoding, A, B, M, allowed) in src/qubo/__init__.py
- Gibt (Q, next_aux) zurueck: Q als {(i,j): wert}-Dict, next_aux als [int]
- qubo_builder.py (experiments/analyses/qubo_builder/) visualisiert das QUBO:
  Q-Matrix-Heatmap + Coupling-Graph, kein Solver

Penalty-Abhaengigkeiten (Zusammenfassung):
- A > 2B strikt: Coverage muss Degree dominieren
- M > 4B strikt: Rosenberg-Aux korrekt erzwungen
- P (cycle_penalty) = A als Default: gleiche Staerke wie Coverage,
  theoretisch P>0 ausreichend (Zyklen kosten 0 in H_cover+H_deg),
  praktisch P=A noetig damit QPU/SA Zyklus klar meidet
- Bewaehltes Verhaeltnis A:B:M = 3:1:5 (z.B. 9:3:18 fuer 7x7/8x8)

Parameter-Empfehlung fuer maximale QA-Leistung auf v5 (nicht getestet):
  python experiments/analyses/qa_solver/run.py data/6x6/normal/v5.py
  --qubo=cell --A=9 --B=3 --M=18 --annealing_time_us=100
  --num_reads=2000 --cycle_max_iter=10 --cs_prefactor=1.8
  QPU-Budget-Schaetzung: ~20s worst case (10 Runs x 10 CEGAR x 2000 reads x 100us)

Wichtigste Erkenntnis Session 6:
- Der SA/QA-Vergleich auf v5 zeigt klar: SA loest v5 (9/10), QA nicht (0/10).
  Das liegt NICHT an der Implementierung oder den Penalties, sondern am
  Embedding (max_chain=9 vs. v4 max_chain=3). Filter-Staerke der Instanz
  ist der entscheidende Faktor fuer QA-Loesbarkeit.
- Fuer einen QA-loesbare 6x6-Instanz: Summe der Minimalpfade = 36 noetig
  (Slack=0), damit Filter auf <50 Vars reduziert und max_chain<=3 erreichbar.



==========================================================================
Session 7 (07.06.2026) - Theo-Minimum-Log, Code-Refactor, Hyperparameter-
Tuning-Experiment, Instanz-Audit + neue Instanzen
==========================================================================

Ausgangslage: qa_solver/sa_solver liefen, aber (1) Energien waren ohne
Referenz schwer zu deuten, (2) die run.py-Skripte waren gross/dupliziert,
(3) es fehlte ein systematisches Hyperparameter-Tuning, (4) der Instanz-Pool
war intransparent (welche Instanz ist wie hart?).


Theoretisches Energie-Minimum im QA-Log (QPU-frei)
- run.py loggt jetzt VOR dem Annealing "Ziel-E" = Energie einer GUELTIGEN
  Loesung unter dem (Endpunkt-fixierten) BQM, also der QUBO-Grundzustand.
  Am Ende zusaetzlich "Gap" = best_E - theo_min.
- Berechnung: klassische Referenzloesung per SAT (Glucose3, exakt; Fallback
  SA), logische Variablen darauf fixieren, restliche Rosenberg-Aux linear
  optimal setzen (im Basis-QUBO entkoppelt -> exaktes Per-Variable-Minimum).
  Kostet KEINE QPU-Zeit (reine CPU, vor dem DWaveSampler-Call).
- Felder theoretical_min_energy + energy_gap_to_min in summary.json.
- Lehre fuer Auswertung: nackte Energien NICHT ueber verschiedene Penalties
  vergleichen (A/B/M skalieren die ganze Landschaft). Der relative Gap
  (best_E - theo_min)/|theo_min| ist die faire, penalty-bewusste Metrik.
  Bei p_gs=0 (zu harte Instanz) ist die normierte Residual-Energie monoton
  mit der Zielenergie - besser als ein Verstoss-Count-Proxy.

Beispiel-Diagnose zweier 6x6-v5-Laeufe (cell): A=3/1/5 -> best_E=-49,
A=8/3/14 -> best_E=-126. Die -126 ist NICHT besser, sondern nur groesser
skaliert; beide 0/10 valide, Verstoesse fast gleich. Bestaetigt: Energie-
Vergleich nur bei identischen Penalties zulaessig.


Anti-Drift-Flag --run_spacing_s
- Optionale Pause (Sekunden) zwischen aufeinanderfolgenden Runs gegen
  thermische Drift / serielle Korrelation der QPU. Default 0 (kein Effekt,
  rueckwaerts-kompatibel). Reine Client-seitige time.sleep, kostet keine QPU.
- Wirkt zwischen den NUM_RUNS-Iterationen, nicht innerhalb eines CEGAR-Runs.
  Adressiert Drift; gegen systematische ICE-Bias ist weiter SRT der Hebel.


Code-Refactor: Experimente minimal, Werkzeuge nach src/
- qa_solver/run.py und sa_solver/run.py auf minimale Orchestrierung
  reduziert; alle wiederverwendbaren Funktionen nach src/ verschoben:
  - src/experiment_utils.py (neu): parse_cli, coerce, lib_version,
    resolve_instance_arg
  - src/benchmark_stats.py: + categorize_violations
  - src/qubo/cegar.py (neu): cycle_components, cycle_no_good_vars
  - src/qubo/ground_state.py (neu): theoretical_min_energy, reference_solution
  - src/qa/sampling.py (neu): seed_initial_state, build_schedule, run_sample,
    embed_warm, make_sampler, solve_run_penalty
  - src/sa/cegar_sa.py (neu): solve_run_cegar_sa
  - src/qubo/__init__.py re-exportiert cegar + ground_state.
- Konfiguration (PROFILES, DEFAULT_INSTANCE_VERSION) bewusst experiment-lokal
  gelassen (Daten, kein Werkzeug; QA-/SA-Versions-Maps unterscheiden sich).
- Funktionskoerper byte-gleich uebernommen (nur _-Praefixe entfernt). SA-
  Experiment end-to-end auf 4x4 verifiziert (2/2 valide), QA-Modul laedt.
- src/qa/sampling.run_sample liefert jetzt zusaetzlich die Read-Verteilung
  (energies/occurrences) und solve_run_penalty first_iter_energies/-occurrences
  - Grundlage fuer read-level p_gs im Tuning. Rueckwaerts-kompatibel.


Neues Experiment qa_tuning_cell (Hyperparameter-Tuning mit Generalisierung)
- experiments/analyses/qa_tuning_cell/run.py. Cell-Encoding, reines forward
  QA (KEIN Reverse). Tunt auf einem TRAIN-Satz Instanzen (gemittelte Metrik)
  und MISST auf disjunktem TEST-Satz (verhindert Overfitting auf 1 Instanz).
- Optimierer: gestaffeltes Coordinate-Descent (dependency-frei; Optuna/skopt
  NICHT installiert). Reihenfolge fix + begruendet. QPU-Scan NUR fuer die
  nicht-monotonen Knoepfe: cs_prefactor [1.4/1.6/1.8/2.0] -> anneal
  (standard/forward-Pause, 6 Kandidaten) -> num_srt [0/2/4].
- Embedding NICHT per QPU gescannt: klassisch pro Instanz das mit kleinster
  max_chain_length aus mehreren Seeds (0 QPU, staerkster Hebel laut Doku).
- num_reads fix (monoton). CEGAR-Kappe zweistufig + dynamisch: Scan-Kappe
  klein (Default 2), Final-Kappe tief (Default 5, via --final_cycle_max_iter
  z.B. 10) - bricht ab sobald zyklenfrei.
- Strafparameter NICHT getunt (instanzuebergreifend gleich, Default A=3/B=1/
  M=5; via --A/--B/--M pinnbar).
- Zielmetrik: read-level p_gs (Grundzustands-Trefferrate ueber reads,
  Literatur-Standard). Fallback bei p_gs=0: -(<E>_reads - theo_min)/|theo_min|
  (normierte Residual-Energie, monoton mit Zielenergie). Loest das Regime-
  Problem: zu grosse Instanz (alle p_gs=0) wird ueber Residual-Energie
  getrennt, zu kleine ueber p_gs/TTS statt flacher 100%-Run-Erfolgsrate.
- HARTES QPU-Budget (Default 600s = 10min), vorab geschaetzt + geloggt,
  Scans stoppen bei 85% (Reserve fuer Bestaetigung). Gate auf konservativer
  Schaetzung (SRT-Composite meldet QPU-Zeit als 0). Erste-Call-Kalibrierung
  (gemessen vs geschaetzt) wird berichtet. Geschaetzt ~80-140s QPU.
- Output: results/qa_tuning_cell/_generalization/<ts>/ mit summary.json
  (beste Config, TRAIN/TEST-Resultate, Reihenfolge+Begruendung, Seeds,
  Budget+Kalibrierung, Fallback-Doku, Such-Historie), analysis.json je
  Instanz, qa_tuning_<instanz>.png je Instanz.


Neues Experiment instance_audit (Haerte-Analyse aller Instanzen, 0 QPU)
- experiments/analyses/instance_audit/run.py. Wertet ALLE data/<WxH>/normal/
  v*.py klassisch aus - keine QPU, kein Token.
- Primaer-Metrik: Embedding-Chain max/mean via minorminer auf Zephyr(m=6)
  offline (dwave_networkx, idealer Chip), Seed-Sweep, kleinste max_chain.
  WICHTIG: minorminer-Default-Timeout ist 1000s PRO Aufruf -> dichte, nicht
  embeddbare Instanzen blockieren minutenlang. Fix: hartes timeout (Default
  20s/Seed) + tries=10. (Der erste Audit-Lauf hing 23min an genau diesem
  Default; CPU-gebunden, kein Hang.)
- Sekundaer: Energie-Gap (kleinste distinkte SA-Energieluecke = Spektralgap-
  Proxy) + SA-Erfolgsrate (Anteil gueltiger reads, keine Verstoesse/Zyklen).
- Output: results/instance_audit/<ts>/ audit.csv + audit.json + audit_table.txt
  (sortiert nach max_chain, mit Haerte-Klasse). Voller Lauf ~9min, 0 QPU.


10 neue Instanzen + 3 weitere 5x5 (aus Grid-Patterns generiert)
- 6x6 v6-v13, 7x7 v2, 5x5 v2 (erste Runde), danach 5x5 v3/v4/v5 gezielt fuer
  den fehlenden "loesbar/mittel"-Bereich. Alle im bestehenden Daten-Format
  (WIDTH/HEIGHT/NUM_COLORS, COLOR_NAMES/HEX, ENDPOINTS, variable_index,
  neighbors, is_endpoint, get_endpoint_color), je 2 Endpunkte pro Farbe.


Audit-Ergebnisse (Stand 07.06.2026) - Kernaussagen
- Embedding-Haerte und Loesbarkeit sind ZWEI unabhaengige Achsen:
  6x6_v6 hat chain=2 (leichtes Embedding) aber SA nur 38%; 7x7_v1 hat
  chain=7 aber SA 0.3%. max_chain allein sagt nicht, wie oft geloest wird.
- Instanz-Pool ist stark nach "hart" verschoben: nur EINE klar loesbare
  Instanz (6x6_v2, chain=2, SA=100%). Viele neue (v7-v12) bei chain 8-12
  (Embedding-Engpass, SA=0%). 7x7_v2 und 8x8_v1 gar NICHT embeddbar
  (>500 bzw. >1000 BQM-Vars) -> fuer pure forward QA unbrauchbar.
- Eine echte "~50% Trefferquote"-Instanz existiert im Pool NICHT (SA springt
  von ~38% auf ~0.5%). Die neuen 5x5 v3/v4/v5 (chain 4-5, SA 2-8.5%) fuellen
  immerhin die vorherige Luecke zwischen chain-3/SA-20-38% und chain-6-7/
  SA-0.5%, sodass das Haerte-Spektrum jetzt sauber abgestuft ist.
- Zephyr-Embedding-Groessen (offline, Default-Penalty A=3/B=1/M=5, cell):
  loesbar    6x6_v2  chain 2  SA 100%
  mittel     5x5_v5  chain 4  SA 8.5% (neu), 5x5_v4 chain 4 SA 4.2%,
             5x5_v3  chain 5  SA 2.3%
  leicht-mitt 6x6_v6 chain 2 SA 38%, 5x5_v1 chain 3 SA 34%,
             4x4_v1 chain 2 SA 22%, 6x6_v4 chain 3 SA 21%
  schwer     6x6_v13 chain 6 SA 0.5%, 7x7_v1 chain 7 SA 0.3%,
             5x5_v2  chain 7 SA 0.5%
  hart       chain 8-12: v8/v11/v7/v10 (8), v3/v5 (9), v1/v9 (11), v12 (12)


TRAIN/TEST fuer qa_tuning_cell festgelegt (evidenzbasiert aus dem Audit)
- TRAIN: 6x6_v2 (loesbar, chain 2, SA 100%) | 5x5_v5 (mittel, chain 4,
  SA 8.5%) | 6x6_v5 (hart, chain 9, SA 0%)
- TEST:  5x5_v1 (loesbar-nah, chain 3, SA 34%) | 5x5_v4 (mittel, chain 4,
  SA 4.2%) | 6x6_v3 (hart, chain 9, SA 0%)
- Beide Saetze spannen loesbar/mittel/hart ab, sind disjunkt und mischen
  Groessen. In qa_tuning_cell/run.py eingetragen (TRAIN_INSTANCES/
  TEST_INSTANCES), kompiliert + alle Pfade verifiziert.


QPU-Verbrauch Session 7
- 0 us. Alle neuen Bausteine (Theo-Minimum, instance_audit, Embedding-
  Auswahl, Instanz-Generierung, Refactor-Tests) sind rein klassisch. Das
  qa_tuning_cell-Experiment wurde noch NICHT live gefahren (verbraucht bei
  Start ~80-140s QPU, hartes 600s-Limit).



==========================================================================
Session 8 (07.06.2026) - qa_tuning_cell live: Penalty-Stufe (SA) +
cs/anneal-Stufe (QPU), Baseline-Vergleich, Generalisierung
==========================================================================

Ausgangslage: qa_tuning_cell war gebaut, aber noch nie live gefahren. In
dieser Session: forward-QA-Referenzlauf auf 7x7, dann mehrere Tuning-Laeufe
inkl. eines harten Refactorings (degenerierte Instanz raus, kontinuierliche
Metrik, num_srt raus, Penalty-Stufe als eigenes SA-Skript).


Forward-QA-Referenz auf 7x7/v1 (cell, A=3/B=1/M=5, pause s=0.4/100us, 2000 reads)
- Embedding: 366 phys. Qubits, max_chain=6. Ziel-E (Grundzustand) = -147.
- 5 Runs: best E=-113 (Gap +34), 0/5 gueltig, cyc_iter=5 immer (CEGAR
  konvergiert nie). Verstoesse dominiert von Degree+Cycle.
- Bestaetigt erneut: 7x7 ist mit forward QA nicht loesbar (Haerteproblem,
  kein Penalty-Problem), konsistent mit Session 4 (nur Reverse loeste 7x7).


Degenerierte Instanz 6x6_v2 entfernt
- 6x6_v2 hatte Endpunkte paarweise an den Zeilenenden (g..g / b..b / ...),
  einzige Loesung = 6 horizontale Streifen. KEIN echtes Flow-Free-Puzzle
  (trivial: Filter 144->24, SA 100%, alle reads im Grundzustand).
  data/6x6/normal/v2.py geloescht, in TRAIN durch 6x6_v6 ersetzt
  (echtes Puzzle, chain 2, SA 38%).


Hartes Refactoring qa_tuning_cell (run.py) nach erstem Live-Lauf
- matplotlib-Backend auf "Agg" (src/visualize.py): der erste Lauf crashte
  beim Programm-Exit mit tkinter "main thread is not in main loop" /
  Tcl_AsyncDelete (GUI-Backend raeumt aus falschem Thread auf). Agg ist
  reines Datei-Backend -> kein Crash. summary.json war beim Crash verloren
  gegangen (wurde nur am Ende geschrieben).
- Crash-Sicherheit: summary/analysis werden jetzt INKREMENTELL nach jeder
  Instanz geschrieben; Zeichnen + QPU-Calls in try/except (QPU-Call mit
  3x Retry); Top-Level-Guard. Verbrauchte QPU-Zeit geht nie verloren.
- num_srt (Gauges) aus dem Scan ENTFERNT: zerstoerte p_gs systematisch
  (num_srt=2 -> p_gs halbiert, =4 -> geviertelt; ~1/num_srt). Integrations-
  Artefakt des SpinReversalTransformComposite (nur 1/num_srt der reads mit
  korrekt zurueckgerechneter Energie). Bleibt als optionaler --num_srt Flag.
- Zielmetrik kontinuierlich statt Schwelle: score = p_gs - alpha*resid
  (alpha=1, resid = (<E>_reads - theo_min)/|theo_min|). Vorher harte
  Schwelle (p_gs wenn >0, sonst -resid) -> Tuning-Entscheidung hing an
  EINEM einzelnen Grundzustands-Read (Rauschen). Kontinuierlich ist robust.
- num_reads 1000->2000, runs_per_trial 2->3 (Budget war zu 88% ungenutzt),
  cs_prefactor-Range [1.4-2.0]->[1.2-2.0], anneal-Zeiten standard
  {10,20,50,100,200}us + 4 Pause-Schedules, refine + Baseline-Vergleich
  default an.
- Baseline-Vergleich: Phase 2 misst zusaetzlich die untuned Config
  (cs=1.6, std 20us) -> summary.tuning_gain (Delta p_gs/resid).


Penalty-Stufe als eigenes klassisches Skript (tune_penalties.py, 0 QPU)
- Erkenntnis: SA kann die Penalty-SKALA NICHT tunen - SA ist bei festem
  Verhaeltnis skaleninvariant (beta_range wird aus den Koeffizienten
  geschaetzt). Der Skalen-Effekt ist rein analog (QPU-Coupler-Aufloesung/
  ICE). Was SA/klassisch KANN: Untergrenze (Lucas) + Verhaeltnis-Robustheit.
- F1 lucas_lower_bound: analytische Lucas-Untergrenzen A>2B, M>4B (kleinste
  ganzzahlige Basis B=1 -> A_min=3, M_min=5) + SA-Verifikation, dass der
  Grundzustand die gueltige Loesung ist. Gegenprobe A=B (<2B).
- F2 tune_penalty_ratio: testet regelkonforme Verhaeltnisse, waehlt das mit
  dem groessten NORMIERTEN Gap = (E_beste_unguelitg - theo_min)/coupling_range.
  WICHTIG: normiert durch die Coupling-Range (groesster QUBO-Koeffizient =
  was die QPU auf 1 normalisiert), NICHT durch |theo_min|. Erstere ist
  skaleninvariant UND ICE-relevant; die theo_min-Normierung war ein
  Artefakt (kleineres A -> kleineres |theo_min| -> kuenstlich groesserer
  Quotient; Gegenprobe A=B sah faelschlich "besser" aus).
- run.py liest best_penalty.json automatisch (Quelle-Prioritaet:
  CLI > best_penalty.json > Default). run_all.py = F1->F2->F3.

Penalty-Ergebnis (10 haerte-sortierte Instanzen, 0 QPU):
- Gewaehlt: 4x4_v1, 5x5_v1/v4/v5/v3/v2, 6x6_v6/v4/v13/v11 (klein->gross).
- F1: alle 10 hit_ground=True bei (3,1,5). Gegenprobe A=B: mean_gap 13.4%
  < Untergrenze 23.3% -> Untergrenze bestaetigt (regelkonform ist robuster).
- F2: A=3/B=1/M=5 gewinnt (normierter Gap 23.28%). M=5 schlaegt M=7
  (17.25%) deutlich -> M knapp ueber 4B halten ist optimal (groessere M
  blaehen nur die Coupling-Range auf). A=3 und A=4 gleichauf bei M=5.
  -> best_penalty.json = A=3/B=1/M=5 (die Lucas-Untergrenze selbst).


Voller run_all.py-Lauf (2026-06-07_16-33-26): cs/anneal-Tuning + Baseline
- TRAIN 6x6_v6/5x5_v5/6x6_v5, TEST 5x5_v1/5x5_v4/6x6_v3. Penalty aus
  best_penalty.json (3/1/5). refine=True, runs_per_trial=3, num_reads=2000.
- Beste Config: cs_prefactor=1.2, anneal=standard 200us, num_srt=0.
- QPU: geschaetzt 478s / gemessen 292s (Kalibrierung Faktor 0.94).
  Budget-Stand danach: 905s / 3600s (25.1%).

Tuning-Gewinn (Baseline cs=1.6/std-20us  ->  Tuned cs=1.2/std-200us):
  Instanz   | p_gs base->tuned | valid base->tuned | bestE-Gap base->tuned
  6x6_v6    | 0.052 -> 0.153   | 10/10 -> 10/10    | 0 -> 0
  5x5_v5    | 0.000 -> 0.001   |  7/10 ->  9/10    | 0 -> 0
  6x6_v5    | 0.000 -> 0.000   |  0/10 ->  0/10    | +45 -> +17
  5x5_v1(T) | 0.090 -> 0.124   | 10/10 -> 10/10    | 0 -> 0
  5x5_v4(T) | 0.002 -> 0.007   | 10/10 -> 10/10    | 0 -> 0
  6x6_v3(T) | 0.000 -> 0.000   |  0/10 ->  0/10    | +67 -> +36
- Tuning verbessert p_gs/resid auf ALLEN Instanzen, auch auf TEST
  (Generalisierung bestaetigt). Die harten (6x6_v5, 6x6_v3, beide chain
  8/9) werden weiter NICHT geloest, kommen aber deutlich naeher (Gap
  halbiert). Bestaetigt erneut: chain-Laenge ist der Engpass, Tuning holt
  Prozentpunkte, keine Groessenordnungen.


Was (noch) nicht passt - fuer spaetere Korrektur notiert
- anneal-Optimum ist INSTANZABHAENGIG: Lauf 15-13-56 (TRAIN mit 6x6_v2,
  num_reads=1000) waehlte pause s=0.3/100us; Lauf 16-33-26 (TRAIN mit
  6x6_v6, num_reads=2000) waehlte standard 200us. Auf der leichten 6x6_v6
  steigt p_gs MONOTON mit der Anneal-Zeit (10us=0.03 -> 200us=0.14) - das
  nuanciert die fruehere Doku-These "lange Zeit allein bringt nichts"
  (die galt fuer die harte 7x7, nicht fuer leichte Instanzen).
- TTS-Trade-off: 5x5_v1 hat getunt HOEHERES p_gs (0.124 vs 0.090), aber
  SCHLECHTERE TTS_99 (22.9s vs 14.5s) - 200us ist 10x laenger pro Read und
  ueberkompensiert den p_gs-Gewinn. Die Zielmetrik optimiert p_gs, nicht
  TTS. Falls Effizienz (TTS) das Ziel ist, muesste die Metrik TTS
  einbeziehen (aber TTS=inf bei p_gs=0 macht sie als Tuning-Ziel fragil).
- cs_prefactor=1.2 liegt am UNTEREN Rand des Scan-Bereichs [1.2-2.0]; evtl.
  ist <1.2 noch besser (riskant bei langen Chains -> Chain-Breaks). Range
  nach unten pruefen oder bewusst bei 1.2 als Minimum belassen.
- mean_scores sind negativ (-0.18 bis -0.30), weil die zwei harten TRAIN-
  Instanzen (resid 0.25 / 0.39) den Mittelwert druecken und nur 6x6_v6
  positiv beitraegt. Das ist die ehrliche kontinuierliche Metrik, kein
  Fehler - aber der TRAIN-Satz ist 2/3 "hart", was das Signal fuer die
  leichten Hebel verduennt. Evtl. TRAIN-Mischung ueberdenken.


QPU-Verbrauch Session 8
- 7x7-Referenz: 15.4s. Tuning-Lauf 13-34-48 (abgebrochen, tkinter):
  ~ teilweise. Lauf 15-13-56: 72s. Lauf 16-33-26 (run_all): 292s.
  Penalty-Stufe (tune_penalties.py): 0 us (klassisch).
- Budget-Stand Ende Session 8: 905s / 3600s verbraucht (25.1%),
  Rest ~2695s.



==========================================================================
Session 9 (08.06.2026) - qa_tuning_cell finalisiert, Edge-Fork, Schranken-
Korrektur (A/B>9 vs M>4B), Penalty-Tuning auf SA-Grid-Sweep umgebaut
==========================================================================

Ausgangslage: qa_tuning_cell lief (Session 8), sollte aber EINMAL final
getunt und dann eingefroren werden (Parameter fuer Folge-Experimente
uebernehmen). Ausserdem: Edge-Pendant aufbauen und die Penalty-Mathematik
sauber klaeren.


Code-Cleanup qa_tuning_cell/run.py (minimal, kein Funktionsverlust)
- Toter Code entfernt: apply_penalty() (nie aufgerufen - Penalty wird in run.py
  nicht getunt, _A direkt in main gesetzt); fs/filter_stats in build_ctx
  (berechnet, nie gelesen); base-Parameter von build_ctx (unbenutzt).
- num_srt (Gauges/SRT) KOMPLETT entkernt: war immer 0, laut Doku ein
  Integrations-Artefakt des SpinReversalTransformComposite (zerstoert p_gs
  ~1/num_srt). est_qpu_us/build_sample_kwargs/params_key/Summary vereinfacht.


cs_prefactor-Range nach unten erweitert
- Alt [1.2,1.4,1.6,1.8,2.0] -> neu [0.6,0.8,1.0,1.2,1.4].
- Begruendung: Gewinner aus Session 8 lag am unteren Rand (1.2), cbf war
  niedrig (0.3-0.6%) -> Spielraum nach unten. Totes oberes Ende (1.6-2.0, nie
  Gewinner) raus. Optimum am Rand MUSS gebracketet werden -> falls 0.6 gewinnt,
  weiter runter (aber nicht < 0.5 wegen Chain-Breaks).

Finale Defaults fuer den Einmal-Tuninglauf (rock-solid)
- budget_s 600 -> 800 (groesserer Split passt rein, kein Skip).
- num_final 10 -> 5: Bestaetigung; read-level p_gs ueber tausende reads ist mit
  5 Runs stabil, 10 unnoetig.
- runs_per_trial 3 -> 5: WICHTIG - die Parameter-ENTSCHEIDUNG faellt im Scan
  (Phase 1), nicht in der Bestaetigung. Mehr Runs dorthin verschieben (statt in
  num_final) macht die Entscheidung robuster. QPU bleibt im Budget (~6 min real).

TRAIN/TEST von 3/3 auf 4/6 erweitert
- TRAIN (4): 4x4_v1, 6x6_v6, 5x5_v5, 6x6_v5. TEST (6): 5x5_v1, 6x6_v4,
  5x5_v4, 5x5_v3, 6x6_v13, 6x6_v3. Disjunkt, Groessen gemischt.
- Asymmetrie begruendet: TRAIN multipliziert den Scan (n_configs x n_train),
  TEST nur die Final-Phase -> TEST ist ~Groessenordnung billiger. Darum TRAIN
  klein halten (Schwerpunkt leicht/mittel, wo cs/anneal die Metrik bewegen),
  TEST grosszuegig (volles Haerte-Spektrum inkl. hart, fuer die Generalisierungs-
  Aussage UND das Versagensregime).
- Methodik fuer die BA: einzelner stratifizierter Split statt Cross-Validation,
  weil CV bei QPU-Kosten zu teuer waere -> als Limitation EXPLIZIT nennen
  (keine Schwaeche, sondern Randbedingung). Coordinate-Descent = lokaler
  Optimierer, cs x anneal-Kopplung via Refine-Runde abgefangen.

Annealing-Zeit: NICHT als f(Instanzgroesse) tunen
- Diskutiert: optimale Anneal-Zeit haengt am minimalen Spektral-Gap, der nur
  LOSE mit der Groesse korreliert (Haerte != Groesse, vgl. Audit Session 7).
  Zudem ist anneal kein Skalar (Mix aus Std-Zeiten + Pause-Schedules) -> eine
  Funktion f(Groesse) waere der falsche Funktionstyp. Die per-Instanz-
  Anneal-Kurve liegt ohnehin schon in search_history -> bei Bedarf post-hoc
  gegen einen Haerte-Proxy auftragen (0 QPU, keine Pipeline-Aenderung). Config
  bleibt EIN globaler Wert (sauberere Generalisierungs-Story).


Edge-Fork: qa_tuning_edge (1:1-Fork von cell)
- Neues Experiment experiments/analyses/qa_tuning_edge/ (run.py, tune_penalties.py,
  run_all.py). run.py identische Tuning-Mechanik, nur ENCODING="edge",
  DEFAULT_PENALTY (1,1,0), Output results/qa_tuning_edge/. resid-Fallback
  ergaenzt fuer theo_min=0 (Edge-Grundzustand hat Energie 0 -> nicht normieren,
  rohe Residual-Energie).
- Verifiziert: der QA-Sampling-Kern (src/qa/sampling.solve_run_penalty,
  run_sample, seed_initial_state; src/qubo/cegar.cycle_no_good_vars) ist
  VOLLSTAENDIG encoding-aware (dispatcht ueberall auf encoding) -> ein
  ENCODING-Flip reicht end-to-end, kein weiterer Eingriff noetig.
- Edge nutzt bewusst DIESELBEN TRAIN/TEST-Instanzen wie cell (fairer
  Cell-vs-Edge-Vergleich auf identischen Puzzles). Haerte-Labels sind aber
  cell-abgeleitet; Edge ist dichter -> echte Edge-Haerte via instance_audit_edge
  pruefen.
- instance_audit -> instance_audit_cell umbenannt (Ordner + results/, Pfade/
  Namen im Code). Neu instance_audit_edge (ENCODING=edge, qubo_edge,
  Penalty A=1/B=1, Output results/instance_audit_edge/).


WICHTIG - Mathematische Schranken-Korrektur (mit Betreuer geklaert)
- H_cover (Gewicht A): minimale Verletzung = 1. H_deg (Gewicht B): MAXIMALE
  lokale Verletzung = 9 (Terminal d=1 mit 4 Nachbarn gleicher Farbe:
  (4-1)^2=9). Lokale Dominanz -> A*1 > B*9 -> A/B > 9. Die im Code/Doku
  stehende Schranke A>2B war ZU LOCKER ("2" ist falsch als max. Grad-Strafe).
- ABER entscheidende Praezisierung: ALLE Cell-Penalty-Terme sind >=0, und eine
  gueltige Loesung macht sie alle =0 (Energie 0). Damit ist die gueltige Loesung
  fuer JEDE A,B>0 ein globales Minimum - SOFERN M>4B (sonst drueckt das
  Rosenberg-Aux die Energie KUENSTLICH unter 0 = "Cheat"). Folge: A/B>9 ist
  KEINE Grundzustands-Bedingung, sondern eine LANDSCHAFTS-/Anregungs-Bedingung
  (verhindert, dass ein lokaler Zug Coverage gegen Grad eintauscht; haelt die
  angeregten Zustaende "bedeckt aber Grad-falsch" = reparierbar statt
  "unbedeckt"). Beleg: A=3/B=1 (Ratio 3 << 9) loest empirisch -> A/B>9 ist
  nicht hart noetig.
- Die EINZIGE harte Korrektheits-Schranke ist M > 4B (Rosenberg-Exaktheit).
  Cycles via CEGAR sind davon unabhaengig (P>0 genuegt, keine obere Schranke,
  da ein Zyklus H_cover=H_deg=0 hat -> jedes P>0 hebt ihn ueber die gueltige
  Loesung). Groessen-Unabhaengigkeit: der max. Nachbarschaftsgrad im Gitter ist
  immer <=4 -> die 9 (und damit die Schranke) skaliert NICHT mit n.
- Reinterpretation Session 2: das Versagen bei A=4/B=2/M=5 lag an M=5 < 4B=8
  (M-Bound verletzt -> Aux-Cheat), NICHT am A/B-Verhaeltnis wie die Doku
  damals vermutete.
- Edge: H_deg(A) + H_col(B), beide >=0 und =0 an gueltiger Loesung, KEIN M
  (kein Rosenberg). -> jede A,B>0 macht die gueltige Loesung zum Grundzustand;
  keine Untergrenze, nur das Verhaeltnis A:B formt die Landschaft.


Penalty-Tuning umgebaut: analytische Schranke RAUS -> SA-Grid-Sweep
- tune_penalties.py (cell + edge) komplett umgestellt: keine analytische
  Herleitung (F1/Lucas) mehr, stattdessen reiner Grid-Sweep mit SA (0 QPU).
- Cell-Grid: A=[1,2,4,9,12,20] x B=[1,2,4] x M=[1,4,5,8,12] = 90 Combos.
- Edge-Grid: A=[0.5,1,2,3,4,6,8,12] x B=[1,2,4] = 24 Combos (M=0).
- 3 feste Instanzen (4x4_v1, 5x5_v1, 6x6_v6), gemittelt -> EIN gemeinsamer
  Parametersatz (Penalty ist instanz-unabhaengig, max Grad <=4). Nicht pro
  Instanz separat.
- Auswahl: nur Combos mit hit_ground=True auf ALLEN 3 Instanzen -> davon
  groesster mittlerer NORMIERTER Gap (Gap/coupling_range, ICE-relevant).
  Bound-Verletzer bleiben in der Tabelle (empirischer Beleg), gewinnen nie.
- hit_ground ROBUST neu definiert: "SA findet eine ECHT gueltige Loesung auf
  theo_min-Niveau" (best_valid_e <= theo_min+eps). Faengt den M<4B-Aux-Cheat
  ab (dort taeuscht der Cheat sonst einen niedrigen Grundzustand vor).

Ergebnis Cell (90 Combos x 3, SA 1000x1000): A=2 / B=1 / M=4
- 3/3 gueltig, mean_gap 27.38% (Sieger).
- M=4 = 4B EXAKT (Grenze, nicht strikt >4B). BEWUSST behalten:
  (a) der Verifier (verify + find_cycles) prueft jede Loesung auf
  Encoding-Ebene -> ein ungueltiger Grundzustand wird NIE als gueltig
  akzeptiert (Korrektheit unabhaengig von M);
  (b) M=4 hatte empirisch den GROESSEREN Gap UND die hoehere SA-Erfolgsrate
  (35.3% vs 20.2% bei M=5). Die "Boundary-Gefahr" materialisierte sich nicht.
- Empirischer Beleg des M-Bounds: ALLE M<4B-Combos -> 0/3 hit_ground, stark
  negative Gaps. (Strikte Alternative waere A=2/B=1/M=5, gap 22.70%.)

Ergebnis Edge (24 Combos x 3, SA 1000x1000): A=1 / B=1 (M=0)
- 3/3 gueltig, mean_gap 33.33% (balanciert 1:1 gewinnt; Skalen 2:2/4:4 gleich).
- ALLE 24 Combos 3/3 gueltig -> bestaetigt: bei Edge ist jede A,B>0 ein
  gueltiger Grundzustand, nur der Gap (Findbarkeit) unterscheidet sich.
- best_penalty.json fuer beide geschrieben (cell 2/1/4, edge 1/1/0).

Per-Instanz-Logging ergaenzt (noch NICHT gelaufen)
- grid_results speichert jetzt pro Combo die per-Instanz-Werte (gap/hit_ground/
  success); am Ende Ausgabe "individuell bester Combo je Instanz vs. globaler
  Gewinner" -> belegt die Instanz-Unabhaengigkeit der Penalty empirisch.
  Auf Wunsch noch auszufuehren (0 QPU).


QPU-Verbrauch Session 9
- 0 us. Alles klassisch: Code-Cleanup, beide SA-Grid-Sweeps, Edge-Fork-
  Smoke-Test, instance_audit-Umbau. Budget-Stand unveraendert (~905s/3600s).

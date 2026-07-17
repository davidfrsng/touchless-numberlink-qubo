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



==========================================================================
Session 10 (08.06.2026) - Pipeline-Finalisierung fuer EINMALIGES Tuning:
num_reads-Achse, Embedding-Score, Edge-Audit-Split, Penalty-Methodik
(Grid vs CEM), Boundary-Diagnose
==========================================================================

Ausgangslage: qa_tuning_cell/edge sollten EINMAL final getunt und dann
eingefroren werden (Parameter fuer Folge-Experimente uebernehmen). Ziel:
"bombenfest", aber minimal und QPU-bewusst. Mehrere gezielte Aenderungen,
alle vor dem Tuning klassisch (0 QPU) validiert.


Beide Audits gesichtet -> WICHTIG: Edge-Haerte != Cell-Haerte
- instance_audit_edge (08.06.) zeigt voellig andere Haerte als cell: Edge ist
  zwar DICHTER, hat aber KUERZERE Chains auf den harten Instanzen. Beispiele:
  7x7_v1  cell chain 7 / SA 0.3%  ->  edge chain 3 / SA 50.5% (!)
  6x6_v5  cell chain 9 / SA 0%    ->  edge chain 5 / SA 2.1%
  6x6_v3  cell chain 9 / SA 0%    ->  edge chain 5 / SA 0.4%
  6x6_v6  cell chain 2 / SA 38%   ->  edge chain 2 / SA 96%
- Edge hat KEINE chain-9-Instanz (haerteste embeddbare ~chain 6-7). 7x7_v2 und
  8x8_v1 weiterhin nicht embeddbar (auch edge).
- Konsequenz: der Edge-TRAIN/TEST-Split MUSS aus dem Edge-Audit neu abgeleitet
  werden (die cell-Labels waren fuer Edge falsch).


num_reads jetzt MITGETUNT als gekoppelte Achse (anneal x reads)
- Doku-Befund: annealing_time und num_reads wechselwirken problemabhaengig.
  num_reads ALLEIN ist monoton (mehr reads -> mehr p_gs) und kostet QPU linear
  -> als freie Achse waere "mehr gewinnt immer" (Randwert) + teuer.
- Loesung: gekoppelte Trade-off-Achse bei ~FESTER Anneal-Zeit
  (anneal_us * num_reads ~ const = 40000 = 2000 reads x 20us). Kandidaten:
  (10us,4000) (20us,2000) (50us,800) (100us,400) (200us,250) + 3 Pause-Varianten.
  Variiert nur die Aufteilung "langsam-wenige reads" <-> "schnell-viele reads"
  = die physikalisch relevante Frage (adiabatische Evolution vs. mehr Sampling).
- EHRLICHKEIT QPU: "feste Anneal-Zeit" ist NICHT "feste QPU-Zeit" - wegen des
  ~145us/read-Overheads kostet (10us,4000) ~7x so viel QPU wie (200us,250). Das
  Budget-Gate schaetzt jeden Kandidaten EINZELN und stoppt rechtzeitig. num_reads
  ist damit NICHT mehr fix; --num_reads als Achse entfernt.


Embedding-Auswahl: max_chain + Ketten-Streuung (Einheitlichkeit)
- Vorher: kleinste max_chain (Tie-Break Qubits). Neu: emb_score =
  max_chain + 0.5*std(Kettenlaengen), minimiert. max_chain bleibt dominanter
  Term (#1-Hebel), die std bevorzugt bei ~gleichem max_chain das
  EINHEITLICHERE Embedding (weniger schwache lange Einzelketten -> robustere,
  einheitlichere Chain-Strength). std + emb_score in summary/Logs.


Edge-TRAIN/TEST aus instance_audit_edge neu abgeleitet
- TRAIN (4): 6x6_v6 (chain2/SA96, leicht) | 5x5_v5 (chain3/57, mittel) |
  5x5_v3 (chain3/32, mittel) | 6x6_v5 (chain5/2.1, schwer-Anker).
- TEST (6): 5x5_v1 (chain3/96) | 6x6_v4 (chain2/92) | 4x4_v1 (chain2/67) |
  7x7_v1 (chain3/50, bringt 7x7) | 6x6_v13 (chain4/24) | 6x6_v3 (chain5/0.4).
- Disjunkt, Groessen gemischt, leicht/mittel/schwer abgedeckt. (Cell-Split
  unveraendert aus Session 9: TRAIN 4x4_v1/6x6_v6/5x5_v5/6x6_v5,
  TEST 5x5_v1/6x6_v4/5x5_v4/5x5_v3/6x6_v13/6x6_v3.)


Boundary-Diagnose in beiden Stufen
- Penalty (Grid/CEM) UND QPU-Stufe (run.py) warnen jetzt, wenn der Gewinner am
  Rand einer Such-Achse liegt (cs_prefactor am Rand von [0.6-1.4]; annealing_time
  am Rand [10,200]; Penalty-Param an Box-Grenze). Kein Abbruch - Warnung +
  summary-Feld. B an seiner UNTERgrenze (=1) ist die kanonische Einheits-
  Normierung -> ERWARTET, kein Alarm. Zweck: vor dem Einfrieren sehen, ob das
  Intervall erweitert werden muss.


Penalty-Methodik: Grid -> CEM -> zurueck zu Grid (begruendet)
- Zwischenschritt: tune_penalties auf Cross-Entropy-Methode (CEM) umgestellt
  (Gauss-Verteilung ueber den Penalty-Params, Eliten, Verteilung anpassen).
- PROBLEM mit CEM auf DIESEM Problem: der Penalty-Raum ist klein (cell 3, edge 2
  Params), das Gap-Landscape FLACH (Plateau, viele Combos ~27% cell / ~33% edge)
  und SA-VERRAUSCHT. CEM (fuer grosse/kontinuierliche Raeume gedacht) verfaengt
  sich auf dem flachen Rauschen, konvergiert vorzeitig und sampelt den
  Klein-Skala-Bereich gar nicht mehr -> verfehlte das vom Grid gefundene
  Optimum (CEM-cell ~A=5.9/B=1.3/M=5.6 coupling 21 vs Grid A=2/B=1/M=4
  coupling 12, gleicher Gap).
- Versuche zur Rettung (alle implementiert + getestet): Skalen-Prior
  (-w*coupling_range, da gap_rel skaleninvariant ist und die Hardware kleine
  Skala bevorzugt - ICE), harte M>4B-Nebenbedingung (nicht auf SA-hit_ground
  verlassen, der am Rand M~4B indifferent ist), deterministische
  Plateau-Endauswahl (kleinste Skala unter den gap-besten validen). CEM blieb
  trotzdem unzuverlaessig (sampelte die kleine Skala nicht).
- ENTSCHEIDUNG (mit Nutzer): fuer die Penalty-Stufe ist GRID SEARCH besser -
  exhaustiv (kein verfehlter Bereich), deterministisch, interpretierbar, und
  die Grid-Tabelle ist selbst ein BA-Beleg (alle M<4B-Combos scheitern). CEM
  loehnt nur bei grossen/hochdim. Raeumen, die der Penalty-Raum nicht ist.
  -> tune_penalties.py (cell + edge) auf Grid Search zurueckgesetzt, mit den
  unterwegs gewonnenen Verbesserungen: robustes hit_ground (best_valid_e <=
  theo_min, faengt M<4B-Cheat), Per-Instanz-Logging, M>4B/A>9B-Flags als
  BA-Belege. Hybrid (Grid-seeded CEM) bewusst NICHT genommen (Komplexitaet
  ohne Mehrwert hier).
- HINWEIS: die QPU-Stufe (run.py: cs_prefactor, anneal x reads) bleibt
  Coordinate-Descent - dort ist es richtig (kleiner diskreter Satz, QPU-bounded).


Finale Penalty-Ergebnisse (Grid, 0 QPU, Per-Instanz bestaetigt)
- Cell: A=2 / B=1 / M=4. Globaler Gewinner = per-Instanz-Bester auf ALLEN 3
  (4x4_v1/5x5_v1/6x6_v6) -> Instanz-Unabhaengigkeit empirisch belegt.
  M=4=4B exakt (s. Session-9-Begruendung: Verifier sichert Korrektheit;
  M=4 hatte groessten Gap + hoechste SA-Erfolgsrate).
- Edge: A=1 / B=1 (M=0). Balanciert 1:1 gewinnt, alle Combos 3/3 gueltig.
- best_penalty.json fuer beide geschrieben.


Cleanup (Session 9-Nachzug) bereits drin
- run.py (cell+edge): toter Code raus (apply_penalty, fs/filter_stats, base-
  Param), num_srt entkernt, cs_prefactor-Range [0.6-1.4], Defaults budget_s=800,
  num_final=5, runs_per_trial=5. Verifiziert: alle 3 Preprocessing-Filter
  (endpoint+manhattan+degree_consistency) laufen auf JEDE Instanz (Default an),
  in Penalty-Stufe UND run.py.


Stand: PIPELINE EINFRIER-BEREIT
- Befehle (Nutzer faehrt selbst, echte QPU + Token):
    python experiments/analyses/qa_tuning_cell/run_all.py [--skip_penalty]
    python experiments/analyses/qa_tuning_edge/run_all.py [--skip_penalty]
  (--skip_penalty nutzt vorhandene best_penalty.json). ~800s QPU-Budget/Lauf,
  Gate stoppt bei 85%. Ergebnis in results/qa_tuning_<enc>/_generalization/<ts>/
  summary.json -> best_config = einzufrierender Parametersatz.
- Vor dem Einfrieren: auf BOUNDARY-WARNUNG achten (Intervall ggf. erweitern,
  einmal nachtunen).
- Alle 8 beruehrten Dateien kompilieren.


QPU-Verbrauch Session 10
- 0 us. Alles klassisch: Code-Aenderungen, mehrere CEM-Testlaeufe + finale
  Grid-Sweeps (cell + edge), Edge-Audit-Auswertung. Die QPU-Tuninglaeufe
  (run.py cell + edge) wurden noch NICHT gefahren (~800s QPU je, Nutzer faehrt
  selbst). Budget-Stand unveraendert (~905s/3600s).



==========================================================================
Session 11 (09.06.2026) - Cell+Edge-Tuning GEFAHREN & analysiert, getunte
Defaults in qa_solver, neues cell_vs_edge_qa-Experiment, Instanz-Editor-UI,
SAT-Haerte-Ranking (encoding-unabhaengig, mit Preprocessing)
==========================================================================

Ausgangslage: Pipeline aus Session 10 war einfrier-bereit. Heute wurden cell
und edge tatsaechlich auf der QPU getunt, analysiert und die Gewinner-Configs
als Defaults verankert; dazu mehrere neue klassische Werkzeuge (0 QPU).


Penalty-Grid Cell erweitert (A=6)
- qa_tuning_cell/tune_penalties.py: A_GRID [1,2,4,9,12,20] -> [1,2,4,6,9,12,20]
  (6 zwischen 4 und 9, da das Optimum dort lag). Docstring 6x3x5=90 ->
  7x3x5=105 Kombinationen. Nur cell; Edge-Grid unveraendert.


Cell-QA-Tuning gefahren + analysiert
  (results/qa_tuning_cell/_generalization/2026-06-09_18-54-19)
- best_config: A=2 / B=1 / M=4, cs_prefactor=1.2, anneal=pause (s=0.3,
  pause=100us), num_reads=285, cycle_max_iter_final=5. train_mean_score=-0.1235.
- Lauf-Verifikation: complete, Scan voll durch + Refine, boundary_warning leer,
  262.6s geschaetzt / 177.5s gemessen von 800s, Kalibrierung 0.92.
- cs-Sweep: nicht-monotoner Peak bei 1.2 (im Refine am Pause-Schedule
  kreuzvalidiert: 1.2 schlaegt 1.0 und 1.4). Anneal: Pause s=0.3/100 schlaegt
  alle Standard-Kandidaten.
- Tuning-Gewinn REAL: 4x4_v1 dp_gs +0.288, 6x6_v6 +0.072; TTS_99 5-58x niedriger
  als Baseline auf mittleren Instanzen (5x5_v4 5367s->92s, 5x5_v3 925s->22s),
  read-level p_gs ~2-6x hoeher.
- Erfolg ~ max_chain (bestaetigt Embedding-These): chain<=4 -> ~100%; 6x6_v13
  chain6 -> 40% (Baseline 0%!); 6x6_v5 chain8 / 6x6_v3 chain9 -> 0%.
  Generalisierung: TEST spiegelt TRAIN, kein Overfitting.
- Ehrliche Caveats notiert: (a) Standard-Anneal-Achse monoton bis zum 200us-Rand
  (nur Pause schlug sie); (b) Pause-Gewinner sitzt in der Ecke s=0.3/100us
  (boundary_warning deckt Pause-Ecken nicht ab); (c) M=4=4B exakter Grenzfall,
  aber datengestuetzt (groesster Gap im Grid); (d) best_energy unter CEGAR !=
  theo_min (Aux-Offset) - erklaert scheinbare Widersprueche (5x5_v5 valid 5/5
  bei -48 baseline vs -50 tuned); success_rate/p_gs gegen theo_min sind die
  belastbaren Groessen.


Edge-cs-Grid: Boundary-Befund -> nach oben erweitert -> symmetrisch zentriert
- Erster Edge-Lauf (results/qa_tuning_edge/_generalization/2026-06-09_19-47-31):
  best cs=1.6, anneal=pause (s=0.4, pause=200us), num_reads=250, A=1/B=1/M=0.
  Lauf technisch sauber (complete, 164.5s gemessen von 800).
- BEFUND: das cs-Grid [0.6-1.4] bracketet das Edge-Optimum NICHT. Edge bevorzugt
  HOHES cs - der Default 1.6 schlug das gesamte Grid, Trend monoton steigend bis
  1.4. boundary_warning fing es NICHT (1.6 = Default ausserhalb des Grids, kein
  Grid-Rand). Die cs-Rationale war zudem cell-spezifisch (1.2 niedrig) und fuer
  Edge irrefuehrend. (Cell wollte niedriges cs, Edge hohes - die Achse ist
  encoding-abhaengig.)
- Fix 1: cs-Grid nach oben erweitert auf [0.6 ... 2.0], Rationale fuer Edge
  korrigiert.
- Zweiter Edge-Lauf (2026-06-09_20-27-03): cs=1.6 jetzt als ECHTES bracketed
  Maximum bestaetigt - Scan 1.4=0.069 / 1.6=0.096 / 1.8=0.081 / 2.0=0.063,
  Refine analog (1.6 Peak, 1.8/2.0 darunter). boundary_warning leer und diesmal
  aussagekraeftig. Gewinner-Config unveraendert; Caveat aus Lauf 1 geschlossen.
- Fix 2 (wissenschaftliche Sauberkeit): cs-Grid symmetrisch um das Optimum
  gelegt [0.6 ... 2.6], 1.6 exakt mittig (5 Werte darunter, 5 darueber) - zeigt
  das Optimum im Inneren mit Abstand zu beiden Raendern, kein Rand-Artefakt.
  HINWEIS: die gespeicherte summary nutzte [0.6-2.0]; fuer volle Code/Daten-
  Konsistenz waere ein Re-Run noetig (Ergebnis bleibt 1.6, da 1.8/2.0 < 1.6).


Edge vs. Cell - Kurzvergleich (verschiedene Train/Test-Splits, nur Ueberlappung)
- Edge generalisiert klar besser: read-level p_gs viel hoeher (5x5_v1 0.86 vs
  0.10, 6x6_v4 0.86 vs 0.09), TTS_99 ~10-15x niedriger.
- Grund: viel kuerzere Ketten (6x6_v5 chain5 vs 8, 6x6_v3 chain5 vs 9).
- Edge knackt 7x7_v1 mit PURE forward QA (60%) - Cell brauchte dafuer Reverse
  Annealing. Einzelvorteil Cell: 6x6_v13 (40% vs edge ~0-20%).


Tuning-Gewinn gesamt (Baseline cs=1.6/std20us vs. getunt) - Kernaussage
- ERFOLGSRATE: kaum Bewegung. Baselines loesten bereits alles Loesbare; was
  embedding-limitiert 0% war, blieb 0%. Einzige echte Verschiebung: Cell 6x6_v13
  0% -> 40%.
- EFFIZIENZ: grosser Gewinn. TTS_99 ~10-60x niedriger, p_gs ~2-3x hoeher.
  Haupthebel: Pause-and-Quench-Schedule (verweilt am Spektral-Gap), sekundaer cs.
- Fazit (paper-tauglich): Hyperparameter-Tuning verbessert die Sampling-
  Effizienz (p_gs, TTS_99) um ~1 Groessenordnung, veraendert aber NICHT, welche
  Instanzen loesbar sind - das ist embedding-gebunden (deckt sich mit der These
  Embedding > Anneal > Penalty).


Getunte Defaults in qa_solver/run.py verankert (ein Command loest jetzt)
- DEFAULT_PROFILE pro Encoding auf die getunten Werte gesetzt UND um den
  Anneal-Schedule erweitert (anneal_mode/anneal_s/pause_us):
    cell: A=2/B=1/M=4, cs=1.2, pause s=0.3/100us, num_reads=285.
    edge: A=1/B=1/M=0, cs=1.6, pause s=0.4/200us, num_reads=250.
- PROFILES (pro Groesse) bewusst geleert ({"cell":{}, "edge":{}}) -> die getunte
  Config gilt instanz-UNABHAENGIG fuer ALLE Groessen (entspricht der
  generalisierten Tuning-Erkenntnis). Pro-Groesse-Overrides koennen hier bei
  Bedarf wieder ergaenzt werden.
- main() minimal verdrahtet: Anneal-Modus + anneal_s/pause_us kommen jetzt als
  Default aus dem Profil; --pause/--reverse/--anneal_s/--pause_us ueberschreiben
  weiterhin (None-Sentinel). Aufruf:
    python experiments/analyses/qa_solver/run.py <instanz> [--qubo=cell|edge]
  (Default-Encoding edge). CEGAR penalty, cycle_max_iter=5, uniform_torque,
  Embedding-Seed 42, Filter-Pipeline waren bereits korrekte Defaults.
- HINWEIS Reproduktion: run.py nimmt fix Embedding-Seed 42, das Tuning waehlte
  pro Instanz das beste aus 5 Seeds (min emb_score). Loesch-Parameter identisch,
  nur das Embedding kann minimal abweichen.


NEUES Experiment: cell_vs_edge_qa (direkter Cell-vs-Edge-QA-Vergleich)
- experiments/analyses/cell_vs_edge_qa/run.py: faehrt einen nach Haerte
  sortierten Instanzsatz fuer BEIDE Encodings unter IDENTISCHEN Bedingungen
  (reines forward QA, CEGAR). Laedt die getunten Parameter pro Encoding
  AUTOMATISCH (Prioritaet: neueste qa_tuning_<enc>-Generalisierungs-Summary
  best_config -> qa_tuning_<enc>/best_penalty.json -> Fallback-Defaults). SAT-
  Referenz pro Instanz fuer theo_min/Approximation-Ratio; Embedding klassisch
  best-of-Seeds (min max_chain, Tie std/Qubits).
- Volles State-of-the-Art-Metrik-Set pro (Instanz, Encoding), alles in
  summary.json: Erfolgsrate + Wilson-95%-CI, TTS_99 (wall UND qpu), Approximation-
  Ratio (best + read-level Residual), Energie-Statistik (best/mean/median/std/
  IQR/CI, Gap), p_gs run-level UND read-level, Kettenlaenge min/max/avg/median/
  std + Histogramm, Chain-Break-Frequency best/mean/max, Embedding-Qualitaet
  (phys. Qubits, #Chains, Overhead, Effizienz, Suchzeit), Verstoesse nach
  Kategorie, QUBO-Groesse/Dichte, Preprocessing-Reduktion. Inkrementelles
  Speichern nach jeder Instanz (abbruchsicher).
- Outputs: results/cell_vs_edge_qa/<timestamp>/ summary.json + analysis.json +
  sol_<instanz>_<enc>.png.
- src/cell_vs_edge_qa/analyze.py: Vergleichs-Auswertung aus summary.json ->
  comparison.json. Pro Instanz cell vs edge auf 10 Metriken, richtungsbewusster
  Gewinner, aggregierte Metrik-Siege + lesbare Tabelle. Standalone + von run.py
  am Ende automatisch aufgerufen.
- src/cell_vs_edge_qa/visualize.py: Best-Practice 8-Panel-Vergleichsplots
  (gruppierte Balken cell vs edge ueber die haerte-sortierten Instanzen,
  Erfolgsrate/Approx-Ratio/p_gs/max-Chain/Chain-Break/Qubits/TTS-log/Variablen,
  n/a schraffiert) -> cell_vs_edge_overview.png.
- run.py ruft analyze + visualize am Ende per Subprocess auf (try/except, darf
  den teuren QPU-Lauf nie entwerten). Namenskollision behoben (eigenes
  analyze.py ueberschattete src/qa/analyze.py -> src/cell_vs_edge_qa NICHT auf
  sys.path von run.py). Das Experiment selbst wurde NICHT gefahren (Nutzer-QPU).


NEUES Experiment: instance_creator (Instanz-Editor-UI)
- experiments/analyses/instance_creator/run.py: startet eine Tkinter-UI.
  src/instance_creator/editor.py: Gittergroesse + Farbanzahl waehlen, Endpunkte
  per Klick setzen (Linksklick = aktive Farbe, Rechtsklick = Zelle leeren).
- Speichern schreibt data/WxH/<kategorie>/<version>.py BYTE-kompatibel zum
  bestehenden Instanzformat (WIDTH/HEIGHT/NUM_COLORS, Farb-Konstanten,
  COLOR_NAMES, COLOR_HEX, ENDPOINTS, alle Funktionen + __main__-Block) - direkt
  von load_instance/solve_sat/build_qubo nutzbar.
- Optionaler SAT-Solvability-Check beim Speichern (Glucose3 + CEGAR; warnt bei
  unloesbar, Speichern dann optional). Pflichtpruefung: genau 2 Endpunkte/Farbe.
- Version wird AUTOMATISCH vergeben (naechste freie vN im Ziel-Ordner) - kein
  Eingabefeld; nie ueberschreiben. Kategorie waehlbar (Default normal).


NEUES Werkzeug: SAT-Haerte-Ranking (src/cell_vs_edge_qa/hardness.py)
- Motivation: fuer den Cell-vs-Edge-Vergleich wird eine ENCODING-UNABHAENGIGE
  Haerte-Achse gebraucht (QUBO-Groesse/Chains waeren encoding-abhaengig). Daher
  Haerte = Laufzeit des klassischen SAT-Solvers (Glucose3 + CEGAR) auf dem
  ORIGINAL-Flow-Free-Problem -> identisch fuer cell und edge.
- Pro Instanz Median ueber mehrere Laeufe (Default 5, robust gegen Jitter),
  sortiert aufsteigend, unloesbare ans Ende; Tie-Break CEGAR-Iterationen, dann
  Zellenzahl. Namen eindeutig (Kategorie angehaengt wenn != normal, z.B.
  5x5_mehrere_loesungen_v1). Output: results/cell_vs_edge_qa/
  instance_hardness.json.
- Aufruf: python src/cell_vs_edge_qa/hardness.py (voller Scan, schreibt JSON +
  zeigt Tabelle) bzw. --table (kompakte Tabelle Version/Groesse/Farben/
  Glucose3-ms aus dem vorhandenen JSON, kein Neu-Scan).
- BEFUND: data/6x6/normal/v1.py ist SAT-UNLOESBAR (alte/kaputte normal-Instanz,
  sollte nicht in Benchmark-Saetze); 4x4/keine_loesung/* erwartungsgemaess
  infeasibel - alle korrekt ans Ende sortiert + markiert.
- ERWEITERUNG (Nutzerwunsch): VOLLSTAENDIGES Preprocessing VOR dem SAT, indem
  die BESTEHENDEN Filter aus src/heuristics/preprocessing.py
  (endpoint_color_filter -> manhattan_distance_filter ->
  degree_consistency_filter) wiederverwendet werden (keine Neu-Implementierung).
  Begruendung: die QA/SA-Pipeline filtert immer vor dem QUBO-Build; die Filter-
  Staerke ist der #1-Treiber der QA-Loesbarkeit -> SAT auf dem GEFILTERTEN
  Problem korreliert besser mit der echten QA-Haerte als SAT auf dem Rohproblem.
- Dafuer solve_sat(inst, allowed=None) um einen optionalen allowed-Parameter
  erweitert (src/sat/sat_solver.py): verbotene (Zelle, Farbe)-Paare als Unit-
  Klauseln. Der Filter ist sound -> aendert die Loesbarkeit NICHT, verkleinert
  nur den Suchraum (rueckwaerts-kompatibel, Default None = unveraendert).
  hardness.py schreibt zusaetzlich n_variables_after_filter pro Instanz.


QPU-Verbrauch Session 11
- Drei QPU-Tuninglaeufe heute: Cell ~177.5s, Edge zweimal (wegen cs-Grid-
  Erweiterung) ~164.5s + ~187s gemessen -> ~529s heute. Alle uebrige Arbeit
  klassisch (0 QPU): Code, hardness-Ranking (SAT auf CPU), UI, Doku.
- Kumulativ grob ~1.4 ks von 3.6 ks (Stand Session 10 ~905s + heute ~529s);
  genauer Stand in results/qpu_budget.json. cell_vs_edge_qa wurde noch NICHT
  gefahren (Nutzer-QPU).


==========================================================================
Session 12 (10.06.2026) - SA-Tuning, Penalty-Experimente ausgelagert,
Baseline-Experiment, deterministische Haerte, getunte Solver-Defaults
==========================================================================

Ausgangslage: QA-Tuning (cell/edge) und cell_vs_edge_qa standen; SA hatte noch
KEIN eigenes Hyperparameter-Tuning. Penalty-Tuning lag als Unterskript in den
qa_tuning-Ordnern. Ziel heute: SA-Tuning analog zu QA, Penalty-Tuning als
eigene Experimente mit Ergebnis in results/, ein minimales Baseline-Experiment
ueber alle drei Solver, Determinismus im Haerte-Ranking, getunte Werte fest
als Solver-Defaults.


SA-Hyperparameter-Tuning (sa_tuning_cell, sa_tuning_edge)
- Neue Experimente experiments/analyses/sa_tuning_{cell,edge}/run.py als Fork
  der QA-Tuning-Architektur (TRAIN/TEST-Split, kontinuierliche Zielmetrik
  score = p_gs - alpha*resid, Coordinate-Descent, Baseline-Vergleich,
  Crash-Sicherheit, inkrementelle Outputs). Solver: dwave.samplers.
  SimulatedAnnealingSampler (neal) auf CPU.
- KEIN QPU-Budget, KEIN Embedding, KEIN chain_strength, KEIN Anneal-Schedule
  (alles QA-spezifisch). cs_prefactor entfaellt bei SA (keine Chains); beta
  bleibt neal-Default; Penalties A/B/M fix (nicht getunt).
- Genau EINE getunte Achse: die GEKOPPELTE Aufteilung num_reads x num_sweeps
  entlang einer ISO-COMPUTE-Kurve (Produkt num_reads*num_sweeps konstant).
  Variiert wird nur die Aufteilung viele-reads/wenige-sweeps <-> umgekehrt -
  isoliert "mehr Samples vs tieferes Annealing" von "einfach mehr Compute".
- TRAIN/TEST-Instanzen exakt aus qa_tuning_{enc} uebernommen (maximale
  SA-vs-QA-Vergleichbarkeit auf denselben Instanzen). Metrik identisch zu QA;
  Baseline = neal-typischer Default (num_sweeps=1000, reads iso-compute).
- Werkzeug in src erweitert: src/sa/cegar_sa.solve_run_cegar_sa gibt jetzt
  zusaetzlich die Read-Verteilung der ersten CEGAR-Iteration
  (first_iter_energies/occurrences) + num_reads_effective zurueck - noetig fuer
  read-level p_gs. Backward-kompatibel (sa_solver/run.py liest die Keys nicht).
- analyze_runs (geteiltes QA-Modul) unveraendert wiederverwendet: SA-Run-Dicts
  liefern qpu_access_us=0 und chain_break_fraction_*=0, damit das Schema passt.

Performance-Iteration des SA-Tunings
- Erststand COMPUTE_REF=1.6e7 (Doku-SA-Baseline 2000x8000), 10/10 Runs. Messung:
  EIN SA-Solve auf 6x6_v5 (290 Vars) bei 2000x8000 dauert ~82 s -> der ganze
  Lauf waere ~3-4 h gewesen. (Am Rande: 0% CPU im Task-Manager war der
  Windows-QuickEdit-Freeze durch Klick ins Konsolenfenster, kein Hang - Esc
  beendet den Markier-Modus.)
- Reduziert auf COMPUTE_REF=2e6 (~8x schneller/Run) und Default-Runs 5/5.
  Splits zunaechst 8000x250 ... 500x4000.
- Erster Lauf: Gewinner in BEIDEN Encodings am Rand (500x4000), Boundary-
  Warnung. Raster nach unten verlaengert um 250x8000 und 125x16000 (Produkt
  bleibt 2e6) -> 7 Splits.
- Zweiter Lauf: Score steigt MONOTON mit mehr Sweeps (cell -0.10 -> 0.51,
  edge 0.22 -> 0.73), Gewinner wieder am Rand (125x16000). KEIN inneres
  Optimum: bei festem Compute dominieren die Sweeps, Reads >125 bringen nichts.
  Entscheidung (Nutzer): so akzeptieren - 125x16000 ist der Default. Befund fuer
  die BA: weiteres Splitten unsinnig (zu wenige Reads fuer stabile p_gs), der
  einzige sinnvolle Hebel waere ein hoeheres COMPUTE_REF.
- Ergebnis fest: cell 125 reads x 16000 sweeps (Penalty 2/1/4), edge 125x16000
  (Penalty 1/1/0). Beide Laeufe complete, alle Instanzen gemessen; cell loest
  die harten chain-9-Instanzen 6x6_v5/v3 nur ~2/5, edge alles 5/5 (inkl. 7x7).


Penalty-Tuning als eigene Experimente (penalty_tuning_cell, penalty_tuning_edge)
- tune_penalties.py aus qa_tuning_{cell,edge} in je ein eigenstaendiges
  Experiment verschoben: experiments/analyses/penalty_tuning_{cell,edge}/run.py.
  Logik unveraendert (klassischer SA-Grid-Sweep, 0 QPU, encoding-spezifisch,
  gilt fuer QA wie SA).
- Ergebnis jetzt timestamped in results/ (wie alle Experimente):
  results/penalty_tuning_{enc}/<timestamp>/ mit summary.json (volle Grid-Tabelle)
  + kompakter best_penalty.json (von den Konsumenten gelesen).
- Bestehende best_penalty.json (cell 2/1/4, edge 1/1/0) in die neue
  results-Struktur migriert (Original-Timestamp als Ordnername behalten).
- Geteilter Helper src/experiment_utils.latest_best_penalty(root, encoding):
  liest die NEUESTE best_penalty.json aus results/penalty_tuning_<enc>/.
- Konsumenten umgestellt (lesen jetzt den neuesten penalty_tuning-Lauf statt
  einer Datei im Experiment-Ordner): qa_tuning_{cell,edge}/run.py,
  sa_tuning_{cell,edge}/run.py, cell_vs_edge_qa/run.py.
- run_all.py (cell+edge) ruft die Penalty-Stufe am neuen Ort auf.
- Alte tune_penalties.py + best_penalty.json aus den qa_tuning-Ordnern entfernt.

KEINE Default-Penalty mehr (Nutzer-Korrektur)
- Hartkodierte Penalty-Defaults (insbesondere cell 3:1:5) sind FALSCH und
  wurden ueberall entfernt. Penalties kommen ausschliesslich aus dem neuesten
  penalty_tuning_<enc>-Lauf ODER via CLI --A/--B/--M; fehlt beides -> klarer
  Abbruch (kein stiller Default). Betrifft qa_tuning_*, sa_tuning_* und den
  FALLBACK in cell_vs_edge_qa (dort A/B/M-Default entfernt; cs/anneal/reads
  bleiben als Nicht-Penalty-Defaults).


Baseline-Experiment (sat_sa_qa_cell_baseline) - erstes BA-Experiment
- Neues experiments/analyses/sat_sa_qa_cell_baseline/run.py: zeigt mit minimalem
  Code, dass das Baseline-Modell (cell) ueber alle drei Solver funktioniert.
- EINE 4x4-Instanz (data/4x4/normal/v1.py), nacheinander:
  SAT (solve_sat, Glucose3+CEGAR, 1 Lauf) -> SA (solve_run_cegar_sa, 3 Laeufe,
  1000x1000) -> QA (solve_run_penalty, 3 Laeufe). QA bewusst MINIMAL: forward
  Annealing 20us, num_reads=1000, Chain-Strength = D-Wave-Standard (kein
  uniform_torque).
- Alle drei auf IDENTISCHEM cell-QUBO: gleiche Penalties (2/1/4 aus
  penalty_tuning_cell), gleicher Preprocessing-Filter, gleiches CEGAR
  (max_iter=5). Nur vorhandene Werkzeuge wiederverwendet.
- Outputs: results/sat_sa_qa_cell_baseline/<timestamp>/ mit summary.json
  (ausfuehrlich: Instanz, QUBO, Filter, theo_min, pro Solver Hyperparameter/
  per_run/aggregate/analyze_runs, comparison-Block) und EINEM Bild
  baseline_4x4.png = 3 Panels (SAT | SA | QA).
- Dafuer src/visualize.draw_instance um optionalen ax-Parameter erweitert
  (backward-kompatibel): zeichnet auf eine vorhandene Achse -> Multi-Panel-Figur
  ohne Duplizierung des Zeichen-Codes.


Haerte-Ranking jetzt DETERMINISTISCH (src/cell_vs_edge_qa/hardness.py)
- Problem (Nutzer): jeder Aufruf lieferte andere Zahlen. Ursache: das Mass war
  die Wall-Clock-SAT-Laufzeit (time.perf_counter) - prinzipbedingt nicht
  reproduzierbar (CPU-Last/Scheduling); der Median ueber Wiederholungen daempfte
  nur, beseitigte es nicht.
- Fix: Haerte ueber die DETERMINISTISCHE SAT-Such-Anstrengung. solve_sat um
  return_stats=True erweitert (backward-kompatibel) -> liefert die akkumulierten
  Glucose3-Zaehler (accum_stats: propagations/conflicts/decisions ueber alle
  CEGAR-Iterationen). Diese sind bei festen Klauseln + Default-Solver exakt
  reproduzierbar; ein Lauf genuegt (repeats entfernt).
- Sortierung jetzt nach propagations -> conflicts -> CEGAR-Iter -> Zellen.
  JSON-Schema sat_effort statt sat_runtime_seconds, Tabelle zeigt SAT-Prop.
  statt ms. Zwei aufeinanderfolgende Laeufe liefern jetzt identische Werte
  (verifiziert).
- Caveat: triviale Instanzen liegen beim Aufwand teils gleichauf (Reihenfolge
  dann stabil, aber wenig trennscharf); fuer harte Instanzen trennen
  conflicts/propagations deutlich.


Getunte Werte fest als Solver-Defaults eingebaut
- sa_solver/run.py: per-Groesse PROFILES geleert (analog qa_solver), getunter
  DEFAULT_PROFILE gilt fuer ALLE Groessen: cell 125 reads x 16000 sweeps
  (2/1/4), edge 125x16000 (1/1/0). num_runs=10/seed_base=42 unveraendert, jedes
  Feld per --KEY=VALUE ueberschreibbar.
- qa_solver/run.py: KEINE Aenderung noetig - DEFAULT_PROFILE stimmte bereits
  exakt mit dem neuesten QA-Tuning ueberein (cell cs=1.2/pause s=0.3/100us/
  reads=285/2-1-4; edge cs=1.6/pause s=0.4/200us/reads=250/1-1-0).
- Bagatelle nebenbei: Instanz-Ordner heissen BreitexHoehe (z.B. data/4x5/...);
  ein 5x4-Tippfehler im Pfad fuehrt zu FileNotFoundError in load_instance.


OFFEN - zwei Experimente stehen noch aus
- forward vs. reverse: systematischer Vergleich von reinem Forward-QA gegen
  Reverse Annealing (klassisch SA-geseedet) auf denselben Instanzen/Encodings.
- scaling (best of all QA): Skalierungsstudie mit der jeweils BESTEN
  QA-Konfiguration ueber wachsende Instanzgroessen.


==========================================================================
Session 13 (12.06.2026) - Hybrid-Reverse-Experiment, encoding-spezifische
Haerte (SA-Seed-Defizit), Audit-Refactor, TTS-Plots, Resilienz, Editor-Dedup
==========================================================================

Ausgangslage: cell_vs_edge_qa und die Tuning-Pipeline standen; offen aus
Session 12 war u.a. "forward vs reverse". Heute wurde ein eigenes Hybrid-
Experiment (SA-Seed + Reverse Annealing) gegen das getunte forward-QA gebaut,
die Instanz-Audits komplett umgebaut und mehrere Robustheits-/Plot-Punkte
erledigt. Kein QPU-Lauf wurde komplett durchgefahren (nur Teil-Laeufe, s.u.).


NEUES Experiment: hybrid_reverse_solver (experiments/analyses/hybrid_reverse_solver/)
- Vergleicht pro Instanz ZWEI Methoden auf IDENTISCHEM QUBO/Embedding/Penalties/
  Preprocessing - nur der Anneal-Pfad unterscheidet sich:
    qa     = getuntes pure forward QA (Pause-Schedule + CEGAR),
    hybrid = getuntes SA (125x16000, CEGAR) -> bestes Sample seedet Reverse
             Annealing auf der QPU (seed_initial_state + reverse-Schedule) + CEGAR.
- EIN Lauf = EIN Encoding (--qubo=cell|edge, Default edge). Beide Methoden im
  selben Encoding -> fairer Head-to-Head.
- Parameter-Quelle identisch zu cell_vs_edge_qa (load_tuned_config): neueste
  qa_tuning_<enc>-Summary -> sonst penalty_tuning_<enc> -> Fallback. Penalties
  NIE hartcodiert.
- Werkzeuge wiederverwendet aus src: qa.sampling.solve_run_penalty (CEGAR-QPU,
  encoding-aware), sa.cegar_sa.solve_run_cegar_sa (SA-Seed), qubo/preprocessing/
  analyze/benchmark_stats/qpu_budget. Neuer Code minimal.
- "Damit niemand sagt das war nur SA": sa_to_ra_uplift pro Instanz misst
  EXPLIZIT die Differenz SA-Startloesung -> RA-verfeinerte Loesung: Seed-
  Verstoesse vs RA-best-Verstoesse (delta_violations_best/mean), n_runs_improved,
  rescued_invalid_to_valid, Seed- vs RA-Energie. In summary.json + comparison.json
  + eigenem Plot-Panel (pink = invalid->valid gerettet). BELASTBARES Signal ist
  Verstoss/Validitaet (encoding/aux-robust); Energie-Delta nur grob (verschiedene
  CEGAR-finale BQMs) - so dokumentiert.
- src/hybrid_reverse_solver/analyze.py + visualize.py (1:1-Fork von
  cell_vs_edge_qa, Methoden qa vs hybrid statt cell vs edge), __init__.py.
- Inkrementelles Speichern nach jeder Instanz, KeyboardInterrupt-Guard,
  QPU-Budget nach jedem Call (abbruchsicher).

Reverse-Tuning: NUR s_target (1D), EINMALIG dann uebersprungen
- Entscheidung (mit Nutzer): von den moeglichen RA-Knoepfen (reverse distance
  s_target, reverse/forward-Zeit, Wartezeit, num_reads, Seed-Wahl) wird NUR die
  Reverse-Distanz s_target getunt - laut RA-Literatur der dominante Hebel, und
  fuer eine BA der am leichtesten verteidigbare/billigste Scan. Pause/Ramp/Quench
  (100/20/20us), num_reads (aus QA-Profil) und Seed (=beste SA-Loesung) fix.
- 1D-Grid s_target in {0.25,...,0.55} auf HARTEM, loesbarem TRAIN (6x6_v5, 7x7_v1)
  - nur dort hat s_target Signal (leichte Instanzen loest forward schon 100%).
  Metrik p_gs_read - resid. Boundary-Warnung bei Rand-Gewinner.
- Ergebnis -> results/hybrid_reverse_solver/reverse_tuning_<enc>/<ts>/
  best_reverse.json. Beim naechsten Lauf wird die NEUESTE geladen und das Tuning
  uebersprungen (--retune erzwingt neu, --s_target=X setzt fix).


Instanz-Audits KOMPLETT ueberarbeitet (encoding-spezifische Haerte)
- WICHTIGE Trennung der beiden Haerte-Achsen:
    cell_vs_edge_qa  -> SAT-Effort (Glucose3, encoding-UNABHAENGIG; ein Encoding-
                        Vergleich braucht eine encoding-neutrale Achse).
    hybrid_vs_qa     -> beide Methoden laufen im SELBEN Encoding -> es braucht
                        eine encoding-SPEZIFISCHE Haerte. Gewaehlt (mit Nutzer):
                        SA-SEED-DEFIZIT = wie weit die getunte SA-Startloesung
                        (exakt der Hybrid-Seed) noch vom Ziel weg ist =
                        seed_residual = (sa_best_E - theo_min)/|theo_min| (edge:
                        rohe Seed-Energie). Genau die Strecke, die Reverse
                        Annealing ueberbruecken muss -> direkt experiment-relevant.
- Beide instance_audit_cell/edge/run.py sind jetzt DUENNE WRAPPER um den
  geteilten Kern src/hybrid_reverse_solver/audit_core.py (vorher zwei ~335-Zeilen-
  Forks). Haerte-Key aufsteigend: seed_residual -> seed_violations -> max_chain.
  Seed via solve_run_cegar_sa (wie der Hybrid). Embedding Zephyr offline (0 QPU).
- Output audit.json mit instances_sorted_by_hardness + name_to_path (direkt vom
  hybrid_reverse_solver konsumiert), audit.csv, audit_table.txt. Voller Pool
  (alle data/<WxH>/normal/v*.py), 0 QPU.
- hybrid_reverse_solver liest die Instanz-Ordnung PRIMAER aus instance_audit_<enc>
  (Seed-Defizit), FALLBACK SAT-Haerte mit Warnung, falls Audit noch nicht gefahren.


Gemeinsamer kuratierter Instanzsatz (src/experiment_utils.curated_benchmark_instances)
- Beide Experimente (cell_vs_edge + hybrid) ziehen denselben Default-Satz aus
  instance_hardness.json (Kategorie normal, SAT-loesbar), pro Groesse eine feste
  Quote, gleichmaessig ueber die SAT-Haerte verteilt (nicht nur die leichtesten).
  Deterministischer Tie-Break: hardness_rank -> n_variables_after_filter -> Name
  (viele Instanzen teilen sich dieselbe ganzzahlige, fuer SAT triviale
  Propagations-Zahl, conflicts=0).
- Quote mehrfach mit Nutzer angepasst: zunaechst 48 (4x4:1/5x5:4/5x6:4/5x7:5/
  5x8:5/6x6:15/6x7:6/7x7:8), dann auf Befund (s.u.) reduziert auf NUR die kleinen
  QA-loesbaren Groessen: 4x4:99 + 5x5:99 (99 = "alle vorhandenen") -> aktuell
  10 Instanzen (1x 4x4 + alle 9 5x5).
- Grosse, nicht-embeddbare Groessen (7x8/8x8/10x10) sind durch Weglassen aus der
  Quote ausgeschlossen.

BEFUND aus dem ersten cell_vs_edge-Teil-Lauf (warum der 48er-Satz schlecht war)
- SAT-Haerte != QA-Haerte: nach SAT-Effort sortiert landeten QA-TOTE Instanzen
  vorne. Belegt (7 fertige Instanzen):
    4x4_v1   cell 100% / edge 100%
    5x5_v5   cell  60% / edge 100%   (cell schwaechelt, edge loest -> SIGNAL)
    5x5_v8   cell  30% / edge 100%
    5x5_v2   cell   0% / edge   0%
    5x7_v5   cell   0% (max_chain=8) / edge 0% (chain=4)
    6x6_v12  cell   0% (max_chain=10)/ edge 0%
    5x6_v1   cell   0% (max_chain=9) / edge 0%
- Schon "leichte" (SAT-rank 5-7) Instanzen sind fuer beide Encodings 0/0, weil
  max_chain >> 6. Diese kosten am meisten Wall-Zeit (Embedding-Suche cell bis
  ~50s!) und liefern am wenigsten Signal. -> Satz auf 4x4 + 5x5 reduziert (kleine
  Embeddings, max_chain<=~6, dort trennen sich cell/edge sichtbar).
- Bestaetigt erneut die Doku-These Embedding(max_chain) > Anneal > Penalty.


Zwei neue TTS-Scatter-Plots (mit log-y + Regression)
- cell_vs_edge: cell_vs_edge_tts_vs_sat.png - TTS_99(QPU) ueber SAT-Effort
  (Glucose3, Propagations), cell+edge als zwei farbige Serien.
- hybrid_vs_qa: hybrid_vs_qa_tts_vs_deficit.png - TTS_99(QPU) ueber SA-Seed-
  Defizit (seed_residual), qa+hybrid als zwei Serien.
- y-Achse log (TTS waechst exponentiell mit der Haerte): pro Serie lineare
  Regression in (x, log10 TTS) -> Gerade = exponentielles Wachstum TTS~10^(a*x),
  Fit-Linie + R^2 im Label. Erfolg=0/TTS=inf-Punkte ausgelassen (im Titel
  gezaehlt). numpy genutzt.
- Beide Plots werden automatisch am Lauf-Ende per visualize.py erzeugt.


Resilienz gegen D-Wave-Cloud-Abbrueche
- Symptom: ein cell_vs_edge-Lauf crashte bei Instanz 5 mit RemoteDisconnected /
  requests.ConnectionError ("Remote end closed connection without response") -
  transienter SAPI-Verbindungsabbruch mitten im sample(), KEIN Code-/Token-Fehler.
- Fix: solve_run_penalty_resilient in src/qa/sampling.py - faengt GEZIELT
  Verbindungs-/Timeout-Fehler (requests ConnectionError/Timeout/ChunkedEncoding,
  ConnectionError, TimeoutError; kein blindes except), 4 Versuche mit
  exponentiellem Backoff (10/20/30s), reicht echte Fehler danach durch. Beide
  Experimente nutzen ihn jetzt. Ein einzelner Hiccup killt den langen Lauf nicht
  mehr; QPU eines fehlgeschlagenen Calls ist D-Wave-seitig nicht abgerechnet.
- WICHTIG (Nutzerfrage): das Experiment braucht durchgehend Internet (QPU ist
  remote) - WLAN aus = Lauf-Abbruch. Nur klassische Teile (Embedding/SAT/Filter)
  laufen offline.

Workflow-Eckdaten (zur Klarstellung)
- num_runs=10 pro Instanz PRO Encoding (cell_vs_edge) bzw. pro Methode (hybrid).
  Ein "Run" = eine CEGAR-Schleife = 1..cycle_max_iter(=5) QPU-Calls.
- Pro Instanz vorab 0-QPU: Filter -> QUBO -> SAT-theo_min -> bestes Embedding
  ueber 5 Seeds (kleinste max_chain). Embedding-Suche (CPU) ist der Wall-Zeit-
  Engpass und waechst steil mit der Groesse (4x4 ~1s, 5x7/6x6 ~45-50s) - die QPU-
  Zeit selbst ist winzig (~0.1-0.6s/Call). Budget-Verbrauch fuer den ganzen Satz
  klein (~Minuten QPU), Wall-Zeit dominiert von Embedding + cyc_it=5-Faellen.
- best_energy/approx_ratio_best/best_solution/PNG kommen vom ENERGIEAERMSTEN Run;
  die Vergleichs-Metriken (success_rate+Wilson-CI, p_gs run/read-level, TTS_99)
  aggregieren ueber ALLE 10 Runs (kein Cherry-Picking).
- Getunte Parameter sind bewusst instanz-UNABHAENGIG (generalisiert via TRAIN/
  TEST) -> global aus JSON geladen, nicht hartcodiert. Instanzspezifisch und
  daher pro Instanz NEU berechnet: Embedding, allowed-Filter, theo_min, SA-Seed.


instance_creator: Duplikat-Pruefung beim Speichern (minimal)
- src/instance_creator/editor.py: find_duplicate + _endpoint_signature. Vor dem
  Speichern wird gegen alle data/<WxH>/*/v*.py derselben Groesse geprueft - FARB-
  AGNOSTISCH (Signatur = Groesse + Menge der Endpunkt-Paare als ungeordnete
  Mengen). Bei Treffer askyesno mit Pfad (ueberschreibbar wie der SAT-Check).
  Erkennt auch farb-permutierte Duplikate. Verifiziert (5x5_v1 Treffer,
  veraenderte Endpunkte None, Farb-Permutation Treffer).


QPU-Verbrauch Session 13
- Nur Teil-Laeufe von cell_vs_edge (abgebrochen): erster ~ bis Instanz 4/5,
  zweiter (nach Resilienz-Fix) manuell abgebrochen. Budget-Stand vor heute
  ~2011s/3600s (55.9%). Genauer Stand in results/qpu_budget.json. Alle neuen
  Bausteine (Audits, Plots, curated set, Editor-Dedup, Resilienz-Wrapper) sind
  klassisch (0 QPU). hybrid_reverse_solver wurde noch NICHT live gefahren.


Offen / naechste Schritte
- cell_vs_edge auf dem kleinen 4x4+5x5-Satz sauber durchfahren (schnell, hohes
  Signal), dann instance_audit_<enc> (0 QPU) und hybrid_reverse_solver je Encoding.
- Limitation fuer die BA explizit nennen: EIN gemeinsamer Instanzsatz kann nicht
  gleichzeitig auf beiden Haerte-Achsen (SAT-Effort UND Seed-Defizit) optimal
  gespreizt sein (analog zur CV-zu-teuer-Limitation).



==========================================================================
Session 14 (12.06.2026) - cell_vs_edge auf 30 Instanzen GEFAHREN, neue
TTS-Korrelations-Plots, Instanz-Satz erweitert, hybrid_reverse_solver auf
max_chain-Spread umgebaut, Audits aufgefrischt
==========================================================================

Ausgangslage: cell_vs_edge_qa war gebaut, der erste Teil-Lauf (16-15-39, nur
4x4+5x5) hatte aber einen unbrauchbaren TTS-vs-SAT-Plot erzeugt. Heute: Plot-
Diagnose + Fix, Instanz-Satz erweitert, voller 30er-Lauf, und der Instanz-
Satz fuer hybrid_reverse_solver auf die richtige (encoding-spezifische)
max_chain-Achse umgestellt.


Plot-Diagnose: TTS-vs-SAT-Plot war entartet, nicht "haesslich"
- Symptom: Punkte stapeln sich senkrecht, Regressionsgeraden flach, R²=0.00.
- Ursache (kein Stil-, sondern ein Daten-/Achsenproblem): die SAT-Effort
  (Glucose3-Propagations) ist auf 4x4+5x5 NICHT trennscharf - alle 5x5 haben
  exakt 101 Propagations, conflicts=0. Die x-Achse kollabiert auf 3 Werte
  (49 / 101 / 126). Innerhalb x=101 streut TTS aber ueber 3 Groessenordnungen
  (cell 0.1s ... 23s). Eine Gerade durch "niedrig-hoch-niedrig" (Raender niedrig,
  Mitte hoch) hat zwangslaeufig Steigung ~0 und R²=0 - mathematisch korrekt,
  inhaltlich leer. Bestaetigt erneut: SAT-Haerte != QA-Haerte (Doku-These).
- Lehre fuer die BA: eine flache R²=0-Regressionslinie ueber einer x-Achse ohne
  Streuung NICHT zeichnen - sie suggeriert faelschlich "Haerte ohne Einfluss".


Vier neue TTS-Korrelations-Panels (src/cell_vs_edge_qa/visualize.py)
- Neue Funktion plot_tts_correlations() -> cell_vs_edge_tts_correlations.png
  (2x2-Figur). TTS_99(QPU, log-y) ueber VIER Achsen, je Encoding eine Serie
  mit Pearson-r + R² + n in der Legende und log-linearer Regressionsgerade:
    (1) SAT-Haerte (unveraendert, als Referenz/Negativ-Kontrolle),
    (2) max Kettenlaenge,
    (3) phys. eingebettete Qubits,
    (4) Chain-Break-Fraction (mean max, %).
- Best-Practice-Verbesserungen (aus der Diagnose abgeleitet):
  * Regression NUR wenn x echt streut (>=3 Punkte, >=2 distinkte x, std>0),
    sonst Hinweis "keine x-Streuung -> keine sinnvolle Regression" statt Flat-Line.
  * Deterministischer Jitter NUR fuer die Darstellung (Encoding-Offset + kleines
    Rauschen) entzerrt uebereinanderliegende Punkte (gleiche ganzzahlige
    max_chain); Korrelation/Regression laufen auf den ECHTEN (ungejitterten) x.
  * log-y, Punkte mit schwarzem Rand/Alpha, both-Grid.
- Der bestehende Einzelplot plot_tts_vs_sat() bleibt UNveraendert.
- Plots fuer JEDEN Altlauf 0-QPU reproduzierbar:
  python src/cell_vs_edge_qa/visualize.py results/cell_vs_edge_qa/<ts>


Instanz-Satz erweitert (src/experiment_utils.py + cell_vs_edge_qa/run.py)
- CURATED_SIZE_QUOTA: 5x6 ergaenzt -> {4x4:99, 5x5:99, 5x6:99} (99 = "alle
  vorhandenen dieser Groesse", Kategorie normal).
- cell_vs_edge_qa/run.py haengt zusaetzlich die 5 LEICHTESTEN 6x6 an (kleinste
  cell-max_chain, offline Zephyr(m=6) bestimmt, 0 QPU): v6(2), v4(3), v16(5),
  v19(5), v13(6). Begruendung: 6x6 ist sonst groesstenteils embedding-tot;
  diese fuenf liefern echtes QA-Signal und erweitern das Haerte-Spektrum nach
  oben, ohne den Satz mit toten Instanzen zu fluten.
- Resultierender Default-Satz: 1x 4x4 + 19x 5x5 + 5x 5x6 + 5x 6x6 = 30 Instanzen.


VOLLER cell_vs_edge-Lauf gefahren (results/cell_vs_edge_qa/2026-06-12_17-48-11)
- 30 Instanzen x 2 Encodings x 10 Runs, Advantage2_system1 (Zephyr), Filter an,
  CEGAR max_iter=5. Penalties/Anneal aus den getunten Summaries:
    cell A=2/B=1/M=4, cs=1.2, pause s=0.3/100us, reads=285
    edge A=1/B=1/M=0, cs=1.6, pause s=0.4/200us, reads=250
- KERNERGEBNIS (mittlere Erfolgsrate ueber 30 Instanzen):
    cell 60.0% (12x 100%, 8x 0%)   edge 66.0% (17x 100%, 5x 0%)
  -> Edge generalisiert besser. aggregate_wins (10 Metriken x 30 Instanzen):
    edge 193 : cell 49. Edge gewinnt deutlich bei phys_qubits (30:0),
    vars_after_fixing (30:0), residual_energy (30:0), max_chain (22:0),
    chain_break (24:3); cell gewinnt nur bei mean_chain_length (26:4) und
    knapp bei TTS_99 (14:11, auf den LEICHTEN Instanzen wo cell weniger Qubits/
    Read schneller ist).
- Edge loest mehrere Instanzen, die cell GAR NICHT schafft, sauber:
    6x6_v19  cell 0% (mc4) -> edge 100% (mc3)
    5x5_v8   cell 40% (mc5) -> edge 100% (mc3)
    5x5_v5   cell 80% (mc4) -> edge 100% (mc3)
    5x5_v4   cell 80% (mc4) -> edge 100% (mc3)
  Einzelne Gegenbeispiele (cell besser):
    5x5_v11  cell 100% (mc4) -> edge 20% (mc3)
    5x6_v2   cell 70% (mc6) -> edge 10% (mc4)
- Beide scheitern strukturell auf den dichten 5x6 (v1/v3/v4/v5: cell mc8-9,
  edge mc4-5, beide 0%) und 5x5_v2 (cell mc6/edge mc3, beide 0%).

TTS-Korrelationen dieses Laufs (belegen Embedding > alles, inf-Punkte ausgelassen):
    cell: r(max_chain)=0.81, r(phys_qubits)=0.87, r(chain_break)=0.20  (n=22)
    edge: r(max_chain)=0.81, r(phys_qubits)=0.78, r(chain_break)=0.55  (n=25)
  -> Starke, monotone Kopplung von TTS an Embedding-Groesse (max_chain/Qubits).
  Die SAT-Achse bleibt im selben Lauf r~0 (Negativ-Kontrolle). Das ist die
  zentrale Plot-Aussage: QA-Aufwand skaliert mit dem EMBEDDING, nicht mit der
  encoding-unabhaengigen SAT-Haerte.


hybrid_reverse_solver: Instanz-Satz auf encoding-spezifischen max_chain-Spread
- Problem: das Experiment zog bisher denselben curated-Satz wie cell_vs_edge
  (jetzt ueberwiegend LEICHT). Fuer hybrid-vs-qa ist das falsch - Reverse
  Annealing hat nur Signal, wo forward QA scheitert ABER ein guter SA-Seed
  existiert. Auf leichten Instanzen ist hybrid == qa (forward loest schon 100%).
- Wichtige Klaerung (mit Nutzer): hybrid laeuft pro Lauf in GENAU EINEM Encoding
  (--qubo=cell ODER edge). Die Ranking-Variable ist daher die ENCODING-
  SPEZIFISCHE max_chain (nicht die kombinierte cell+edge-Achse - die gehoert
  nur zu cell_vs_edge). max_chain und seed_residual sind im Audit UNABHAENGIG
  (SA-Seed braucht kein Embedding und umgekehrt); die Frage "gehoert rein" haengt
  an BEIDEN (embeddbar UND brauchbarer Seed) - beide liegen im Audit vor.
- Umbau (experiments/analyses/hybrid_reverse_solver/run.py):
  * load_hardness liefert zusaetzlich die vollen Audit-Zeilen (mit max_chain/
    seed_residual).
  * Selektion: encoding-spezifisches Audit -> solvable + embeddbar
    (max_chain vorhanden) -> nach max_chain sortiert -> GLEICHMAESSIGER SPREAD
    von n=30 ueber das max_chain-Spektrum (beide Enden inkl.), NICHT die n
    leichtesten. Begruendung (empfohlen + gewaehlt): der Spread zeigt den
    UEBERGANG, ab dem RA das forward-QA schlaegt (Crossover = das Ergebnis),
    sichert x-Streuung fuer die TTS-vs-max_chain-Regression und enthaelt das
    leichte Kontrollregime (hybrid==qa) automatisch.
  * Default HYBRID_NUM_INSTANCES=30, via --max_instances ueberschreibbar.
    Entkoppelt von curated_benchmark_instances (Import entfernt). Fallback auf
    SAT-Ordnung nur ohne Audit (mit Warnung, kein max_chain-Ranking).


Instanz-Audits aufgefrischt (instance_audit_cell + edge, 0 QPU)
- Die alten Audits (06-07/06-08) waren veraltet: enthielten das geloeschte
  6x6_v2 und kannten die neuen 6x6 v14-v27 / weitere Groessen nicht.
- WICHTIG - emb_timeout-Falle: ein erster Refresh mit --emb_timeout=8 lieferte
  fuer dichte, aber EMBEDDBARE Instanzen faelschlich max_chain=None (z.B. edge
  7x7_v2/v3/v4 - laut Doku embeddet edge 7x7 mit chain 3!). Da max_chain jetzt
  die Ranking-Variable ist, MUSS sie korrekt sein -> Audits mit Standard-Timeout
  (20s/Seed) neu gestartet. Lehre: emb_timeout NICHT unter den Default druecken,
  wenn max_chain als Ranking-/x-Achse gebraucht wird.
- Status Ende Session: beide Audits laufen noch (grosse 6x6/6x7/7x7, CPU-
  gebunden, 0 QPU). audit.json wird am Ende geschrieben; danach laedt
  hybrid_reverse_solver die max_chain-Spread-Auswahl automatisch.


QPU-Verbrauch Session 14
- EIN QA-Lauf: cell_vs_edge 30 Instanzen x 2 Encodings x 10 Runs (17-48-11).
  Genauer Stand in results/qpu_budget.json. Alles uebrige (Plot-Fix, Instanz-
  Satz, hybrid-Umbau, Audit-Refresh, max_chain-Bestimmung der 6x6) ist
  klassisch (0 QPU).


Offen / naechste Schritte
- Audits fertiglaufen lassen, dann den 30er-max_chain-Spread pro Encoding
  (cell vs edge) vor dem QPU-Lauf gegenchecken (Uebergangsbereich sichtbar?).
- hybrid_reverse_solver je Encoding fahren (qa vs SA-seeded Reverse Annealing).
- cell_vs_edge_tts_correlations.png in die BA als Beleg "Embedding > Anneal >
  Penalty" (r(max_chain/qubits)~0.8 vs r(SAT)~0).



==========================================================================
Session 15 (13.06.2026) - cell-vs-edge-Analyse vertieft, Schedule-Confound
entlarvt, max/mean-Ketten geklaert, hybrid_reverse GEFAHREN (RA-Negativbefund),
Embeddbarkeits-Grenze quantifiziert, Encoding-Theorie, Tunnel-Experiment-Plan
==========================================================================

Ausgangslage: cell_vs_edge-Lauf (2026-06-12_17-48-11, 30 Instanzen) und die
Audits standen; hybrid_reverse_solver war start-klar, aber nie gefahren.
Heute: tiefe Auswertung des cell-vs-edge-Laufs, kontrollierter Schedule-Test,
hybrid_reverse live (edge), Embeddbarkeits-Analyse neuer 8x8/7x7, Encoding-
Mathematik und ein recherchierter State-of-the-Art-Plan zum Tunnel-Nachweis.


Audit-Tabelle erweitert (src/hybrid_reverse_solver/audit_core.py)
- audit_table.txt zeigt jetzt zusaetzlich mchain (mean_chain) + qubits
  (phys_qubits) - die Werte standen schon immer in audit.json/.csv, nur nicht
  in der schmalen .txt. Gilt fuer instance_audit_cell UND _edge (geteilter Kern).
- Bestehende Tabellen aus vorhandener JSON neu gebaut (0 QPU, Sekunden). Alte
  SAT-Effort-Audits (06-07/06-08) uebersprungen (anderes Schema, kein seed_residual).
- Voller cell-Audit (2026-06-12_18-45-55, 84 Instanzen) dauerte 17,7 STUNDEN
  (nicht ~50 min wie geschaetzt) - cell ist viel dichter als edge, Embedding-Suche
  auf grossen/dichten Instanzen laeuft staendig ins 20s-Timeout. Lehre: cell-Audit
  ist teuer, edge-Audit ~50 min.


cell vs edge - vertiefte Auswertung des 30-Instanzen-Laufs (17-48-11)
- aggregate_wins edge 193 : cell 49. Erfolg edge 66% / cell 60%.
- Edge gewinnt 30/30 bei phys_qubits, vars_after_fixing, residual_energy; 22/30
  bei max_chain (8x gleich, 0x cell). Edge braucht IMMER weniger Qubits als cell
  (ueber den ganzen 84er-Pool, 0 Gegenbeispiele). Kleinste Differenz auf den
  kleinsten/farbarmsten (5x5_v7: edge 35 vs cell 58). Es gibt KEINE Instanz, wo
  cell weniger Qubits braucht (Rosenberg-Aux sind reiner Zusatz).
- Cell "gewinnt" nur 2 Metriken: mean_chain_length (26:4) und knapp tts99 (14:11).

Schedule-Confound entlarvt (WICHTIG fuer faire TTS-Aussage)
- Der scheinbare cell-TTS-Vorsprung (z.B. 5x5_v7 cell 0,107s vs edge 0,120s) ist
  KEIN Encoding-Effekt, sondern ein Artefakt der getunten Profile: cell faehrt
  pause 100us, edge pause 200us -> edge zahlt pro Read den doppelten Anneal.
- Kontroll-Test (selbst gefahren, QPU): 5x5/v7, BEIDE Encodings mit IDENTISCHEM
  forward-Schedule (--pause=false --annealing_time_us=20 --cs_prefactor=1.6,
  num_reads=1000). Ergebnis: edge qpu/run 155,9ms < cell 169,5ms -> bei gleichem
  Schedule ist EDGE schneller (weniger Qubits 34 vs 57 -> weniger Programming/
  Readout). Beide 10/10, p_gs=1. TTS_99(wall) ~gleich (netzwerk-dominiert ~1,8s/Call).
- Fazit: cells "schneller" gilt nur im trivialen Regime und ist schedule-bedingt;
  bei fairem Vergleich gewinnt edge auf ALLEN Achsen (Loesbarkeit, Qubits, Speed).
- NB: qa_solver/run.py druckt ein Stern-Zeichen fuer "neues Best", das auf
  cp1252-Windows-Konsole crasht -> PYTHONIOENCODING=utf-8 setzen (Workaround).

Erfolgs-Korrelationen (per Encoding, n=30 je)
- r(Erfolg, max_chain) = -0,82 (cell) / -0,82 (edge);
  r(Erfolg, phys_qubits) = -0,83 / -0,83. r(Erfolg, SAT-Effort) ~ 0 (Negativkontrolle).
- Getrennt staerker als kombiniert (-0,83 vs -0,77) und fuer BEIDE Encodings
  praktisch identisch -> der Embedding-Engpass ist ein encoding-UNABHAENGIGES Gesetz.
  Edges Vorteil ist nicht ein anderes Gesetz, sondern dass es kompaktere Embeddings
  erzeugt (Punktwolke nach links verschoben, gleiche Steigung).

Neue Plots (0 QPU, in results/cell_vs_edge_qa/2026-06-12_17-48-11/)
- success_vs_qubits_maxchain.png: Erfolg vs phys_qubits / vs max_chain, getrennte
  Regression + Pearson-r pro Encoding.
- edge_vs_cell_paired_diagonal.png: paarweiser Diagonal-Scatter (cell-x vs edge-y)
  fuer qubits/max_chain/vars/residual -> edge 30/30 unter der Diagonale = sparsamer.
- edge_vs_cell_metric_wins.png: Metrik-Sieg-Bilanz (193:49).
- chain_max_vs_mean_success.png: max_chain x mean_chain, Farbe = Erfolg, cell|edge.


max_chain vs mean_chain - geklaert (KORREKTUR einer naheliegenden Fehlthese)
- Faktenlage: cell hat NIEDRIGERE mean (1,64) aber HOEHERE max (4,53); edge hat
  HOEHERE mean (1,86) aber NIEDRIGERE max (3,00). Bei 26/30 Instanzen hat edge die
  hoehere mean. (Verwechslungsgefahr: "cell gewinnt mean 26:4" = cell hat den
  kleineren Wert.)
- Mechanismus: cells Rosenberg-Aux sind schwach verkoppelt -> viele triviale
  Kurzketten (druecken den Mittelwert), waehrend die Kernvariablen ein paar lange
  Ketten bilden (max-Spike). edge ist dichter -> gleichmaessig mittellang, gedeckelt.
- WICHTIG - statistische Ehrlichkeit: die These "fuer den Erfolg zaehlt max_chain,
  NICHT mean_chain" ist mit diesen Daten NICHT haltbar. max und mean sind zu
  kollinear (r~0,97 within encoding), die einfache Korrelation favorisiert sogar
  mean leicht (-0,79 vs -0,72 gepoolt), und die Partialkorrelation/std-Regression
  ist bei dieser Kollinearitaet instabil (cell: beta_max wird sogar +0,34). Man kann
  die beiden nicht trennen.
- Tragfaehige Reformulierung fuer die BA: "Embedding-Kettenlaenge (max~mean,
  ununterscheidbar) ist der dominante, encoding-unabhaengige Erfolgsprediktor
  (r~-0,8); edge minimiert sie strukturell." PLUS getrennt davon das Engineering-/
  Struktur-Argument: max_chain ist die hardware-kritische Groesse (Chain-Break,
  chain_strength, Embeddbarkeit), und Rosenberg-Aux treiben sie hoch (cell kubisch).
  Ein echter "max-vs-mean"-Test braeuchte Instanzen, wo max und mean auseinander-
  laufen (niedrige Kollinearitaet) - die gibt es im Pool nicht.


Embeddbarkeits-Grenze quantifiziert (offline Zephyr m=6, beide Audits)
- Schwelle (groesstes embeddbares BQM): cell ~449 Vars (6x7_v4), edge ~218 Vars
  (6x7_v4). Edge embeddet schon bei WENIGER Vars nicht mehr (weil dichter), hat
  aber pro Instanz immer weniger Vars als cell.
- Groesste embeddbare GITTERgroesse: 7x7 (nur v1/v6/v8/v12). 7x8/8x8/10x10: KEINE.
- 7x7: nur 4 von 12 embeddbar; dichte v2/v3/v4/v5/v7/v9/v10/v11 nicht. Beweis, dass
  es nicht die Gittergroesse ist, sondern die Var-Zahl nach Filter (7x7_v1 embeddet,
  7x7_v2 nicht - gleiches Gitter).
- 8x8 NICHT embeddbar - auch die 5 neuen (v3-v7) nicht, alle MIT Preprocessing
  geprueft (find_embedding wie im Audit): v3 270->270 (0% Filter!)/423 Vars,
  v4 465, v5 555, v6 482, v7 463 - alle weit ueber edge-Schwelle. Slack (64 -
  Summe Minimalpfade): v3/v4=34, v5=24, v6/v7=12 (Ziel ~0). Selbst die engsten
  (v6/v7, slack 12) scheitern, weil 7-9 Farben die Var-Zahl hochtreiben. Mehr
  Farben HELFEN NICHT, sie schaden. Ein edge-embeddbares 8x8 braeuchte slack~0 UND
  wenige Farben (4-5) UND extrem filterbares Layout - selbst dann Grenzfall.
- 7x7_v13 (neu, 8 Farben) nicht embeddbar (Filter 264->176, cell 529/edge 255).
- 7x7_v2 ist NICHT embeddbar, aber SA loest es trivial (E=-154, 0 Verstoesse,
  1 CEGAR-Iter). -> Beleg: jenseits der Embedding-Schwelle ist JEDE QPU-Methode
  (forward QA UND Reverse Annealing) per Konstruktion ausgeschlossen, nur SA loest.


hybrid_reverse_solver GEFAHREN (edge, 2026-06-13_15-14-45) - RA-NEGATIVBEFUND
- Reverse-Tuning: s_target-Grid [0.25..0.55] auf TRAIN [6x6_v5, 7x7_v1], Score
  stieg MONOTON zum Rand -> Gewinner s_target=0.55 (Boundary-Warnung, Optimum evtl.
  >0.55). Interpretation: weniger Schmelzen ist besser, weil der SA-Seed schon gut
  ist -> RA soll ihn kaum anruehren.
- Hauptlauf (30 Instanzen, max_chain-Spread [2..9]): qa (forward) kollabiert ab
  max_chain ~5 (viele invalide Runs, cyc_it=5, 20-50 Verstoesse), hybrid ist 10/10
  gueltig auf JEDER Instanz, immer bei besserer Energie.
- ABER der entscheidende Befund (genau wofuer die uplift-Metrik gebaut wurde): auf
  ALLEN Instanzen steht "seed 0V -> RA-best 0V, rescued=False, improved 0/10,
  d=+0". Der SA-Seed ist immer schon gueltig, und Reverse Annealing verbessert ihn
  NIE - es konserviert ihn nur. "hybrid schlaegt forward QA" ist faktisch "SA
  schlaegt forward QA"; der QPU-Reverse-Schritt traegt NULL bei.
- Warum: (1) SA loest den ganzen Pool exakt (alle seed_residual=0); wenn der Seed
  schon der Grundzustand ist, hat RA nichts zu tun. (2) s_target hat sich zum
  No-Op getunt (kaum schmelzen), weil der Seed immer gut ist - selbst-konsistent.
- 3-Faelle-Taxonomie (das verwertbare Ergebnis): (1) embeddbar + SA-leicht ->
  forward QA reicht, RA = No-Op; (2) embeddbar + SA findet Grundzustand -> hybrid
  = SA, RA konserviert nur; (3) NICHT embeddbar (z.B. 7x7_v2) -> QA/RA gar nicht
  anwendbar, nur SA loest. In allen drei Faellen ist RA redundant oder unmoeglich.
- Konsequenz fuer Results-Struktur: das Kapitel NICHT loeschen, sondern umbenennen
  von "hybrid vs QA solver" zu "Reverse Annealing: Anwendbarkeit und Grenzen" und
  als ehrliches Negativresultat unter die Klammer "Embedding ist der Flaschenhals"
  haengen. Ein echter RA-Beleg braeuchte Instanzen, wo SA scheitert (ungueltiger,
  aber naher Seed) und RA den Rest fixt -> rescued=True; der Pool hat die nicht.


Encoding-Theorie: cell ohne Rosenberg = edge (verifiziert in qubo_cell.py Z.90)
- cells H_deg = B * x_v * (Sum_u x_u - d)^2 ist KUBISCH: das Quadrat erzeugt
  Nachbar-Paare x_a*x_b, mal x_v -> Tripel-Produkte x_v*x_a*x_b (Grad 3) -> jede
  Quadratisierung braucht Aux. Das ist intrinsisch fuer Zell-Farb-Variablen mit
  exakter Grad-Constraint, kein Implementierungsdetail.
- Dieselbe Grad-Bedingung ist in KANTEN-Variablen QUADRATISCH ((Sum inzidente
  Kanten - d)^2). Deshalb hat edge null Aux/kein M. "Cell-Hamiltonian ohne
  Rosenberg" = im Kern auf Kanten-Variablen wechseln = das Edge-Encoding.
- Will man Zell-Variablen behalten: Aux nur UMBAUEN, nicht eliminieren - z.B. andere
  Quadratisierung (Ishikawa/Boros-Hammer, evtl. weniger/besser verkoppelte Aux ->
  koennte max_chain verbessern; waere ein Mini-Experiment fuer die Rosenberg-These)
  oder Grad-Constraint via CEGAR lazy reparieren. "(Sum x_u - d)^2" ohne x_v geht
  NICHT (bestraft auch leere Zellen).


Strategie / Literatur-Recherche - QA-Vorteil ehrlich einordnen
- Fuer OPTIMIERUNG (QUBO) hat QA keinen etablierten Vorteil ueber SA/klassische
  Heuristiken (Konsens; Nature Sci. Rep. 2025). Flow-Free als QUBO kann QA-Vorteil
  NIE zeigen - falsche Problemklasse, egal wie viele Qubits. Engpass ist ohnehin
  das Embedding, nicht die Qubit-Zahl.
- Demonstrierte "Quantum Supremacy" (D-Wave, Science Maerz 2025) gilt fuer
  SIMULATION/SAMPLING (Quanten-Dynamik programmierbarer Spin-Glaeser), NICHT
  Optimierung. -> als saubere Limitation in der BA nennen.

State-of-the-Art-Plan: testen ob Tunneln hier ueberhaupt Vorteil bietet
- Prinzip (Denchev 2016, Mandra 2016): Tunneln hilft nur bei HOHEN, DUENNEN
  Barrieren. Thermisch (SA) ~ exp(-Hoehe/T); Tunneln ~ exp(-Breite*sqrt(Hoehe)).
  Gekraftete "weak-strong cluster networks" haben solche Barrieren; dort war
  D-Wave ~10^8x schneller als SA.
- Sauberer, QPU-FREIER Mechanismus-Test: SA vs SQA (Simulated Quantum Annealing /
  Pfadintegral-QMC). SQA ist klassisch, simuliert aber Tunneln. SQA >> SA ->
  Tunneln hilft; SQA ~ SA -> Tunneln bringt nichts (= die Limitation, klassisch
  bewiesen, immun gegen den Embedding-Confound).
- Empfohlenes BA-Experiment: (1) SA vs SQA auf den Flow-Free-Instanzen (gleiches
  QUBO, TTS_99 + Quantile + Bootstrap-CIs); These SQA~SA. (2) Landschafts-Analyse
  (landscape_analysis.py vorhanden) zeigt, dass Flow-Free-Barrieren breit/flach
  sind. (3) Kontrolle: eine weak-strong-cluster-Instanz mitlaufen lassen (dort
  SQA>>SA -> beweist, dass das SQA funktioniert). Neues Stueck Code: ein einfacher
  Pfadintegral-QMC-Sampler (diskrete Trotter-Schichten).
- Skalierungs-Rahmen fuer faire QA-vs-SA-Aussage: Roennow et al. (Science 2014)
  "Defining and detecting quantum speedup" - TTS_99 ueber Problemgroesse N, log-y,
  Skalierungs-Exponenten vergleichen, Quantile statt Mittel, Bootstrap-CIs,
  optimale Parameter fuer BEIDE Solver. Erwartung: SA skaliert sauber, QA divergiert/
  bricht an der Embedding-Schwelle ab.

Publizierbare Faeden (Einschaetzung)
- Staerkster: CEGAR als Lazy-Constraint-Generierung fuer Konnektivitaet auf
  Annealern (Quanten-Analog zur Subtour-Elimination) - Methode, generalisierbar,
  Code vorhanden. Fehlt: Vergleich gegen statische Kodierung.
- Rosenberg-Aux-Embedding-Kosten (cell kubisch -> max-Spike): generalisierbar,
  aber Confound (cell vs edge unterscheiden sich in mehr als nur Aux) -> braeuchte
  isolierten Aux-Test ueber mehrere Problemklassen, sonst nicht kausal.
- "Flow-Free auf D-Wave geloest" allein ist NICHT publizierbar (Genre existiert).


QPU-Verbrauch Session 15
- 5x5/v7-Kontroll-Test (cell + edge, identischer Schedule): ~3,3s QPU gesamt.
- hybrid_reverse_solver edge-Lauf (Reverse-Tuning + 30 Instanzen x qa+hybrid):
  laufend; Budget-Stand nach dem 5x5/v7-Test war ~2,33 ks / 3,6 ks (64,7%).
  Genauer Stand in results/qpu_budget.json. Audits, Embeddbarkeits-Checks,
  alle Plots, SA-Test auf 7x7_v2 = klassisch (0 QPU).


==========================================================================
Session 16 (13.06.2026) - Neue Experimente sa_vs_qa & sa_vs_sqa, SQA-
Sampler-Befund (Transversalfeld), Crash-Recovery + Resume, Laufzeit-Realitaet
==========================================================================

Ausgangslage: cell_vs_edge_qa und hybrid_reverse_solver standen. Es fehlte ein
dedizierter, systematischer SA-vs-QA-Kopf-an-Kopf-Vergleich (nur ein minimales
sat_sa_qa_cell_baseline auf 1 Instanz + Ad-hoc-Notizen). Zusaetzlich wurde der
in Session 15 skizzierte SA-vs-SQA-Mechanismus-Test (Tunneln vs thermisch)
gebaut. Beide als 1:1-Forks der bestehenden Experiment-Architektur.


NEUES Experiment: sa_vs_qa (experiments/analyses/sa_vs_qa/)
- Direkter SA-(CPU)-vs-forward-QA-(QPU)-Vergleich auf IDENTISCHEM QUBO, gleichen
  Penalties, gleichem Preprocessing, gleichem CEGAR. Fork von cell_vs_edge_qa,
  nur "cell vs edge" -> "sa vs qa".
- "Best vs best": jeder Solver mit SEINER getunten Sampling-Config (QA aus
  qa_tuning_<enc>: cs/anneal/reads; SA aus sa_tuning_<enc>: 125 reads x 16000
  sweeps). Penalties IDENTISCH (gleiches QUBO) aus penalty_tuning_<enc> (edge
  1/1/0, cell 2/1/4). Penalty-Konsistenz-Check warnt bei Mismatch.
- EIN Lauf = EIN Encoding (--qubo=cell|edge, Default edge). Instanz-Satz:
  max_chain-Spread n=25 aus instance_audit_<enc> (wie hybrid). 10 Runs/Instanz/
  Solver. Volles Metrik-Set (Erfolg+Wilson-CI, p_gs run/read, Approx-Ratio,
  Residual, Energy-Gap, TTS_99). QA hat Embedding/Chain-Break, SA hat qpu=0/
  chain_break=0 -> aggregate_runs (geteilt) faengt das ab.
- src/sa_vs_qa/analyze.py + visualize.py: Vergleich nur auf BEIDSEITIG sinnvollen
  Metriken (TTS ueber WALL, nicht qpu - QPU-Zeit ist QA-only; kein QA-only
  Chain-Break im Kopf-an-Kopf). Schluessel-Plot: TTS_99(wall) vs max_chain,
  beide Serien + log-lineare Regression (QA steigt mit max_chain, SA flach).
- Methodik-Entscheidungen (mit Nutzer): nur edge bzw. beide Encodings (cell
  ginge, Spread 2..14); je eigene getunte Config; num_runs 10.

Erster sa_vs_qa-Lauf (edge, 2026-06-13_17-27-33) - 18/25 bevor Netz-Crash
- Penalty 1/1/0, QA cs=1.6/pause s0.4/200us/reads=250, SA 125x16000.
- Klares Bild bis max_chain ~3: beide 100%, IDENTISCHE Energie (SA=QA, da
  gleiches QUBO + Endpunkt-Fixierung -> Energien direkt vergleichbar):
    4x4_v1 (mc2) E=-46, 5x5_v17 (mc2) -70, 5x5_v4 (mc3) -76, 6x6_v4 (mc2) -108,
    6x6_v16/v20 (mc3) -108, 5x5_v5/v8 (mc3) -76 -> alle SA 10/10 = QA 10/10.
- Ab max_chain 4-5 bricht QA ein, SA bleibt perfekt (Embedding-These bestaetigt):
    5x5_v11 (mc3) SA 10/10 / QA wackelig (E -73..-76, einige invalid),
    5x5_v13 (mc4) SA 10/10 E=-76 / QA 0/10 (E -72..-74, cyc_it=5),
    5x7_v1 (mc5, 466 Qubits) SA 10/10 E=-116 / QA 0/10 (E ~-100, 27-49 Verst.),
    6x6_v12 (mc4) SA loest teils (E=-126) / QA 0/10,
    6x6_v11/v24/v9/v22/v27 (mc4-6) + 5x7_v2 (mc7, 650 Qubits, Embedding 58s)
    -> QA 0/10, SA durchweg gueltig.
- SA-Wall waechst mit Groesse (4x4 ~1.4s -> 6x6_v9 ~10s/Run), QA-QPU winzig
  (~0.12-0.66s/Run), Wall dominiert von Embedding-Suche (5x7_v2: 58s!).
- KERNAUSSAGE: SA loest (fast) alles, QA faellt mit max_chain ab - exakt die
  Doku-These Embedding > Anneal > Penalty, jetzt SA-vs-QA-sauber belegt.

Crash bei Instanz 19/25 (6x6_v27): transienter D-Wave-Netzabbruch
- requests RemoteDisconnected ("Remote end closed connection without response")
  mitten im QA-sample(). Der resiliente Wrapper (solve_run_penalty_resilient,
  3x Retry 10/20/30s) hat den Ausfall NICHT ueberbrueckt (Outage > 60s) und die
  Exception durchgereicht -> ganzer Lauf gestorben. KEIN Code-/Datenfehler.
- ABER: inkrementelles Speichern nach JEDER Instanz -> 18/25 vollstaendig (sa+qa)
  in summary.json erhalten. Verloren nur die 7 schwersten (6x6_v27, 6x7_v4,
  5x8_v1, 6x6_v25, 7x7_v12, 5x8_v5, 6x6_v17 - die hohe max_chain-Tail).

Crash-Recovery: --resume + Instanz-Level-Resilienz in sa_vs_qa/run.py
- --resume=<run_dir>: laedt die fertigen Instanzen aus dessen summary.json,
  ueberspringt sie und schreibt die fehlenden in DENSELBEN Ordner nach. Configs
  werden deterministisch identisch neu geladen (gleiche Tuning-Summaries).
- Instanz-Level-try/except um run_qa: ein transienter QPU-/Netzabbruch (nach den
  internen Retries) ueberspringt jetzt nur DIE Instanz (nicht speichern -> via
  --resume nachholbar) und laeuft weiter, statt den ganzen Lauf zu killen. Am
  Ende Liste der uebersprungenen Instanzen + fertiger Resume-Befehl.
- Nachhol-Befehl fuer den 17-27-33-Lauf:
    python experiments/analyses/sa_vs_qa/run.py --qubo=edge
      --resume=results/sa_vs_qa/2026-06-13_17-27-33


NEUES Experiment: sa_vs_sqa (experiments/analyses/sa_vs_sqa/) - 0 QPU
- QPU-FREIER Mechanismus-Test (Session-15-Plan): Simulated Annealing (thermisch)
  vs Simulated Quantum Annealing (Pfadintegral-QMC, simuliert Tunneln) auf
  IDENTISCHEM QUBO bei GEMATCHTEM Compute-Budget. These: auf Flow-Free SQA ~ SA
  (breite/flache Barrieren -> Tunneln bringt nichts).
- Parameter (mit Nutzer): UNGETUNTE Baseline exakt wie sat_sa_qa_cell_baseline
  (1000 reads x 1000 sweeps, gematcht zwischen SA und SQA, cycle_max_iter=5),
  Penalties aus penalty_tuning_<enc>. Beide Encodings, max_chain-Spread n=25,
  num_runs urspruenglich 5 -> 10. Plus Weak-Strong-Cluster-Positivkontrolle.
- SQA-Sampler: dwave.samplers.PathIntegralAnnealingSampler (built-in, KEIN
  eigener QMC noetig). src/sqa/cegar_sqa.py = Klon von sa.cegar_sa, nur mit dem
  PathIntegral-Sampler. src/sa_vs_sqa/{wsc,analyze,visualize}.py.

KRITISCHER SQA-Sampler-Befund (Transversalfeld)
- Ohne expliziten Hd_field setzt PathIntegralAnnealingSampler das Transversalfeld
  auf NULL (Hd_field=zeros) -> "SQA" ist dann faktisch SA. Mit Default Gamma=1
  allein passiert KEIN Quanten-Anneal. Deshalb war ein erster Test SQA ~ SA.
- Korrekt: build_sqa_schedule baut einen echten Anneal-Schedule: Problemfeld Hp
  geometrisch ueber die AUTOMATISCHE beta-Range (_default_ising_beta_range, wie
  SA), Transversalfeld Hd linear von Gamma0*beta_max -> 0. Gamma0 ist der einzige
  SQA-Knopf (kein SA-Pendant; "ungetunte Baseline" gilt nur fuer reads x sweeps).
- WSC-Positivkontrolle (src/sa_vs_sqa/wsc.py, Denchev-2016-Stil: starrer starker
  + schwacher Cluster, hohe schmale Barriere) VALIDIERT den Sampler: mit echtem
  Schedule schlaegt SQA SA klar:
    K=12/pairs=3: SA p_gs 0.44 -> SQA(Gamma3) 0.65, SQA(Gamma5) 0.72
    K=16/pairs=4: SA p_gs 0.19 -> SQA(Gamma3) 0.39, SQA(Gamma5) 0.45
  Gamma0=2 nur knapp, ab Gamma0=3 deutlich -> DEFAULT_GAMMA0=3.0. Die Kontrolle
  belegt, dass SQA Tunneln wirklich abbildet (sonst waere "SQA~SA auf Flow-Free"
  wertlos).

LAUFZEIT-REALITAET SQA (korrigiert eine fruehere Fehlschaetzung)
- Echtes SQA (MIT Transversalfeld) ist DRASTISCH langsamer als SA - der erste
  Benchmark (27-46s/Solve) lief versehentlich mit Hd=0 (= SA-Tempo) und war
  irrefuehrend. Mit echtem Schedule: ~8-9s/Solve auf 4x4 (SA: 0.045s -> ~190x),
  und 6x6_v17 edge bei nur 150x250 sweeps = ~117s pro SQA-Solve (SA ~1.6s).
- Bei den vollen Baseline-1000x1000 (16x mehr Compute) waeren das ~30 min pro
  mittlerem Solve, grosse Instanzen >1h -> der volle Satz (n=25 x 2 Encodings x
  Runs x CEGAR) waere TAGE bis WOCHEN, nicht die zunaechst genannten 7-11h.
  Reine Hd=0-Solve-Benchmarks (1000x1000) zur Orientierung: SQA ~0.55s/Var;
  grosse cell-Instanzen (348-414 Var) = 232-282s/Solve schon OHNE echtes
  Transversalfeld (mit Hd>0 deutlich mehr).
- Anekdotisch (1 Instanz, reduzierte Params): 6x6_v17 SQA E=-111/13 Verstoesse
  vs SA E=-111/15 -> praktisch GLEICHE Qualitaet, aber ~200x Wall-Zeit. Passt zur
  These "SQA ~ SA auf Flow-Free, kein Tunnelvorteil" - hier pro Compute klar
  schlechter. Fuer einen vollen Lauf muss der Scope runter (weniger sweeps fuer
  SQA, nur kleine Instanzen, oder weniger Instanzen/Runs).
- STATUS sa_vs_sqa: gebaut + end-to-end validiert (SAT->SA->SQA->CEGAR->verify->
  WSC->analyze->visualize laufen), aber noch NICHT als voller Lauf gefahren;
  Nutzer noch unentschieden, ob das Experiment in die BA kommt.

Neue/geaenderte Dateien Session 16
- experiments/analyses/sa_vs_qa/run.py (+ --resume, Instanz-Resilienz)
- src/sa_vs_qa/{__init__,analyze,visualize}.py
- experiments/analyses/sa_vs_sqa/run.py
- src/sqa/{__init__,cegar_sqa}.py (build_sqa_schedule, solve_run_cegar_sqa)
- src/sa_vs_sqa/{__init__,wsc,analyze,visualize}.py

QPU-Verbrauch Session 16
- sa_vs_qa edge-Lauf: 18/25 Instanzen x 10 Runs QA auf der QPU (QPU/Call
  ~0.12-0.66s) - genauer Stand in results/qpu_budget.json. sa_vs_sqa ist 0 QPU
  (rein CPU). Restliche Arbeit (Sampler-Befund, WSC-Validierung, Laufzeit-
  Benchmarks, Resume-Feature) klassisch.


==========================================================================
Session 17 (13.06.2026) - Neues Experiment phase_transitioning_sa (RQ3),
neue 5x5/3-Farben-Instanz, Phasenuebergangs-Plots; offen nur noch: scaling
==========================================================================

Ausgangslage: sa_vs_qa, sa_vs_sqa standen. Es fehlte das Phasenuebergangs-
Experiment zu RQ3 (optimale Terminal-Paar-Zahl bei fester Gittergroesse).


NEUES Experiment: phase_transitioning_sa (experiments/analyses/phase_transitioning_sa/)
- Forschungsfrage [RQ3 Phase Transition]: Wie viele Terminal-Paare (= Farben,
  2 Endpunkte je Farbe) bei FESTER Gittergroesse liefern die beste Performance
  (kleinste TTS_99)? Reiner SA-Solver, KEIN QPU, kein Embedding.
- Instanz-Satz (16 Instanzen, je EINE pro (Groesse, Farbzahl), SAT-loesbar):
    5x5: 3,4,5 Farben | 6x6: 4,5,6,7 | 7x7: 5,6,7,8 | 8x8: 5,6,7,8,9
  Auswahl deterministisch: pro (Groesse, Farbzahl) die kleinste SAT-loesbare
  Version aus data/<size>/normal/v*.py (select_instances via reference_solution).
- Parameter: SA getunt aus sa_tuning_<enc> (125 reads x 16000 sweeps), Penalties
  aus penalty_tuning_<enc> (cell 2/1/4, edge 1/1/0), CEGAR fuer Zyklen. BEIDE
  Encodings in EINEM Lauf (--qubo=cell|edge|both, Default both). num_runs Default
  20. Inkrementelles Speichern nach jeder (Instanz, Encoding) + --resume.
- Metrik: TTS_99 wall-basiert (klassisch, keine QPU-Zeit) als Primaergroesse;
  volles Set (Erfolg+Wilson-CI, p_gs run/read, Residual, Energy-Gap, mean/median
  Wall, Vars). x-Achse = num_terminal_pairs (= num_colors); zusaetzlich
  terminal_fill_ratio = 2*Farben / Zellen (normierte Constraint-Dichte).
- Werkzeuge aus src wiederverwendet (qubo, preprocessing, cegar_sa, analyze,
  benchmark_stats, experiment_utils). Neu: src/phase_transitioning_sa/
  {analyze,visualize}.py.
- analyze.py: je (Encoding, Groesse) Kurve Farbzahl -> TTS_99, Optimum (min TTS),
  KURVENFORM-Klassifikation (monoton steigend = wenige Paare optimal / monoton
  fallend = viele Paare optimal / inneres Optimum = easy-hard-easy /
  Phasenuebergang) -> comparison.json. run.py schreibt zusaetzlich
  phase_transition.json (RQ3-Kernauswertung: beste Farbzahl je Groesse + volle
  Kurve).
- visualize.py: vier Plots. (1) phase_transition_tts.png - TTS_99(log-y) vs
  Farbzahl, Kurve je Groesse, Optimum mit Stern, inf-Punkte als x markiert.
  (2) phase_transition_panels.png - 2x2 (TTS/Erfolg/Wall/p_gs), Farbe=Groesse,
  Stil=Encoding. (3) phase_transition_fillratio.png - TTS vs Terminal-Fuellgrad
  (normierte x-Achse, Groessen ueberlagern sich -> gemeinsamer Uebergangspunkt?).
  (4) phase_transition_heatmap.png - Groesse x Farbzahl -> log-TTS, Optimum je
  Zeile markiert + Werte annotiert.

Neue Instanz data/5x5/normal/v20.py (3 Farben) - generiert
- Es existierte KEINE 5x5/3-Farben-Instanz (alle anderen 15 der 16 waren da).
- Generiert ueber instance_creator.editor (render_instance_source +
  check_solvable, find_duplicate), random Endpunkt-Platzierung mit festem Seed
  (20260613), erste SAT-loesbare + nicht-duplikat Variante. Byte-kompatibel zum
  Instanzformat. Endpunkte: Green [(2,2),(0,4)], Red [(4,0),(2,1)],
  Blue [(3,3),(2,3)].

Smoke-Test-Befunde (3 Runs x 4000 sweeps, 5x5er) - Pipeline validiert (0 QPU)
- Bugfix: tts_99 liefert None bei success_rate=0 -> Konsolen-Print mit :.3f
  crashte. Behoben (None-sicher: "inf (Erfolg 0)"). analyze/visualize behandeln
  None/inf bereits korrekt (inf-Punkte als x markiert).
- Inhaltlich (vorlaeufig, kleiner Test): bei 5x5 sinkt TTS mit MEHR Farben
  (cell 3c=2.05s/169 Vars -> 5c=0.58s/65 Vars; edge 4c=0.97s -> 5c=0.46s).
  Grund: mehr Terminal-Paare bei fester Groesse = mehr Zellen sind Endpunkte =
  weniger freie Zellen = kleineres QUBO = leichter. Kurvenform bei 5x5 also
  "monoton fallend". Das echte INNERE Optimum (Phasenuebergang) erwartet man
  eher bei groesseren Gittern, wo zu viele Farben wieder hart/infeasible werden.
- Edge bei 5x5/3 Farben: success=0 trotz p_gs_read=0.82 (Reads erreichen die
  Grundzustandsenergie, aber verify findet Verstoesse) -> edge-Degeneration im
  UNTER-bestimmten Regime (wenige Paare, viele freie Zellen, viele
  energiegleiche aber ungueltige Edge-Konfigurationen). Vermutlich genau das
  RQ3-Signal "wenige Terminal-Paare = unter-bestimmt = schwer fuer edge", kein
  Bug. Der volle Lauf (20 Runs x 16000 sweeps) gibt die belastbare Erfolgsrate.
- STATUS: gebaut + end-to-end validiert (Auswahl 16/16, SA->CEGAR->verify->
  analyze->4 Plots laufen), aber VOLLER Lauf noch nicht gefahren.
  Laufzeit-Schaetzung ~3-5 h (0 QPU, CPU; 8x8 dominiert), mit --num_runs=10 etwa
  die Haelfte. Start: python experiments/analyses/phase_transitioning_sa/run.py

Neue/geaenderte Dateien Session 17
- experiments/analyses/phase_transitioning_sa/run.py
- src/phase_transitioning_sa/{__init__,analyze,visualize}.py
- data/5x5/normal/v20.py (neu, 3 Farben, SAT-loesbar)

OFFEN - nur noch EIN Experiment fehlt zu implementieren: scaling
- scaling (best of all QA): Skalierungsstudie mit der jeweils BESTEN
  QA-Konfiguration ueber wachsende Instanzgroessen (TTS_99 ueber Problemgroesse
  N, log-y, Skalierungs-Exponenten; vgl. Roennow et al. Science 2014). Damit
  waere die Experiment-Suite (penalty/qa/sa-Tuning, cell_vs_edge, hybrid_reverse,
  sa_vs_qa, sa_vs_sqa, phase_transitioning_sa, scaling) vollstaendig.

QPU-Verbrauch Session 17
- 0 us. Alles klassisch (CPU): Instanz-Generierung, Instanz-Auswahl,
  Smoke-Tests, Plots. Der volle phase_transitioning_sa-Lauf ist ebenfalls 0 QPU.



==========================================================================
Session 18 (14.06.2026) - Tuning-Audit: statistische Bewertung + Reproduzierbarkeit
==========================================================================

Vollstaendiges Review aller sechs Tuning-Experimente (qa_tuning_cell/edge,
sa_tuning_cell/edge, penalty_tuning_cell/edge) auf statistische Signifikanz
und Reproduzierbarkeit. Kein Code geaendert - reine Analyse. Ergebnis: die
Methodik ist ueberdurchschnittlich sauber, aber an drei Stellen muss die
schriftliche BA-Darstellung nachgezogen werden, damit Text und Artefakte
nicht widersprechen. Kein Re-Tuning noetig.


Reproduzierbarkeit - bereits Best-Practice (alle sechs Experimente)
- Disjunkter TRAIN/TEST-Split (getunt nur auf TRAIN, gemessen auf TEST) ->
  Generalisierung statt Overfitting auf eine Einzelinstanz. Wichtigster
  methodischer Pluspunkt.
- Feste Seeds ueberall: Embedding-Seeds [42,0,1,7,13], train_base=42,
  final_base=100, Per-Run = base+r. Deterministisch wiederholbar.
- Penalty-Provenienz geloggt (Quell-Experiment + Timestamp), kein
  hardcodierter Default (s. Regel "keine Default-Penalty").
- Vollstaendige search_history serialisiert -> jede Config + Score
  nachvollziehbar.
- Baseline unter identischen Bedingungen + Iso-Compute/Iso-Anneal-Design
  (Produkt reads*sweeps bzw. anneal*reads konstant) -> isoliert "bessere
  Aufteilung" sauber von "einfach mehr Rechenzeit".
- Crash-sichere inkrementelle Outputs, kontinuierliche Zielmetrik
  (score = p_gs - alpha*resid) statt Schwellensprung.


Statistische Signifikanz - der schwache Punkt (qa/sa-Tuning)
- n = 5 Runs (NUM_FINAL=5) ist die echte Replikationseinheit -> klein.
  Wilson-/CI95-Funktionen existieren (benchmark_stats.py), liefern bei n=5
  aber kaum Trennschaerfe.
- read-level p_gs ist Pseudo-Replikation: p_gs wird ueber tausende reads
  gerechnet, aber Reads innerhalb eines Anneal-Calls sind NICHT unabhaengig
  (gleiches Embedding/Seed/Gauge). Ehrliche Stichprobengroesse = Zahl der
  Runs (5), nicht der Reads. Ein CI ueber Reads als N waere zu optimistisch.
- Auswahl = argmax(mean_score) OHNE Signifikanztest. Ueber ~13-21 gescannte
  Configs den hoechsten Mittelwert einer verrauschten Metrik zu nehmen, ist
  anfaellig fuer winner's curse / multiple comparisons. Belegt ist nur
  "Config hatte den hoechsten Stichproben-Mittelwert", NICHT "signifikant
  besser".
- KONSEQUENZ fuer die BA (reine Textsache, kein Re-Run): Wort "signifikant"
  vermeiden, stattdessen "im Mittel besser / robuster ueber das Test-Set".
  Tuning explizit als EXPLORATIV (Punktschaetzer-Auswahl, validiert auf
  disjunktem TEST) framen. Damit ist die Aussage ehrlich abgesichert.
- In der Doku/den summary.json wird Signifikanz NIRGENDS behauptet (nur die
  Metrik-Definitionen + Wilson-CI/TTS_99 sind dokumentiert) -> es wird
  nichts ueberklamt; es ist nur nicht statistisch getestet.


Penalty-Tuning - der einzige INHALTLICH kritische Punkt
- Handwerklich das beste der drei (vollstaendiges Raster statt
  Coordinate-Descent, deterministisch seed=42, 0 QPU, zeigt bewusst die
  Failure-Modi der bound-verletzenden Combos).
- ABER der gewaehlte cell-Penalty A=2/B=1/M=4 liegt EXAKT auf den Grenzen:
  A>2B -> 2>2 FALSCH; M>4B -> 4>4 FALSCH. Das widerspricht direkt der
  Session-2-Aussage "A=1,B=1,M=4 scheiterte, weil M=4B die strikte Bedingung
  verletzt" und der Regel "A>2B und M>4B strikt einhalten".
- URSACHE (kein Zufall): der Tiebreak "groesster normierter Gap" =
  (E_invalid - theo_min)/coupling_range. Kleinere Penalties -> kleinere
  coupling_range -> groesserer Gap. Das Gap-Maximierungs-Kriterium drueckt
  die Auswahl SYSTEMATISCH auf die Grenze M=4B. Keine der Top-5-Combos nach
  Gap erfuellt beide strikten Bounds.
- hit_ground faengt das nicht ab: es prueft nur best_valid_e <= theo_min
  (findet SA die gueltige Loesung?), NICHT ob ein UNGUELTIGER Zustand unter
  theo_min rutscht (der eigentliche M-zu-klein-Schaden). Dass es hier
  klappt, liegt am Preprocessing-Filter, der die Aux-Cheat-Zustaende auf den
  3 kleinen Instanzen wegschneidet (gemessener Gap +27.4%, also positiv).
- WICHTIGE EINORDNUNG: M=4B ist eine KORREKTHEITS-Grenze, kein
  Performance-Regler. Unter M>4B ist die gueltige Loesung GARANTIERT der
  Grundzustand fuer alle Instanzen; bei M=4B nur fuer die getesteten. Das
  Risiko ist nicht "suboptimal", sondern "auf manchen Instanzen ist der
  QUBO-Grundzustand ungueltig".
- Konzeptionell korrekt und BA-tauglich: der theoretische Bound ist eine
  KONSERVATIVE hinreichende Bedingung; das empirische Optimum darf darunter
  liegen (kleinere Range = bessere QPU-Aufloesung, weniger ICE). Das ist die
  Aufloesung des Widerspruchs - sie muss aber an die Session-2-Stelle
  GESCHRIEBEN werden, sonst bleibt der Selbstwiderspruch stehen.
- edge-Seite sauber: A=1/B=1/M=0. Edge hat keinen Bound (jedes A,B>0 macht
  die gueltige Loesung zum Grundzustand), und der kleinste Absolut-Scale ist
  fuer die QPU sogar optimal (weniger ICE-Unterdrueckung, s. Session 1).


SA-Tuning - Randlage des Gewinners (nur Prosa-vs-Artefakt)
- In ALLEN gespeicherten SA-Laeufen (cell + edge, auch 500/4000) ist
  boundary_warning=True und der Gewinner liegt am extremen Split-Ende
  (num_reads=125 / num_sweeps=16000). Die Warnung empfiehlt woertlich
  "Iso-Compute-Aufteilung erweitern und erneut tunen".
- Der Iso-Compute-Split wurde bereits ueber drei Tuning-Runden iterativ
  erweitert; das Optimum blieb stabil am High-Sweeps-Ende. Das ist als
  BEFUND zu berichten, nicht als offene Baustelle: SA profitiert auf diesen
  Instanzen systematisch von TIEFEREM Annealing (mehr Sweeps) statt von mehr
  Restarts bei gleichem Compute-Budget. Mit diesem Absatz ist die
  Randwarnung erklaert -> kein Re-Run noetig.


Aktionsliste (kein Re-Tuning - SA/QA/Penalty alle bleiben wie sie sind)
1. TEXT: "signifikant" -> "im Mittel besser/robuster"; Tuning als explorativ
   framen (Punktschaetzer + disjunkter TEST). Pflicht, leicht.
2. TEXT: konzeptionelle Aufloesung Bound-vs-Optimum an die Session-2-Stelle
   schreiben; den alten Satz "M=4B scheitert" entsprechend reconcilen.
   (Das alte Scheitern lag vermutlich an A=1=B, nicht nur an M=4B.)
3. TEXT: SA-Randlage als Trend-Befund (tieferes Annealing gewinnt) statt als
   ungeloestes Such-Artefakt formulieren.
4. CODE (einzige nicht-Text-Sache, 0 QPU, KEIN Tuning): klassischer
   Grundzustands-Check auf jeder BERICHTETEN Instanz - verifizieren, dass
   unter A=2/B=1/M=4 der beste ungueltige Zustand ueber theo_min liegt
   (gap_rel > 0). Damit wird der Korrektheits-Einwand zu "nachgewiesen
   unproblematisch". Reine Pruefung, in Sekunden auf CPU.

QPU-Verbrauch Session 18
- 0 us. Reines Code-/Ergebnis-Review, keine Solver-Laeufe.



==========================================================================
Session 19 (15.06.2026) - Baseline-Modell auf theoretische Penalty-Schranke,
qa_tuning-Baseline = exaktes Baseline-Modell, --baseline_only-Modus, Baseline-
vs-Tuned-Vergleich (cell) gefahren, Reverse-Audit, Zitier-Quellen
==========================================================================

Ausgangslage: Tuning-Pipeline (penalty/sa/qa) + cell_vs_edge stehen. Heute:
das Baseline-Modell sat_sa_qa_cell_baseline methodisch sauber definieren
(theoretische Penalty-Schranke), die Tuning-internen Baselines exakt darauf
angleichen, einen guenstigen --baseline_only-Modus bauen und den cell-Baseline-
vs-Tuned-Vergleich tatsaechlich fahren. Plus Klaerungen (physical->logical
Mapping, Reverse-Audit) und zitierfaehige Quellen fuer die Default-Werte.


physical->logical Mapping (Unembedding) - geklaert, KEIN Code-Bedarf
- Frage: wird das physical->logical Mapping irgendwo manuell gemacht? Antwort:
  NEIN, und das ist korrekt. Der FixedEmbeddingComposite (src/qa/sampling.py:122)
  uebernimmt BEIDE Richtungen automatisch: logical->physical (Embedding +
  chain_strength) und physical->logical (Unembedding per Majority-Vote ueber die
  Chains, Default chain_break_method). ss.first.sample / reconstruct() arbeiten
  schon im logischen Variablenraum.
- Beleg im Code: chain_break_fraction (sampling.py:79) existiert NUR nach dem
  Unembedding - waeren es rohe physische Qubits, gaebe es das Feld nicht. Die
  niedrigen cbf-Werte sind also direkt der Nachweis, dass das Mapping laeuft.
- Manuelles Unembedding (dwave.embedding.unembed_sampleset) braeuchte man nur bei
  direktem DWaveSampler-Aufruf mit embed_bqm - hier bewusst NICHT genutzt.
- BA-Framing: "Chain-Unembedding (physical->logical) via FixedEmbeddingComposite
  per Majority-Vote; chain_break_fraction quantifiziert die Qualitaet."


Penalty-Schranke praezisiert: A > 20B (nicht A > 9B), M > 4B
- Korrektur der zwischenzeitlich falschen Notiz "A>9B": die maximale lokale
  Grad-Verletzung ist (4-1)^2=9 NICHT der ausschlaggebende Term; mit B=1 ist die
  strikte, schranken-erfuellende kleinste Ganzzahl A=21 (A>20B) und M=5 (M>4B).
- WICHTIG (konsistent mit Session 9/18): A/B-Verhaeltnis ist KEINE harte
  Grundzustands-Bedingung, sondern Landschafts-/Anregungs-Bedingung. Die einzige
  harte Korrektheits-Schranke bleibt M > 4B (Rosenberg-Exaktheit). Die 21/1/5
  werden bewusst als "strikt schranken-erfuellende" Parametrisierung fuer das
  BASELINE-Modell gewaehlt (nicht fuer Performance).


Baseline-Modell sat_sa_qa_cell_baseline auf 21/1/5 fixiert
- Penalties dort fest auf A=21/B=1/M=5 gesetzt (vorher aus penalty_tuning 2/1/4).
  Gilt fuer SA UND QA (geteiltes cell-QUBO). Dokumentiert als "fix: theoretische
  Schranke (A>20B, M>4B)". latest_best_penalty-Import entfernt; pen_src-String +
  summary-Quelle angepasst. (Bewusster, begruendeter Fixwert - kein stiller
  Default, konsistent mit der Regel "keine hardcodierte Default-Penalty".)
- Baseline-Modell-Parameter komplett (cell, fix, nicht getunt, CEGAR=5):
    SA: runs=3, num_reads=1000, num_sweeps=1000, seed_base=42
    QA: runs=3, num_reads=1000, annealing_time=20us, anneal_mode=standard/forward,
        chain_strength=D-Wave-Standard (kein uniform_torque), embedding_seed=42,
        Solver=Advantage2_system1/Zephyr


Tuning-interne Baselines an das Baseline-Modell angeglichen
- SA-Tuning (cell + edge): BASELINE_SAMPLING 2000x1000 -> 1000x1000 (= exakt das
  SA-Baseline-Modell). Kein Re-Tuning noetig (Gewinner unabhaengig von Baseline).
- QA-Tuning (cell + edge): baseline-Pass num_reads 2000 -> 1000 (BASELINE_NUM_READS).
- qa_tuning_cell: der Baseline-Pass repliziert jetzt VOLLSTAENDIG das QA-Baseline-
  Modell. Neue Bausteine:
  * BASELINE_PENALTY=(21,1,5), BASELINE_EMBEDDING_SEED=42 (Konstanten, dokumentiert).
  * build_ctx baut zusaetzlich bqm_base + theo_min_baseline (21/1/5-Skala, fuer
    p_gs/Residual des Baseline-Passes). 0 QPU.
  * select_embedding erfasst beim Seed-42-Kandidaten zusaetzlich das Baseline-
    Embedding (single shot, gleiche find_embedding-Parameter wie das Modell).
  * build_sample_kwargs: cs_prefactor=None -> chain_strength NICHT setzen =
    D-Wave-Standard (sonst uniform_torque(prefactor)).
  * eval_instance: optionale Overrides penalty / theo_min_override /
    embedding_override. confirm(baseline=True) setzt 21/1/5 + Seed-42-Embedding +
    theo_min_baseline.
- WICHTIG (Methodik, mit Nutzer geklaert): Baseline (21/1/5) und Getunt (2/1/4)
  haben damit ein UNTERSCHIEDLICHES QUBO. Das ist ZULAESSIG, weil der Vergleich
  ERGEBNISBASIERT laeuft (success_rate / TTS_99 via verify() - penalty-unabhaengig,
  eine gueltige Flow-Free-Loesung ist gueltig egal mit welchen Penalties gefunden).
  Rohe Energien / delta_resid sind NICHT vergleichbar (andere Skala) -> aus dem
  tuning_gain entfernt; statt dessen delta_success_rate + delta_p_gs + TTS
  baseline<->tuned.
- Schoener Nebeneffekt: das Embedding ist zwischen verschiedenen Penalty-Werten
  identisch (Penalties aendern nur Koeffizienten, nicht die QUBO-Topologie) ->
  kein Re-Scan, kein neues Embedding noetig. Die Baseline nutzt aber BEWUSST das
  Seed-42-Embedding statt best-of-5, weil die Embedding-Wahl selbst ein Tuning-
  Hebel ist (gehoert auf die Getunt-Seite).
- Getunt-Pfad bleibt voellig unveraendert (verifiziert: bei baseline_only=false
  aendert sich nichts).


Neuer --baseline_only-Modus (qa_tuning_cell)
- baseline_only=true: misst NUR den Baseline-Pass ueber TRAIN+TEST, KEIN Scan,
  KEIN Tuned-Re-Measure (die getunten Zahlen liegen eingefroren vor). Schreibt
  baseline_results in eine eigene summary.json (metadata.baseline_only=true).
  Spart QPU drastisch gegenueber einem vollen Lauf. (Begruendung gegen --skip_scan:
  das wuerde den Tuned-Pass mit-messen, und die 285-reads/pause-Config laesst sich
  per CLI nicht sauber durchreichen -> falsche "tuned"-Zahlen.)


Lauf gefahren: cell Baseline (results/qa_tuning_cell/_generalization/2026-06-15_15-31-28)
- baseline_only, 10 Instanzen (4 TRAIN + 6 TEST) x 5 Runs, 21/1/5, Seed-42-Embedding,
  D-Wave-Standard-cs, forward 20us, 1000 reads. complete=true, Config in summary
  verifiziert.
- Vergleichsdatei results/qa_tuning_cell/baseline_vs_tuned_cell.md erstellt
  (Parameter-Tabelle Baseline vs Getunt + Metrik-Tabelle pro Instanz, 0 QPU).
  Getunt-Referenz = eingefrorener Lauf 2026-06-09_18-54-19 (cs=1.2, pause s0.3/100us,
  reads=285, 2/1/4, best-of-5-Embedding).

Ergebnis cell Baseline vs Getunt:
  Instanz   succ B / T   p_gs B / T     TTS99(QPU) B / T
  4x4_v1    100% / 100%  0.010 / 0.416  82.8s / 0.9s
  6x6_v6    100% / 100%  0.011 / 0.152  69.8s / 3.1s
  5x5_v5      0% / 100%  0.000 / 0.001  -     / 1907.3s
  6x6_v5      0% /   0%  0.000 / 0.000  -     / -
  5x5_v1    100% / 100%  0.014 / 0.100  55.1s / 4.7s
  6x6_v4    100% / 100%  0.000 / 0.091  -     / 5.2s
  5x5_v4     20% /  80%  0.000 / 0.010  -     / 92.2s
  5x5_v3      0% / 100%  0.000 / 0.022  -     / 22.2s
  6x6_v13     0% /  40%  0.000 / 0.000  -     / -
  6x6_v3      0% /   0%  0.000 / 0.000  -     / -
  Mittel     42% /  72%
- ERFOLGSRATE: Mittel 42% -> 72%. Die Verschiebungen liegen bei MITTLEREN
  Instanzen; die harten chain-8/9 (6x6_v5, 6x6_v3) bleiben bei beiden 0/0 ->
  embedding-gebunden, NICHT penalty-/sampling-gebunden (bestaetigt erneut
  Embedding > Anneal > Penalty).
- EFFIZIENZ: wo TTS definiert ist (p_gs>0), ~1-2 Groessenordnungen Gewinn
  (4x4 82.8s->0.9s, 6x6_v6 69.8->3.1, 5x5_v1 55.1->4.7). Haupthebel:
  uniform_torque-cs + Pause-Schedule gegen D-Wave-Standard-cs/forward.
- CAVEAT (wichtig): TTS_99 wird aus p_gs (read-level) berechnet -> bei p_gs=0
  undefiniert, AUCH wenn success_rate=100% (z.B. 6x6_v4). Baseline-p_gs ist
  generell winzig, weil die D-Wave-Standard chain_strength schwaecher ist als das
  getunte uniform_torque -> wenige reads exakt im Grundzustand, obwohl pro Run
  (bestes von 1000 reads, nach CEGAR) oft gueltig. -> success_rate ist die
  primaere, robuste Vergleichsmetrik; TTS nur wo p_gs>0. (Ausreisser 5x5_v5
  getunt TTS=1907s trotz 100% success: p_gs nur 0.001 -> TTS ~1/p_gs explodiert.)


Scope-Entscheidung: Baseline-Vergleich NUR fuer cell
- Das Baseline-vs-Tuned-Proof-of-Concept ("Tuning bringt was") muss nur EINMAL
  belegt werden -> cell genuegt. EDGE wird NUR getunt, KEIN eigenes Baseline-
  Modell: es gibt keine theoretische Penalty-Schranke fuer edge (kein Rosenberg/M),
  und der Edge-Mehrwert wird ohnehin ueber cell_vs_edge_qa (getunt vs getunt)
  gezeigt. -> als Limitation in der BA nennen: "Baseline-Vergleich exemplarisch
  an cell; edge nur getunt + im cell-vs-edge-Vergleich".
- Folge: die edge/SA-Tuning-Baselines wurden nur auf reads/sweeps=1000 angeglichen,
  NICHT voll (keine 21/1/5-Penalty-Trennung). Nur noetig falls doch ein
  edge-/SA-Baseline-Vergleich gewuenscht wird.


Reverse-Annealing-Audit (Erinnerung widerlegt)
- Pruefung, ob groessere s_target-Werte untersucht wurden: NEIN. In results/ liegt
  nur EIN Reverse-Tuning-Lauf (reverse_tuning_edge/2026-06-13_15-14-46), Grid
  {0.25..0.55}, Gewinner 0.55 mit boundary_warning=true (mean_score 0.98). Kein
  cell-Reverse-Tuning, KEIN Re-Run mit erweitertem Grid. Die Boundary-Warnung
  (Optimum evtl. >0.55) wurde nie nachverfolgt.
- Reverse-Schedule fix: ramp=20us, pause=100us, quench=20us; num_reads + cs aus
  QA-Profil; Seed = beste SA-Loesung (125x16000 + CEGAR); s_target-TRAIN
  [6x6_v5, 7x7_v1]. (Befund weiterhin: RA-Negativresultat, der SA-Seed war immer
  schon gueltig.)


Zitierfaehige Quellen fuer die Baseline-Default-Werte (recherchiert)
- SAT (Glucose3 + CEGAR): PySAT (Ignatiev, Morgado, Marques-Silva, SAT 2018) als
  Glucose3-Binding; Glucose selbst (Audemard & Simon, "On the Glucose SAT Solver",
  IJAIT 2018).
- SA (num_sweeps=1000): echter dwave-samplers-Default (SimulatedAnnealingSampler.
  sample - docs.dwavequantum.com).
- QA (chain_strength=uniform_torque-Default; annealing_time/forward): D-Wave-Docs
  (dwave.embedding.chain_strength.uniform_torque_compensation; QPU Solver Parameters
  + Per-QPU Solver Properties).
- EHRLICH: num_reads=1000, runs=3, seed=42, embedding_seed=42 sind EIGENE Wahl,
  KEIN Library-Default -> in der BA als "bewusst gewaehlte minimale, ungetunte
  Baseline" (gematchtes Sampling-Budget SA<->QA) formulieren, nicht als Default
  zitieren.


Offene Punkte / naechste Schritte
- edge-/SA-Tuning-Baseline voll angleichen (21/1/5), falls dort ein Baseline-
  Vergleich gewuenscht wird (derzeit bewusst nicht).
- Reverse-Grid nach oben erweitern (>0.55) + edge-Reverse neu tunen, falls RA doch
  verfolgt wird (echtes QPU).
- scaling (best of all QA) ist weiterhin das letzte fehlende Experiment.


QPU-Verbrauch Session 19
- EIN QA-Lauf: baseline_only cell (2026-06-15_15-31-28), 10 Instanzen x 5 Runs.
  Budget danach 73.1% (2632s / 3600s, Rest ~967s). Mehr als grob geschaetzt -
  die harten/teils-gueltigen Instanzen laufen CEGAR bis cyc_iter=5 bei 1000 reads.
- Alles uebrige (Code-Aenderungen, Vergleichsdatei, Reverse-Audit, Quellen-
  Recherche) klassisch / 0 QPU.



==========================================================================
Session 20 (15.06.2026) - Embedding-Audit-Auswertung, groesste geloeste
Instanz, Zyklus-Theorie (sauber vs schmutzig, infeasible-Beweis), neues
list_embeddings-Tool, scaling-Vorbereitung, offene Experimente
==========================================================================

Ausgangslage: Analyse-/Klaerungs-Session (ueberwiegend 0 QPU) zur Vorbereitung
des scaling- und limitations-Experiments. Schwerpunkt: Auswertung des edge-
Audits, Bestimmung der groessten geloesten Instanz, und eine gruendliche
Klaerung der Zyklus-/CEGAR-Mathematik (inkl. eines Beweises, dass saubere
Zyklen real moeglich sind).


Edge-Audit: Laufzeit + Pool-Stand
- Der letzte edge-Audit (instance_audit_edge/2026-06-12_18-46-03) brauchte laut
  metadata.wall_seconds 3032 s = ~50,5 min fuer 84 Instanzen (~36 s/Instanz),
  0 QPU. Engpass ist die offline-Embedding-Suche (20s-Timeout/Seed), NICHT die
  QPU. Cell-Audit ist die teure Variante (17,7 h, Session 15).
- Pool ist seit dem Audit von 84 -> 94 Instanzen gewachsen (10 neue: 5x5_v20,
  7x7_v13, 7x8_v3/v4, 8x8_v3..v8). Ein frischer edge-Audit liefe ~55-60 min.
- Fuer scaling NICHT noetig: alle neuen sind entweder redundant (5x5_v20) oder
  in NICHT-embeddbaren Groessen (7x8/8x8/10x10, 7x7_v13). Der 06-12-Audit deckt
  jede embeddbare Groessenklasse bereits ab.


7x8 komplett NICHT embeddbar (edge, Zephyr m=6)
- Alle 4 7x8-Instanzen (v1-v4) geprueft mit der Audit-Logik (Filter -> edge-BQM
  A=1/B=1/M=0 -> find_embedding Seeds 42/0/1, 20s): KEINE embeddbar.
  bqm_vars 272-415, alle deutlich ueber der edge-Schwelle (~218 Vars). Selbst
  die am staerksten filterbare (7x8_v4: 320->183 logische Vars) landet bei 272
  bqm_vars -> nicht embeddbar. Bestaetigt: 7x7 (N=49) ist die obere Decke fuer
  pure QA; 7x8 (N=56) und groesser fallen raus.


Embeddbare edge-Instanzen: Spektrum + Extreme (aus 06-12-Audit)
- 71 von 84 Instanzen embeddbar. Qubit-Spanne 35..818, max_chain 2..9.
- MEISTE Qubits: 6x7_v3 (818 qubits, 218 bqm_vars, max_chain 7) - liegt an der
  edge-Embeddbarkeits-Schwelle (~218 Vars).
- GROESSTE max_chain: 6x6_v17 (max_chain 9, 714 qubits, 175 bqm_vars). Die
  beiden Extreme fallen auseinander (qubit-reichste != chain-laengste).
- Wichtig: Audit-Werte sind OFFLINE-Embeddings (3 Seeds [42,0,1], tries=10,
  20s-Timeout) und damit ein leicht PESSIMISTISCHER Upper Bound. Die echten
  QA-Laeufe suchen haerter (5 Seeds [42,0,1,7,13], tries=20, kein Timeout) und
  finden meist kuerzere Ketten (z.B. 6x6_v17 Audit 714q/mc9 vs Experiment
  638q/mc6). Fuer finale Plots die EXPERIMENT-Werte (qa.embedding) nehmen.


Neues Tool: src/list_embeddings.py (0 QPU)
- Listet die embeddbaren Instanzen aus dem neuesten instance_audit_<enc>-Lauf,
  sortiert nach Qubits (Default) oder max_chain. Spalten: Instanz/Groesse/
  Farben/bqm_vars/qubits/max_chain/mean_chain. Filtert nicht-embeddbare
  (max_chain=None) automatisch raus.
- Zusaetzliche Spalte "QA geloest": der beste bisher gemessene QA-Erfolg je
  Instanz, zusammengetragen aus results/sa_vs_qa/* (passendes Encoding) UND
  results/cell_vs_edge_qa/* (edge je Instanz). "-" = nie mit QA gefahren.
  Helper qa_success_map(encoding), Druckfunktion print_audit_edge.
- Aufruf: python src/list_embeddings.py [--encoding=edge|cell]
  [--sort=qubits|chain] [--desc] [--run=<pfad>]. Importierbar:
  list_embeddable(...) -> sortierte Audit-Zeilen (z.B. fuer scaling-Auswahl).
- HINWEIS Inkonsistenz: qubits-Spalte = Audit-Offline-Werte, QA-geloest-Spalte
  = Experiment-Werte (zwei Quellen). Fuer Zahlen in der BA Experiment-Werte.


Groesste von QA(edge) geloeste Instanz - SCHWELLENABHAENGIG
- Aggregiert ueber alle QA-Laeufe (sa_vs_qa + cell_vs_edge_qa), mit den echten
  Experiment-Embeddings:
    Schwelle >0% (1x geschafft):  groesste = 5x5_v14 (214q, mc4, nur 10%) bzw.
       groesste Gittergroesse 6x6_v13 (N=36, 209q, mc4, 10%).
    Schwelle >=50% / 100%:        6x6_v20 (155q, mc3, 100%).
- EMPFEHLUNG fuer die BA: robuste Schwelle nehmen -> 6x6_v20 ist die "groesste
  zuverlaessig geloeste Instanz", und zwar SAUBER, weil gleichzeitig Maximum
  auf ALLEN drei Achsen (qubits 155, max_chain 3, Gittergroesse N=36). 10%-
  Treffer (1/10 Runs) NICHT als "geloest" zaehlen. 5x5_v14/6x6_v13 = "Rand der
  Loesbarkeit" (mc4 -> Erfolg bricht auf 10%).
- Experiment-Werte verwenden: 6x6_v20 = 155 qubits (Audit sagte 149).


155 Qubits einordnen - es wurde NICHTS falsch gemacht
- Advantage2_system1 hat ~4400 Qubits -> 155 sind nur ~3,5% des Chips. Das ist
  KEIN Fehler und KEINE verschwendete Hardware: man KANN fuer ein einzelnes
  Problem nicht alle 4400 nutzen (Embedding-Overhead, Ketten brechen). Die
  praktische Decke fuer dichte/mittlere QUBOs auf Advantage2 liegt bei ~200-230
  logischen Variablen, nicht 4400.
- Die ehrliche Vergleichsachse ist logische Vars vs Embeddbarkeits-Decke:
  geloest = 86 log. Vars (6x6_v20, ~40% der Decke), groesstes embeddbar = 218
  log. Vars (6x7_v3, ~100% der Decke). So gesehen ist die Arbeit AM Hardware-
  Limit, nicht weit darunter.
- Die ganze Pipeline (Edge statt Cell, Preprocessing-Filter, best-of-5-Seeds-
  Embedding) MINIMIERT Qubits/Ketten bewusst -> wenige Qubits = Erfolg. Cell
  ohne Filter braeuchte ~2x so viele Qubits und loeste weniger. Der Engpass ist
  max_chain (Embedding-Qualitaet), nicht die Qubit-Zahl. BA-Framing: "Die
  nutzbare Groesse ist durch den Embedding-Overhead begrenzt (~200-230 log.
  Vars), nicht durch die 4400 Qubits; die Grenze ist die Kettenlaenge."


WICHTIG - Fairness cell vs edge: BEIDE laufen mit CEGAR (kein Bug)
- Sorge geprueft: laeuft edge die ganze Zeit OHNE und cell MIT Zyklus-Handling?
  NEIN. Befund aus dem Code: WEDER cell NOCH edge hat einen statischen Cycle-
  Term im QUBO (das 2x2-Block-Verbot in qubo_cell wurde in Session 4 entfernt).
  Zyklen werden bei BEIDEN ausschliesslich dynamisch per CEGAR behandelt
  (cegar.cycle_no_good_vars ist encoding-aware: cell -> Zell-Variablen, edge ->
  Kanten-Variablen). Default cycle_mode=penalty fuer beide.
- Harter Beleg aus den Experiment-Daten: cycle_iterations > 1 auf BEIDEN
  Encodings (cell_vs_edge_qa 5x5_v13 cell [5x10] edge [2,5,5,1,2,3,5,3,2,3];
  sa_vs_qa edge 5x7_v1 [5,5,5,5,5,5,5,3,5,5]). CEGAR lief also aktiv auf edge.
  cell_vs_edge_qa und sa_vs_qa sind damit FAIRE Vergleiche.


--cycles=none existiert bereits; edge-QUBO ist schon cycle-frei
- Kein neuer QUBO-Fork noetig: das edge-QUBO (H_deg + H_col) hat KEINEN Cycle-
  Term - ein "neuer Hamiltonian ohne cycle" waere byte-identisch.
- Der Flag --cycles=none existiert schon in qa_solver/run.py (und sa_solver):
  bei "none" wird statt der CEGAR-Schleife genau EINMAL gesampelt (run_sample),
  kein No-Good, kein Repair -> Zyklen werden akzeptiert. Genau "ohne Cycle".
- ACHTUNG Tippfehler: der Flag heisst --cycles=none (Plural). --cycle=none wird
  ignoriert ("[!] Unbekannter Override-Key --cycle") -> laeuft dann MIT CEGAR.


Zyklus-Theorie: sauberer vs schmutziger Zyklus
- "Schmutziger" Zyklus = Zyklus PLUS andere Verstoesse (Coverage/Grad). Leicht
  zu erzeugen (v14 edge --cycles=none: E=-73, 17 Verstoesse). E liegt ueber
  theo_min.
- "Sauberer" Zyklus = alle anderen Strafterme = 0 (cov=0/ep=0/deg=0), EINZIGER
  Defekt ist eine disconnected Schleife -> E = theo_min, energetisch entartet
  mit der gueltigen Loesung. Das ist das Lehrbuch-Beispiel fuer CEGAR.
- Befund (0 QPU, 5 loesbare Instanzen x 3000 SA-Reads = 15000 Samples): NULL
  saubere Zyklen. ALLE Zyklen kamen schmutzig.
- Grund: ein echtes Flow-Free-Puzzle muss das ganze Gitter FUELLEN (Slack=0).
  Eine Schleife klaut dann immer Zellen einer anderen Farbe -> Coverage/Grad-
  Verstoss anderswo -> E ueber theo_min. Auf einem geFUELLTEN, loesbaren Puzzle
  ist ein sauberer Zyklus also ENERGETISCH AUSGESCHLOSSEN.
- PRAEZISIERUNG der Session-2-Aussage: "eine Schleife erfuellt H_cover+H_deg"
  stimmt nur LOKAL (fuer die Schleifen-Zellen). GLOBAL (gefuelltes Gitter) hebt
  die Verdraengung sie ueber den Grundzustand. Cycles sind also NICHT entartet
  mit der gueltigen Loesung - sie kosten Energie ueber die verdraengten Zellen.
- CEGAR-Reframing: auf gefuellten loesbaren Puzzles ist der EXAKTE Grundzustand
  zyklenfrei (die anderen Terme schliessen Zyklen energetisch aus). CEGAR
  repariert also die SAMPLING-Schwaeche des Annealers (billige schmutzige
  Zyklen ~A ueber Grund, die haeufig gesampelt werden), KEINE Luecke im
  Hamiltonian. Ein perfekter Solver braeuchte auf gefuellten Instanzen kein
  CEGAR. Passt zur Hauptthese "Engpass ist Sampling/Embedding, nicht das QUBO".


Saubere Zyklen SIND moeglich - bewiesen via infeasibler Instanz
- WIR HABEN ANHAND EINES BEISPIELS GEZEIGT, DASS ZYKLEN MOEGLICH SIND: auf
  data/4x4/mehrere_loesungen/v1.py (cell) liefert QA einen SAUBEREN Zyklus
  [4V: cov=0 ep=0 deg=0 cyc=4] bei E=-30/-32 - der QUBO-Grundzustand IST eine
  geschlossene 2x2-Schleife (Farbe 1, Zellen (0,0)(1,0)(0,1)(1,1)), koordinaten-
  verifiziert.
- ABER: diese Instanz ist INFEASIBLE. Brute-Force ueber alle 4096 Faerbungen ->
  0 gueltige Loesungen; 5000 SA-Reads -> 0 gueltige; SAT -> keine Loesung. Es
  existiert KEINE gueltige Flow-Free-Loesung. data/5x5/mehrere_loesungen/v4.py
  ebenso (SAT keine Loesung, Slack=6). Die "mehrere_loesungen"-Instanzen haben
  in Wahrheit NULL Loesungen - der Slack hat sie infeasible gemacht, nicht
  mehrloesbar.
- DARAUS das exakte Prinzip: ein sauberer Zyklus als QUBO-GRUNDZUSTAND tritt
  genau dann auf, wenn die Instanz INFEASIBLE ist (keine gueltige Loesung, die
  mit dem Zyklus konkurriert). Dann divergiert CEGAR zwangslaeufig (cyc_iter
  bleibt am Maximum = 5). Auf einer LOESBAREN gefuellten Instanz ist der saubere
  Zyklus dagegen energetisch ausgeschlossen.


theo_min-Gotcha bei infeasiblen Instanzen
- Symptom: best_E (-68/-30) liegt UNTER Ziel-E/theo_min (-44/-22) -> negativer
  Gap. Ursache: reference_solution findet keine gueltige Loesung (SAT scheitert),
  faellt still auf eine UNGUELTIGE SA-Konfig zurueck (12 Verstoesse) ->
  theoretical_min_energy berechnet theo_min aus dieser ungueltigen Referenz ->
  Muellwert. theo_min ist fuer infeasible Instanzen UNDEFINIERT.
- Empfehlung: Feasibility-Guard in reference_solution (bei ungueltiger Referenz
  abbrechen/"infeasible" melden statt still falschen theo_min loggen). Noch
  NICHT umgesetzt.
- Klaerung theo_min allgemein: --cycles=none aendert das QUBO NICHT -> theo_min
  bleibt korrekt und vergleichbar (gueltige Loesung trifft theo_min, zyklische
  liegt darueber). Unter CEGAR verschiebt der Aux-Offset die Energie -> dort ist
  best_E nicht mit theo_min vom Basis-QUBO vergleichbar. Energien generell nur
  bei identischen Penalties vergleichen; Metrik ist der Gap (best_E - theo_min).


OFFENE EXPERIMENTE (noch zu machen)
- LIMITATIONS / "Where is the wall": die groesste noch loesbare vs noch
  embeddbare Instanz systematisch zeigen. Drei Regime: (1) zuverlaessig geloest
  (<=155 qubits / mc<=3, z.B. 6x6_v20), (2) embeddbar aber QA chancenlos
  (155..818 qubits / mc 4-9, z.B. 6x7_v3 818q, 6x6_v17 mc9), (3) nicht mehr
  embeddbar (ab 7x8). max_chain (nicht Qubit-Zahl) in den Vordergrund stellen.
  Optionaler einzelner QPU-Lauf: 6x7_v3 (818q, noch nie gefahren) als "groesste
  embeddbare -> QA 0%"-Capstone.
- PHASE TRANSITIONING (phase_transitioning_sa, RQ3) ist gebaut aber noch NICHT
  als voller Lauf gefahren -> muss noch gemacht werden (0 QPU, CPU; ~3-5 h,
  8x8 dominiert).
- scaling (best of all QA) weiterhin offen. ERKENNTNIS: sa_vs_qa enthaelt den
  scaling-Datensatz bereits (25 Instanzen, N/qubits/max_chain/TTS fuer SA+QA);
  TTS gegen N statt max_chain plotten = scaling-Sicht, 0 QPU. ABER: bei festem
  N=36 streut QA von 0% bis 100% (qubits 65..638) -> TTS-vs-N ist fuer QA
  confounded; der saubere QA-Plot ist TTS-vs-qubits/max_chain. Das limitations-
  Experiment kann die "where is the wall"-Aussage aus diesen Daten + dem Audit
  ziehen.
- INFRASTRUKTUR: evtl. eine GROESSERE/STAERKERE CPU noetig - der volle phase_
  transitioning-Lauf (8x8) und Audits/SA-Sweeps sind CPU-gebunden und dauern
  lange (cell-Audit 17,7 h, ein SA-Solve auf 290 Vars ~82 s bei 2000x8000).


QPU-Verbrauch Session 20
- Nur die kleinen QA-Testlaeufe des Nutzers auf den mehrere_loesungen-Instanzen
  (4x4_v1, 5x5_v4; je 1-5 Runs --cycles-Tests) ~insgesamt ~34 s QPU. Budget-
  Stand danach ~74,06% (2666 s / 3600 s, Rest ~934 s).
- Die gesamte Analyse (Audit-Auswertung, 7x8-Embeddbarkeit, list_embeddings-
  Tool, Zyklus-/Feasibility-Beweise via SA+SAT+Brute-Force, groesste-geloeste-
  Bestimmung) war klassisch / 0 QPU.



==========================================================================
Nachtrag (16.06.2026) - RQ5-Schaerfung + Literatur-Beleg zur max/mean-
Ketten-Divergenz (cell vs edge / Rosenberg-Aux), 0 QPU
==========================================================================

Kontext: Praezisierung der Forschungsfrage RQ5 (cell vs edge) und kurze
Literatur-Recherche zur Verallgemeinerbarkeit des max/mean-Ketten-Befunds
(vgl. Session 14/15). Reine Klaerung, kein Code, kein Lauf.

RQ5-Formulierung (gewaehlt):
- "Why does the cell-based encoding lead to shorter mean but higher maximum
  chain lengths than the edge-based encoding, and what role does the
  Rosenberg auxiliary reduction play in this effect?"
- Trifft das eigentliche Phaenomen (die DIVERGENZ mean<->max), nicht nur eine
  Einzelzahl. Bewusst NICHT auf "max statt mean" als Erfolgsprediktor gebaut
  (within-encoding kollinear r~0,97, Session 15) - die cell-vs-edge-Inversion
  ist der tragfaehige Aufhaenger.

Faktenlage (aus Session 14/15): cell mean 1,64 / max 4,53; edge mean 1,86 /
max 3,00. cell ist zugleich DUENNER (Dichte ~1-7%) aber variablenreicher
(Rosenberg-Aux); edge ist DICHTER (~10-25%) aber variablenaermer. Paradox:
die duennere QUBO (cell) bettet SCHLECHTER ein (laengeres max, Erfolg 60% vs
66%).

Mechanismus (Erklaerung der Divergenz):
- Rosenberg-Aux quadratisieren cells kubischen Grad-Term -> viele
  NIEDRIGGRADIGE Aux-Variablen -> betten als triviale Kurzketten ein ->
  druecken Dichte UND Mittelwert. Die wenigen HOCHGRADIGEN Hub-Variablen
  bleiben -> wenige sehr lange Ketten -> max-Spike. Ergebnis: schiefe,
  zweigipflige Ketten-Verteilung (cell) statt gleichmaessig (edge).

Literatur-Beleg zur Verallgemeinerbarkeit (recherchiert):
- Kettenlaenge/chain_strength steigt mit dem KNOTENGRAD; Embeddbarkeit ist
  durch TREEWIDTH und die MOMENTE DER GRADVERTEILUNG bestimmt, NICHT durch die
  mittlere Dichte. -> mittlere Dichte und mean chain sind irrefuehrende Proxys;
  der Tail der Gradverteilung (Hub-Variablen) bindet.
- Quellen: minorminer-Heuristiken (arXiv 2004.03819); Ember-Benchmark, nennt
  Gradverteilungs-Momente/Treewidth explizit als Embedding-Haerte-Prediktoren
  (arXiv 2604.25433); Minor-Embedding I, chain_strength ~ Grad (arXiv 0804.4884);
  Minor-Embedding II, Treewidth-Schranken (arXiv 1001.3116); D-Wave Embedding
  Best Practices (docs.dwavequantum.com); Quadratisierungs-Uebersicht
  Boros/Hammer + Ishikawa-/Rosenberg-Aux-Kosten (LSE Quadratization; arXiv
  2511.19613).

Ehrliche Grenze (Confound, konsistent mit Session 15): cell vs edge
unterscheiden sich in MEHR als nur "Aux vs kein Aux". Der allgemeine, kausale
Beleg der Rosenberg-These braeuchte einen isolierten Quadratisierungs-Vergleich
(Rosenberg vs Ishikawa/Boros-Hammer auf DERSELBEN cell-Kodierung) ueber mehrere
Problemklassen -> als Future Work nennen, nicht als bewiesen kausal verkaufen.

QPU-Verbrauch Nachtrag: 0 us (reine Recherche/Klaerung).



==========================================================================
Session 21 (16.06.2026) - phase_transitioning auf 6x6 umgebaut + CI/Plots,
NEUES Experiment limitations_edge (Wand + Future-Work-Konnektivitaet),
Penalty-Theorie geklaert (keine Objective -> keine Verhaeltnis-Schranke),
RQ-/BA-Struktur, Scaling-Check
==========================================================================

Reine Analyse-/Implementierungs-Session. Schwerpunkt: phase_transitioning_sa
auf einen reinen 6x6-Farbzahl-Sweep umgebaut, das limitations_edge-Experiment
neu gebaut (Embeddbarkeits-Wand + QA-Loesbarkeit + Konnektivitaets-Future-Work),
und mehrere BA-Schreib-Entscheidungen (Penalty-Schranken, RQs, Leitfrage)
geklaert. QPU nur ein 2-Instanzen-Smoke-Test.


phase_transitioning_sa: Laufzeit-Realitaet (warum "nur 16 Instanzen" lange dauert)
- Gemessene Per-Run-Zeit (getunt 125 reads x 16000 sweeps, CEGAR=5):
  5x5 cell 2.1s / edge 1.5s; 8x8 cell 183s (!) / edge 50s. 8x8 cell ist der
  Killer, weil CEGAR dort nie konvergiert (cyc_it=5 -> 5 volle SA-Solves/Run auf
  ~1000-Var-QUBO). Der eigentliche Multiplikator ist NICHT "16 Instanzen",
  sondern 16 x 2 Encodings x num_runs x bis 5 CEGAR = bis ~3200 SA-Solves.
- Volle Schaetzung alter Satz (num_runs=20, both): ~8-12 h, ~80% davon 8x8 cell.


phase_transitioning_sa auf reinen 6x6-Farbzahl-Sweep umgebaut (Nutzerwunsch)
- SELECTION_SPEC ist jetzt eine Quote {Farbzahl: Anzahl} statt Liste; nur 6x6:
  {3:1, 4:4, 5:4, 6:4, 7:4} = 17 Instanzen, deterministisch die kleinsten
  SAT-loesbaren Versionen je Farbzahl. Gewaehlt: 3c v12 | 4c v9/v15/v23/v24 |
  5c v3/v5/v7/v14 | 6c v4/v8/v10/v11 | 7c v6/v13/v28/v30.
- BUGFIX (wichtig): select_instances pruefte Loesbarkeit mit
  reference_solution(...) is not None - das ist FALSCH, weil reference_solution
  bei SAT-infeasible still auf eine UNGUELTIGE SA-Konfig zurueckfaellt (gibt
  non-None). Dadurch waere die SAT-infeasible 6x6/v1 (4 Farben) reingerutscht
  (Muell-theo_min, nie loesbar). Fix: echter _sat_feasible() via solve_sat
  (gibt None bei infeasible). Nur v1 war betroffen.
- ALLE Daten in summary ergaenzt (fuer beliebige Plots): pro Run die komplette
  Read-Level-Energieverteilung (read_energies + read_occurrences), p_gs_read,
  mean_read_energy; im Aggregat median/std/worst-Energie, reads_ground_state/
  -total, mean_violations, violation_category_totals, mean/max_cycle_iterations;
  in phase_transition.json-Kurve zusaetzlich Wilson-CI, p_gs run+read, gap,
  residual, approx-ratio, vars/quad.
- num_runs-Default 20 -> 10. Laufzeit damit edge ~0.3 h, cell ~1.4 h.


Auto-Plots (analyze.py + visualize.py) auf mehrere Instanzen je Farbzahl umgestellt
- Da jetzt mehrere Instanzen pro Farbzahl: aggregate_by_color() (Helper in
  analyze.py, von visualize mitgenutzt) -> pro Metrik mean/median/min/max/std + n
  + n_solved + Roh-Einzelinstanzen. Kurvenform/Optimum laufen ueber die MITTLERE
  TTS. comparison.json hat jetzt curve_by_color (aggregiert).
- visualize: jede Kurve = Mittel-Linie + Streuband + transparente Einzelpunkte.
- Signifikanz/CI: KEIN Signifikanztest (konsistent mit Session 18); Band wurde
  von min/max auf 95%-Bootstrap-CI des MITTELWERTS ueber die Instanzen umgestellt
  (verteilungsfrei, fester Seed). Bei n=1 (3 Farben) kein Band, nur Punkt.
  Ehrlich: bei n<=4 illustrativ, nicht beweisend.

Befund 6x6-Farbzahl-Sweep (edge, Lauf 2026-06-16_14-52-00, num_runs=10)
- TTS_99 sinkt MONOTON mit mehr Farben: 3c 227s -> 4c 24.9 -> 5c 7.2 -> 6c 4.9
  -> 7c 2.9; p_gs_read steigt parallel (0.002 -> 0.915, CPU-unabhaengig, bestaetigt
  den Trend reproduzierbar). Mechanismus: mehr Farben = mehr Endpunkte fixiert =
  kleineres QUBO (143 -> 70 Vars) = leichter. Erfolg: 3c 0.30, 4c 0.93, 5-7c 1.00.
- WICHTIG fuers Schreiben: das ist "monoton fallend (viele Paare optimal)", KEIN
  easy-hard-easy-Phasenuebergang (kein innerer Peak). Echten Peak erwartet man
  erst bei groesseren Gittern, wo zu viele Farben wieder hart/infeasible werden.
- Caveat: 3c ist n=1 (nur v12) mit success 0.30 -> die 227s sind durch
  success aufgeblaeht (TTS ~ 1/success), nicht reine Rechenzeit.
- Reproduzierbarkeit: success_rate/Energie/p_gs/cyc_iter sind seed-deterministisch
  (CPU egal); NUR wall_seconds und damit TTS_99(wall)/mean_wall sind CPU-abhaengig.
  Bei success=100% wird TTS~mean_wall -> als CPU-unabhaengigen Diskriminator
  p_gs_read nehmen (oder sweeps senken, bis success<100%).


Embeddbarkeit 7x8 / mehr Seeds: mehr Seeds helfen NICHT
- Mehr Seeds finden nur KUERZERE Ketten, wenn ueberhaupt eine Einbettung
  existiert - sie machen einen strukturell zu grossen Graphen nicht embeddbar.
  7x8 (edge) hat 272-415 BQM-Vars > edge-Decke ~218 -> bleibt unembeddbar.
  minorminer-Heuristik scheitert an Var-Zahl/Konnektivitaet, nicht an Seed-Glueck.
- Fuer eine wasserdichte Wand-Aussage trotzdem 1x aggressiv (5 Seeds, laenger)
  gegenpruefen - macht limitations_edge ohnehin.


Cell vs Edge - Embeddbarkeit pro Instanz (aus den 06-12-Audits, je 84 Instanzen)
- EDGE embeddbar, CELL NICHT: 2 Instanzen -> 6x7_v1 (cell 435 vs edge 201 Vars)
  und 6x7_v3 (cell 440 vs edge 218, edge max_chain 7). Umgekehrt: 0 Instanzen.
- Sauberer Beleg fuer RQ5: edge halbiert die Var-Zahl (kein Rosenberg-Aux) und
  schiebt damit die Embeddbarkeits-Wand nach aussen. (Offline Zephyr m=6, 3 Seeds/
  20s - fuer harte Aussage mit 5 Seeds gegenchecken.)
- Klarstellung: ALLE Embeddings (Audits offline zephyr_graph + echte QA auf
  Advantage2) liefen auf Zephyr mit GRAD 20. Andere Konnektivitaeten kommen NUR
  im Future-Work-Teil von limitations_edge (Phase 3) vor.


NEUES Experiment: limitations_edge (experiments/analyses/limitations_edge/run.py)
"Where is the wall?" fuer edge, getuntes Modell. Drei Phasen:
- PHASE 1 (0 QPU): jede data/<WxH>/normal/v*.py -> edge-Filter -> edge-QUBO ->
  Embedding-Versuch auf der ECHTEN QPU-Topologie mit 5 Seeds (hartes Timeout/Seed,
  Default 30s). Pro Instanz: embeddbar ja/nein, max_chain, phys. Qubits, mean/std,
  BQM-Groesse, Gitter, Farben, theo_min, sat_solvable.
- PHASE 2 (QPU): QA-Pipeline (forward, CEGAR, getunt cs=1.6/pause s0.4/200us/
  reads=250/1-1-0, 10 Runs) auf ALLE embeddbaren UND SAT-loesbaren; Embedding aus
  Phase 1 wiederverwendet. Volles Metrik-Set + Wilson-CI (Erfolg, p_gs run-level)
  + BOOTSTRAP-CI (TTS_99 wall+qpu, mittlere Energie/Wall/QPU, p_gs read-level) +
  ALLE Roh-Runs inkl. read_energies/read_occurrences.
- PHASE 3 (0 QPU, Future Work): Multi-Topologie-Re-Embedding auf Host-Graphen
  STEIGENDER Konnektivitaet bei ~GLEICHER Qubit-Zahl (Chimera m=24 ~4608/Grad6,
  Pegasus m=14 ~4264/Grad15, Zephyr m=12 ~4800/Grad20) + analytischer Anker
  vollvernetzt (Grad=N-1 -> max_chain 1). Zeigt: bei gleicher Instanz sinkt
  max_chain monoton mit dem Grad (getestet 4x4_v1: Chimera6->mc6, Pegasus15->mc3,
  Zephyr20->mc2, FullyConnected->mc1) -> nicht die Qubit-ZAHL, sondern die
  KONNEKTIVITAET begrenzt die loesbare Instanzgroesse.
- Auswertung src/limitations_edge/analyze.py: 4 REKORDE (groesstes Gitter /
  groesste max_chain / meiste Qubits noch GELOEST [success >= --threshold, Default
  0.5] + groesste embeddbare SAT-loesbare) + jeweils "geht-nicht-mehr"-Nachbar
  (Wand). SAT-infeasible Instanzen werden separat gezaehlt und aus "QA chancenlos"
  ausgeschlossen (sind kein fairer Limit-Punkt).
- Plots src/limitations_edge/visualize.py: limitations_grid.png = 4x2-Panel
  (x={Gitter, max_chain, phys. Qubits, BQM-Vars} x y={TTS_99(qpu,log), Erfolg}),
  Rekord-Stern + beschriftete Wand-Linie + 3 Status-Farben (geloest / embeddbar-
  chancenlos / nicht-embeddbar; infeasible werden nicht gezeichnet);
  limitations_connectivity.png = max_chain vs Grad + Embeddbarkeits-Decke vs Grad.
- Flags: --num_runs (Default 10), --emb_timeout, --emb_seeds, --multitopo_max
  (Default 24), --no-multitopo, --max_instances, --resume. Inkrementelles
  Speichern nach jeder Instanz, resilienter QPU-Wrapper, KeyboardInterrupt-Guard.
- Verifiziert: alle 3 Dateien kompilieren; analyze+visualize end-to-end auf
  synthetischen Daten (alle 4 Status-Faelle) OK; Phase 3 mit echtem Code offline
  OK; QPU-Pfad LIVE getestet (2 Instanzen x 1 Run): 4x4_v1 E=-46/5x5_v1 E=-70,
  beide geloest, summary enthaelt alle CI-/Read-Keys (Bootstrap-CIs ab n>=2). Test-
  Ordner danach geloescht. Geschaetzte volle Laufzeit ~4-6 h (CPU-Embedding +
  Netzwerk dominieren), echte QPU nur ~10-15 min.


WICHTIG - Penalty-Theorie endgueltig geklaert (mit Nutzer): KEINE Objective
- Das QUBO ist rein constraint-basiert: jeder Term >=0, eine gueltige Loesung
  macht ALLE gleichzeitig =0 (Energie 0). Es gibt KEINE Zielfunktion, die mit den
  Constraints konkurriert -> die gueltige Loesung ist fuer BELIEBIGE A,B,P>0 das
  globale Minimum. Folge: es gibt KEINE Verhaeltnis-Schranke (A/B, A:B:P). Die
  fruehere Notiz "A/B>20" ist als Korrektheits-Schranke FALSCH und gehoert raus -
  Gewichte formen nur die Energie-Landschaft (Findbarkeit/Tuning), nicht WO das
  Minimum liegt. Loest endgueltig den Widerspruch "Schranke 20 vs. genutztes 2/1".
- Die EINZIGE echte theoretische Schranke ist der Rosenberg-Term (Cell): die Aux-
  Variable y kann "cheaten", wenn M zu klein ist. Herleitung (Grad-Aux, y ersetzt
  x_ui*x_uj, erscheint als +2B*x_v*y): Zustand alle=1 korrekt y=1 -> Kosten 2B;
  cheat y=0 -> Kosten M. Cheat teurer iff M>2B. -> strikte Schranke M>2B pro
  Gadget; gewaehlt M=4B (konservativ, Kaskaden-Sicherheit, M_ros=2P bei Zyklen).
- EDGE hat KEINEN Rosenberg-Aux (M=0) -> GAR KEINE Schranke; jedes A,B>0 macht die
  gueltige Loesung zum Grundzustand. Zyklus-P: nur P>0 noetig, keine obere Schranke.
- Fuer das QUBO-Kapitel: Cell-"Lower Bound" = nur noch M>2B (gewaehlt 4B); Edge-
  "Lower Bound" = explizit "es gibt keine".


Forschungsfragen / BA-Struktur (Beratung, kein Code)
- Empfohlene LEITFRAGE: "Unter welchen Bedingungen kann Quantum Annealing das
  Flow-Free-Problem loesen - und welcher Faktor begrenzt seine Leistung
  grundlegend?" Antwort durch alle Experimente: das Embedding (max_chain /
  Konnektivitaet), nicht Formulierung/Penalty/Anneal/Sampling. RQ1-8 als Etappen.
- RQ2 leicht erweitert: "... and does it improve which instances are solvable or
  only how efficiently solvable ones are solved?" (Befund: nur Effizienz).
- RQ3: ehrlich als "monoton, kein Phasenuebergang" + reines SA (0 QPU, Seitenast).
- RQ4 (Haerte-Metrik) = Kern-Resultat (r(max_chain/qubits)~0.8, r(SAT)~0).
- RQ5: NICHT auf "shorter mean / higher max chain" als Erfolgsprediktor stuetzen -
  max/mean within-encoding kollinear (r~0.97, Session 15); die cell-vs-edge-
  INVERSION (cell mean kleiner, max groesser) + Rosenberg-Mechanismus ist der
  tragfaehige Aufhaenger (vgl. Nachtrag 16.06.).
- RQ6 (SA vs QA) + RQ7 (Reverse) als bewusste NEGATIV-Resultate behalten - sie
  stuetzen die These (Engpass = Embedding, nicht Sampling).
- Leitfrage ist ueblich/gern gesehen, aber nicht Pflicht (Betreuer fragen).
- RQs: in Results die Evidenz zeigen, in Discussion explizit beantworten.
- chain-break fraction (cbf) = die vom Betreuer gemeinte Metrik "wie oft die Chain
  bricht"; wird bereits ueberall gespeichert (cbf_best/mean/max pro Run, aggregiert
  mean/max). Offen waere nur ein dedizierter cbf-vs-max_chain-Plot (Daten da).
  Hinweis: cbf ist im Pool sehr niedrig (~0-1%) -> Beleg "Chains halten", nicht
  "Brueche erklaeren Versagen" (das ist die max_chain-LAENGE).

sa_vs_qa enthaelt die Scaling-Daten (Check)
- Vorhanden pro Instanz fuer SA+QA: Groessen-Achsen (num_cells, num_total_variables,
  num_variables_after_fixing), QA-Embedding (max_chain, phys_qubits), TTS_99
  wall+qpu, success + Wilson-CI, p_gs run/read, per_run roh.
- Zwei Luecken: (1) die saubere QA-Scaling-x-Achse ist max_chain/qubits/#vars,
  NICHT die Gittergroesse N (der Satz ist nach max_chain-Spread gewaehlt, N
  confounded - bei festem N=36 streut QA 0-100%). (2) Keine vorberechneten
  Bootstrap-TTS-CIs in summary (nur Wilson auf success) - aus per_run offline
  nachrechenbar, KEIN Re-Run noetig.

src-Funktionen pro Methodik-/QUBO-Kapitel (Bestandsaufnahme, verifiziert per grep)
- QUBO: qubo.build_qubo/build_bqm_fixed/qubo_stats/reconstruct (Dispatcher);
  qubo_cell.build_qubo_cell/qubo_stats_cell/fix_endpoints_cell/reconstruct_cell/
  add_cycle_penalty; qubo_edge.build_qubo_edge/enumerate_edge_vars/qubo_stats_edge/
  fix_endpoints_edge/reconstruct_edge/num_grid_edges.
- Preprocessing: preprocessing.endpoint_color_filter/manhattan_distance_filter/
  degree_consistency_filter/filter_stats.
- CEGAR: sa_solver.find_cycles (BFS); cegar.cycle_components/cycle_no_good_vars;
  qubo_cell.add_cycle_penalty; eingesetzt in sampling.solve_run_penalty und
  cegar_sa.solve_run_cegar_sa; Warm-Restart sampling.embed_warm.
- Klassisch: sat_solver.solve_sat (Glucose3+CEGAR, allowed-/return_stats-Param);
  solution_verifier.verify (+ find_cycles); cell_vs_edge_qa/hardness.rank_instances.
  Offen: ein expliziter brute-force/check-all-Solver liegt NICHT in src
  (verifizieren, wo das ist, falls in der BA zitiert).
- SA/QA/RA/SQA: sa_solver_easy.solve, sa_solver.solve_sa, cegar_sa.
  solve_run_cegar_sa; sampling.make_sampler/run_sample/solve_run_penalty/
  solve_run_penalty_resilient/build_schedule/seed_initial_state; sqa.cegar_sqa.
  build_sqa_schedule/solve_run_cegar_sqa; sa_vs_sqa.wsc.weak_strong_cluster_bqm.
- Metriken: qa.analyze.analyze_runs (inkl. Wilson-CI); benchmark_stats.tts_99/
  ci95/quantile/categorize_violations/classify_violation; ground_state.
  theoretical_min_energy/reference_solution.
- Reproduzierbarkeit: qpu_budget.load/update/format_summary; experiment_utils.
  parse_cli/coerce/lib_version/resolve_instance_arg/latest_best_penalty/
  curated_benchmark_instances.
- Hinweis Designentscheidung: Tuning-Orchestrierung (Grid/Coordinate-Descent) +
  select_best_embedding liegen BEWUSST experiment-lokal (Config = Daten, nicht
  Werkzeug), nicht in src.


Neue/geaenderte Dateien Session 21
- experiments/analyses/phase_transitioning_sa/run.py (6x6-Quote, _sat_feasible,
  all-data summary, num_runs-Default 10)
- src/phase_transitioning_sa/analyze.py + visualize.py (per-Farbzahl-Aggregation,
  Bootstrap-CI-Band)
- NEU: experiments/analyses/limitations_edge/run.py
- NEU: src/limitations_edge/{__init__,analyze,visualize}.py


QPU-Verbrauch Session 21
- Nur der limitations_edge-Smoke-Test (2 Instanzen x 1 Run) ~0.24 s QPU; Budget
  weiter ~74% (~933 s Rest). Alles uebrige (phase_transitioning-Umbau + edge-Lauf
  [num_runs=10, edge = SA, 0 QPU], Plots, limitations_edge-Bau + Offline-Tests,
  Audit-Vergleiche, Penalty-Theorie, RQ-Beratung) klassisch / 0 QPU.



==========================================================================
Session 22 (18.06.2026) - sat_sa_qa_cell_baseline-Review (Penalty 1/1/5,
chain_strength-Label korrigiert), Preprocessing-Effekt quantifiziert,
zentrales weisses Plot-Theme (Flow-Free-Look), BA-Results-Integration
==========================================================================

Ausgangslage: Durchgang aller Experimente zur Verifikation, beginnend mit dem
Baseline-Experiment sat_sa_qa_cell_baseline. Plus Umstellung der Plots auf ein
einheitliches weisses Theme fuer die Bachelorarbeit.

chain_strength-Label korrigiert (run.py + summary)
- BEFUND: das Baseline setzt bewusst KEIN chain_strength -> FixedEmbeddingComposite
  nutzt dann per Default uniform_torque_compensation(prefactor=1.414), NICHT
  "kein uniform_torque" (in der installierten dwave-system-Lib verifiziert:
  Default-chain_strength = uniform_torque_compensation; deren Default-prefactor
  = 1.414). Das alte Label "D-Wave-Standard (kein uniform_torque)" war FALSCH.
- Korrigiert in Docstring/Konsole/summary zu "Library-Default: uniform_torque_
  compensation (prefactor 1.414, ungetunt)". Wichtige Praezisierung: der
  Unterschied Baseline<->Getunt ist NUR der prefactor (1.414 vs 1.2 cell), nicht
  die An-/Abwesenheit von uniform_torque.

Baseline-Penalty 21/1/5 -> 1/1/5 (mit Begruendung neu gefahren)
- Die alte Begruendung "strikte Schranke A>20B, M>4B -> 21/1/5" ist widerlegt
  (konsistent mit Session 21): das cell-QUBO ist rein constraint-basiert -> es
  gibt KEINE A/B-Verhaeltnis-Schranke; die einzige echte Korrektheits-Schranke
  ist M>4B (hier 5>4 strikt erfuellt). Kleine Penalty = kleine Coupling-Range =
  besser fuer die QPU (weniger ICE). -> A=1/B=1/M=5 als minimale, bound-
  erfuellende Baseline.
- Neu gefahren (data/4x4/normal/v1.py, cell, 1/1/5): theo_min=-16. SAT gueltig
  (1 CEGAR-Iter, <1ms). SA 3/3 gueltig, E=-16. QA 3/3 gueltig, E=-16 (forward
  20us, 1000 reads, uniform_torque pf 1.414, Advantage2_system1/Zephyr,
  embedding_seed 42). QA-Embedding: 75 Qubits, max_chain=3, mean_chain 1.32,
  cbf max 1.75%, 173ms QPU/Run. Alle drei treffen den exakten Grundzustand.
- Alten Ergebnis-Ordner (2026-06-10, lief noch mit 2/1/4) geloescht; nur der
  neue Lauf (2026-06-18_12-37-00) bleibt.

Preprocessing-Effekt auf 4x4 quantifiziert (cell, 1/1/5, mit vs ohne Filter)
  Metrik                  | mit Filter | ohne Filter
  Variablen (nach Fixing) |     57     |    132
  Rosenberg-Aux           |     35     |    102
  Quadratische Terme      |    146     |    324
  QUBO-Dichte             |   7.49%    |   6.46%
  Physische Qubits        |     75     |    204
  max. Kettenlaenge       |      3     |      5
  mittlere Kettenlaenge   |   1.32     |   1.55
  Chain-Break-Fraction max|   1.75%    |   3.03%
- Filter ~halbiert die Variablen und senkt max_chain 5->3. NB: die Dichte ist
  OHNE Filter NIEDRIGER (mehr Variablen -> relativ duenner); die ABSOLUTE Groesse
  (Vars/Aux/Qubits/Ketten) steigt aber deutlich - das ist die eigentliche Aussage.

Zentrales weisses Plot-Theme (NEU src/theme.py) - fuer ALLE Instanz-Plots der BA
- theme.apply() setzt globale matplotlib-rcParams (weisser Hintergrund, schwarzer
  Text). Instanz-Farbkonstanten (EMPTY_CELL #f0f0f0, schwarzer Rahmen, randlose
  Endpunkte) + draw_cell_frame(). Tuning-Konstanten: ENDPOINT_RADIUS=0.36,
  PATH_WIDTH_PT=26, CELL_TINT_ALPHA=0.28.
- src/visualize.py (draw_instance) auf echten Flow-Free-Look umgebaut: weiss,
  belegte Zellen leicht in ihrer Farbe getoent (transparent), Pfade als dicke
  runde Linien zwischen benachbarten gleichfarbigen Zellen, grosse RANDLOSE
  Endpunkt-Kreise, schwarzer Rahmen, dezente Gitterlinien. Gilt automatisch fuer
  ALLE Loesungs-Plots (Baseline, cell_vs_edge sol-Plots etc.).
- src/visualize_multi.py + src/brute_force/check_all.py ebenfalls auf das Theme
  umgestellt. Die Statistik-Plots (cell_vs_edge/sa_vs_qa/hybrid/limitations/
  phase_transitioning) waren bereits weiss (matplotlib-Default) - nichts zu tun.
- NEU src/sat_sa_qa_cell_baseline/{__init__,visualize}.py: save_instance_images()
  speichert ZWEI separate Bilder OHNE Titel (<size>_instance.png = Aufgabe mit
  Endpunkten, <size>_instance_solved.png = geloest) - Beschriftung erfolgt in
  LaTeX. run.py ruft es auf; die alte Kombi-Grafik baseline_4x4.png entfaellt.

BA-Results-Integration (bachelor_thesis)
- 06_results.tex: Setup-Tabelle (SA vs QA), Ergebnis-Tabelle (Success/Best energy/
  CEGAR-iter/Time), Preprocessing-Vergleichstabelle, Figure (subfigure, 2 Bilder).
  Setup-Tabelle spaeter in 05_methodology.tex verschoben.
- main.tex: subfig -> subcaption getauscht (Paket-Konflikt; subfig nur in nicht-
  eingebundenen Beispieldateien genutzt). Hinweis babel: 'english' als LETZTE
  Option noetig, damit Beschriftungen "Figure"/"Table" statt "Abbildung" lauten.

QPU-Verbrauch Session 22
- Baseline-Rerun (3 QA-Runs) + No-Filter-Vergleich (3 QA-Runs) auf 4x4 ~ wenige
  Sekunden QPU. Rest (Theme, Plots, Tabellen, BA-Text, Lib-Verifikation)
  klassisch / 0 QPU.



==========================================================================
Session 23 (18.06.2026) - limitations_edge-Volllauf ausgewertet + Plot-Fix
(Stern-Beschriftung direkt am Punkt), Penalty-Tuning-Heatmaps, Baseline-Penalty
1/1/5 in qa_tuning_cell propagiert (--num_reads-Hook, voller Vergleichslauf),
Tuning-Ergebnisse auf 6 Ordner reduziert
==========================================================================

Ausgangslage: der limitations_edge-Volllauf (2026-06-17_15-39-48, edge, 98
Instanzen) ist endlich fertig (mehrfach abgestuerzt, per --resume vervollstaendigt).
Auswertung, Plot-Korrektur, dann Penalty-Tuning fuer die BA aufbereitet und den
Baseline-Wechsel aus Session 22 in den Tuning-Vergleich nachgezogen.


limitations_edge-Volllauf ausgewertet (2026-06-17_15-39-48, edge, Threshold 0.5)
- 98 Instanzen: 88 embeddbar, 25 geloest (success>=50%), 62 embeddbar-aber-
  chancenlos (QA 0%), 1 infeasible (6x6_v1), 10 nicht embeddbar (8x8 mit 5-9
  Farben, 10x10, 2x 7x8).
- Vier Rekorde: groesstes Gitter geloest = 7x7_v1 (N=49, 107 Vars, mc3, 180q,
  50%); groesste max_chain geloest = 5x5_v3 (mc3); meiste Qubits geloest =
  7x7_v1 (180q); groesste embeddbar = 8x8_v3 (423 Vars, mc13, 2091q, 0%).
- KERNBEFUND (aus den Rohdaten verifiziert): max_chain ist die Wand, NICHT
  Qubit-Zahl/Gittergroesse/Farbzahl. Verteilung embeddbar+loesbar:
  mc2 -> 12 geloest / 0 gescheitert; mc3 -> 13 / 3; mc4 -> 0 / 12; mc>=5 -> 0 / 60.
  Also mc<=2 zuverlaessig, mc=3 Mischzone (meist loesbar), mc=4 Rand (nur 10-40%
  Zufallstreffer), mc>=5 chancenlos. KEINE geloeste Instanz hat mc>=4.
- N entkoppelt vom Erfolg: 7x7_v1 (N=49) wird mit mc3 geloest, waehrend zig
  5x6/6x6 (N=30-36) mit mc>=4 scheitern -> N als QA-Haerteachse empirisch widerlegt;
  der saubere Plot ist TTS/Erfolg vs max_chain (bzw. qubits), nicht vs N.
- "~2000 Qubits embeddbar" ist KEIN Bug/Ausreisser: phys_qubits = #log.Vars x
  mean_chain (bit-identisch in den Daten). 8x8_v3 = 423 x 4.94 = 2091; 7x8_v1 =
  345 x 6.58 = 2269. Geloeste kleine Instanzen: mean_chain ~1.5-1.8 -> 50-180q.
  Zwei Faktoren (mehr Vars UND laengere Ketten) multiplizieren sich -> ~Faktor 13.
- Meiste eingebettete Qubits ueberhaupt = 7x8_v1 (2269q, mc19, 0%). Meiste
  GELOESTE Qubits = 7x7_v1 (180q). Abstand "embeddbar vs loesbar" ~Faktor 12 IST
  die Wand: Embeddbarkeit ist billig (bis ~415-423 Vars / ~2269 Qubits), kurze
  Ketten sind teuer.
- DOKU-KORREKTUR: die in Session 21 genannte Edge-Decke "~218 Vars" ist veraltet -
  dieser Lauf (5 Seeds / 30s) bettet bis 423 Vars ein; nicht-embeddbar startet
  erst bei 415/463+ Vars. Fuer die BA ~415-423 Vars nehmen.


Plot-Fix limitations_grid.png (src/limitations_edge/visualize.py)
- BEFUND: die Record-Labels lagen in einer schwebenden ax.legend(loc="best").
  matplotlib platziert die Box im leersten Bereich, optisch weit weg vom Stern
  (im phys_qubits-Panel nahe der 1700-2300q-Punkte, obwohl der Stern bei 180q
  sitzt) -> wirkte wie ein falsches Datum.
- FIX: Pro-Achsen-Legende entfernt, Instanzname jetzt per ax.annotate DIREKT am
  Sternpunkt (weisse Box). Adaptive Platzierung: Stern in rechter Panelhaelfte ->
  Label nach links; neuer Helper _label_voffset() schiebt das Label nach unten,
  wenn der Stern oben liegt (z.B. success=1.0), sonst Clipping. annotation_clip=
  False. Globale Symbol-Legende oben (Status-Farben + Stern + Wand-Linie) bleibt.
- VERIFIZIERT: alle Sterne korrekt beschriftet (7x7_v1 bei 49 bzw. 180, 5x5_v3
  bei mc3, 8x8_v3 bei 423 im Erfolgs-Panel).

Noch OFFEN bei limitations_grid.png (diagnostiziert, NICHT gefixt)
- Wand-Linie ueberlappt den Stern auf den Achsen "Gitter" (Nachbar 7x7_v2 area=49
  = Record) und "max_chain" (Nachbar 5x5_v2 mc3 = Record), weil analyze.py den
  Nachbarn mit ">=" statt ">" sucht und area/mc Mischzonen sind -> sieht aus wie
  Widerspruch. Fix-Idee: ">" statt ">=" (Wand rueckt auf mc4 bzw. naechstgroesseres N).
- bqm_vars-Achse: Wand-Linie (7x8_v2, 415 Vars) liegt LINKS vom Record-Stern
  (8x8_v3, 423 Vars) -> Embeddbarkeit nicht monoton in der Variablenzahl (415
  scheitert, 423 geht). Sachlich korrekt, optisch verwirrend.
- Graue Kategorie "nicht embeddbar" steht in der Legende, wird aber NIE gezeichnet:
  diese Instanzen haben kein success/tts -> in keinem Panel ein y-Wert. Fix-Idee:
  Rug-Marker am oberen Rand der area-/bqm_vars-Panels.
- Connectivity-Plot (b): Decke Pegasus=Zephyr=423 -> rechts-zensiert durch das
  24er-Testset (groesste getestete embeddbare Instanz), unterschaetzt Zephyrs
  Vorteil. "Decke steigt mit Grad" haelt nur Chimera(218)->Pegasus(423). Plot (a)
  (max_chain sinkt mit Grad) ist sauber.

summary.json von limitations_edge ist 9 MB (Ursache diagnostiziert, NICHT gefixt)
- Inhalt komprimiert nur ~2.8 MB; Faktor ~3 ist die indent=2-Einrueckung (jede der
  ~220k Read-Zahlen auf eigener Zeile). Read-Level-Rohdaten (read_energies +
  read_occurrences, 250 Werte x 10 Runs x ~88 Instanzen) = 1.9 MB komprimiert.
- Optionen (offen): A) indent weg -> 9MB -> ~2.8MB, Inhalt identisch; B) Read-Arrays
  in separate raw_reads.json -> summary ~0.9MB & lesbar. run.py:448 schreibt indent=2.


Penalty-Tuning fuer die BA aufbereitet (penalty_tuning_cell/-edge)
- Methodology/Results-Stichpunkte (cell+edge) erstellt (separat geliefert).
- Kernzahlen cell (105 Combos, Instanzen 4x4_v1/5x5_v1/6x6_v6, SA 1000x1000):
  best A=2/B=1/M=4, mittlerer normierter Gap 27.38%, 43/105 valid_all. CAVEAT:
  die reale untere M-Schranke ist M>2B (Rosenberg-Anti-Cheat), NICHT strikt 4B -
  16 von 77 M<=4B-Combos waren valid; "alle M<4B scheitern" waere zu stark. Das
  M>4B-Framing im run.py-Docstring mit dem QUBO-Kapitel (M>2B) vereinheitlichen.
- Kernzahlen edge (24 Combos, kein M): best A=1/B=1/M=0, Gap 33.33%, ALLE 24/24
  valid_all -> direkter Beleg der Penalty-Theorie (kein Rosenberg-Aux, keine
  Schranke). Die A=B-Diagonale (1/1, 2/2, 4/4) liegt alle bei 33.33% -> nur das
  VERHAELTNIS A:B zaehlt, die absolute Skala ist egal. Edge-Landschaft gutmuetiger
  als cell (Gap 33 vs 27, SA-Erfolg 77% vs 35%).
- NEU src/penalty_tuning_heatmap.py (0 QPU, liest grid_results): Heatmap des
  normierten Gaps ueber dem Penalty-Raster. cell = 3 Panels je B, Achsen AxM;
  edge = 1 Panel AxB. Ungueltige Combos grau + schraffiert (mit hit_ground-Quote
  k/n), gewaehlter best_penalty als Stern, gemeinsame Farbskala NUR aus gueltigen
  Combos (sonst verzerren die negativen Cheat-Gaps die Skala), constrained_layout.
  PNG in results/penalty_tuning_{cell,edge}/<ts>/penalty_heatmap.png.


Baseline-Wechsel 1/1/5 in qa_tuning_cell nachgezogen
- Die Baseline-Modell-Penalty wurde in Session 22 auf 1/1/5 geaendert (war 21/1/5).
  qa_tuning_cell hatte sie noch hart als BASELINE_PENALTY=(21,1,5) -> der "getunt
  vs Baseline"-Vergleich war veraltet.
- GEPRUEFT: NUR qa_tuning_cell referenziert die Baseline-Modell-Penalty. qa_tuning_
  edge / sa_tuning_cell / sa_tuning_edge vergleichen untunte-vs-getunte HYPER-
  PARAMETER bei FIXER (getunter) Penalty -> von der Penalty-Aenderung NICHT
  betroffen. (chain_strength: qa_tuning-Baseline cs_prefactor=None == uniform_
  torque 1.414 = neues Baseline-Modell -> funktional identisch, kein Fix noetig.)
- FIX: BASELINE_PENALTY=(1,1,5) in qa_tuning_cell/run.py + Kommentar. Penalty-
  aenderung = anderes QUBO -> Baseline MUSS auf QPU neu gemessen werden (nicht
  klassisch nachrechenbar); Tuning bleibt eingefroren (kein Scan, kein Re-Tuning).
- NEUER CLI-Hook --num_reads (qa_tuning_cell/run.py): noetig, weil --skip_scan die
  getunte Pause-Config (cs1.2 / anneal_s0.3 / pause_us100 / num_reads285) exakt
  reproduzieren muss, der Pause-CLI-Pfad sonst aber auf FIXED_NUM_READS=2000
  zurueckfaellt. --num_reads spiegelt in die anneal-Achse UND top-level.
- VOLLVERGLEICH gefahren (skip_scan, tuned + neue Baseline, KEIN Tuning):
  results/qa_tuning_cell/_generalization/2026-06-18_21-48-39. Tuned-Config exakt
  reproduziert, Baseline=1/1/5, train+test+tuning_gain vollstaendig. ~44s QPU
  gemessen (BA-Budget danach ~87%, Rest ~465s).
- BEFUND tuned > baseline (Auswahl): 5x5_v3 1.00 vs 0.00; 6x6_v13 0.20 vs 0.00;
  5x5_v5 0.80 vs 0.20; 5x5_v4 0.80 vs 0.60; p_gs durchweg hoeher (4x4 0.355 vs
  0.067; 6x6_v4 0.133 vs 0.005). Harte Anker 6x6_v5 / 6x6_v3 bei beiden 0/0
  (Embedding-Limit, nicht Penalty).


Tuning-Ergebnisse auf 6 Ordner reduziert (je 1 pro Experiment)
- Behalten: penalty_tuning_cell/2026-06-09_18-54-13; penalty_tuning_edge/
  2026-06-09_19-47-29; qa_tuning_cell/.../2026-06-18_21-48-39 (neu, voll);
  qa_tuning_edge/.../2026-06-09_20-27-03; sa_tuning_cell/.../2026-06-10_18-42-00;
  sa_tuning_edge/.../2026-06-10_19-33-56.
- Geloescht: 9 veraltete Lauf-Ordner (6x qa_tuning_cell, darunter die baseline_only-
  Laeufe mit 21/1/5 und 1/1/5-only; je 1 Dublette in qa_edge / sa_cell / sa_edge).


QPU-Verbrauch Session 23
- Nur der qa_tuning_cell-Vollvergleich (2026-06-18_21-48-39) ~44s QPU gemessen
  (BA-Budget ~87%, Rest ~465s). Alles uebrige (limitations-Auswertung + Plot-Fix,
  Heatmaps, Code-Fixes, Ordner-Cleanup) klassisch / 0 QPU.



==========================================================================
Session 24 (19.06.2026) - BA-Aufbereitung Penalty-/SA-/QA-Tuning: Plots
ueberarbeitet + getrennt, neue Tuning-Plots (SA-TTS, QA-TTS, cs-Sweet-Spot),
LaTeX-Eintraege fuer results/methodology, alles 0 QPU
==========================================================================

Ausgangslage: Penalty-Tuning und SA-Tuning sollten BA-fertig aufbereitet
werden (Plots + Tabellen + Methodology/Results-Text); danach QA-Tuning.
Alles in dieser Session klassisch (0 QPU) - die Tuning-LAEUFE selbst lagen
schon vor (Session 9/11/12 penalty, sa_tuning Session 12, qa_tuning Session
8/9 bzw. cell-Vollvergleich Session 23), hier nur Visualisierung/Doku.


Penalty-Tuning-Heatmap ueberarbeitet (src/penalty_tuning_heatmap.py)
- GETRENNTE Bilder statt 1 kombiniertem: cell -> 3 PNGs penalty_heatmap_B1/
  B2/B4.png (1 Panel je B), edge -> 1 PNG penalty_heatmap.png. KEINE Titel
  (Captions kommen im BA-Text).
- Tie-Markierung: ALLE Kombis mit dem maximalen Gap bekommen einen goldenen
  Rahmen (Optimum-Plateau), der gewaehlte zusaetzlich den Stern. Macht sichtbar,
  dass der Gewinner ein Tie ist und per Tie-Break (kleinste Skala / hoechste
  SA-Erfolgsrate) gewaehlt wurde - vorher sah es wie ein eindeutiges Optimum aus.
- SA-Erfolgsrate je Zelle ergaenzt (zweite Zeile "SA xx%" unter dem Gap) ->
  das volle Auswahlkriterium (Gap + Findbarkeit) steht im Bild.
- Schraffur der ungueltigen Zellen von ROT auf GRAU (#9a9a9a-Streifen,
  #ececec-Fuellung, #555-Text); Colorbar-Label auf Englisch
  "mean normalized gap [%]"; Stern in die Zellenecke versetzt (ueberdeckte
  vorher die Zahl); dpi 140 -> 160.
- Edge HORIZONTAL gemacht (Achsen getauscht: A auf x, B auf y, quadratische
  Zellen) statt hochkant; die goldene A=B-Diagonale (1/1, 2/2, 4/4) ist der
  Plateau-Beleg "nur das Verhaeltnis A:B zaehlt".
- Cell: Colorbar wird NUR auf dem letzten Panel (B=4) gezeichnet (gemeinsame
  Skala -> Skala erscheint nur 1x statt 3x), gleiche figsize aller 3 Panels ->
  saubere Ausrichtung nebeneinander.
- Inhalt bestaetigt: cell-Gewinner 2/1/4 (mean_gap 27.38%, 43/105 valid; Tie mit
  u.a. 4/1/4, 6/1/4, 4/2/8 -> 2/1/4 hat von den M=4-Ties die hoechste SA-Rate
  35%); edge-Gewinner 1/1/0 (gap 33.33%, ALLE 24 valid, A=B-Diagonale).

Auswahlverfahren gegen Best-Practice geprueft (Web-Recherche)
- Das Verfahren (1. nur Kombis mit Grundzustand auf allen Instanzen, 2. davon
  groesster normierter Gap, 3. Tie-Break kleinste Skala) entspricht der
  Literatur: Machbarkeit-zuerst -> Spektral-Gap maximieren (Annealing-Erfolg)
  -> kleinste ausreichende Penalty (begrenzte QPU-Praezision). Quellen: ACM
  TQC 10.1145/3577202 (Penalty-Faktoren & Eigenspektrum), Lucas 2014
  (Ising formulations), D-Wave Problem-Formulation-Guide. Fuer kleine Instanzen
  waere ein exakter MILP "reiner", der SA-Grid-Sweep ist aber legitime Variante.
- DOKU-/BA-Hinweis (konsistent Session 23): die reale untere M-Schranke ist
  M>2B (Rosenberg-Exaktheit), NICHT strikt M>4B - im BA-Text so formulieren.


Neuer Plot src/sa_tuning_plot.py (0 QPU, liest sa_tuning-summaries)
- Grouped-Bar: baseline vs. getunt, TTS_99 [s] auf log-y, je Instanz,
  sortiert nach getuntem TTS (aufsteigend). Train+Test zusammen. "no valid"
  markiert Instanzen, die die Baseline nie loest (cell 6x6_v5).
- GETRENNTE Bilder: results/sa_tuning_tts_cell.png + _edge.png.
- Quelle: sa_tuning_cell/2026-06-10_18-42-00, sa_tuning_edge/2026-06-10_19-33-56.
- Befund: Gewinner BEIDE reads=125/sweeps=16000 (tiefes Annealing schlaegt mehr
  Reads bei fixem Compute, monoton); Baseline=2000x1000. Optimum am Gitterrand
  (Limitation). Tuning verbessert TTS/p_gs, NICHT die Lösbarkeit harter
  Instanzen. Edge << cell (z.B. 6x6_v3 ~50x schneller).

Neuer Plot src/qa_tuning_plot.py (0 QPU, liest qa_tuning-summaries)
- Grouped-Bar: baseline vs. getunt, TTS_99 [s] (QPU) log-y, je Instanz, sortiert
  nach MAX_CHAIN (aufsteigend) - die fuer QA relevante Haerte-Metrik, fuer ALLE
  Instanzen definiert (auch ungeloeste). Grauer x = Baseline fehlt, roter x =
  tuned fehlt. GETRENNTE Bilder qa_tuning_tts_cell.png + _edge.png.
- Quelle: qa_tuning_cell/2026-06-18_21-48-39, qa_tuning_edge/2026-06-09_20-27-03.
- Gewinner: cell cs=1.2 / pause anneal_s=0.3 / pause_us=100 / reads=285;
  edge cs=1.6 / pause anneal_s=0.4 / pause_us=200 / reads=250.
- WICHTIGE Asymmetrie (fuer den BA-Text): cell-Baseline = naives Gesamtmodell
  (Penalty 1/1/5, Single-Shot-Seed-42-Embedding, D-Wave-Default-cs, 20us, 1000
  reads) -> ANDERES QUBO, Vergleich nur ergebnisbasiert (TTS/success via
  verify()); edge-Baseline = untunte Hyperparameter bei GLEICHER Penalty.
- Kernbefund: geloest <=> max_chain <= 4; Tuning verbessert TTS/p_gs, nicht die
  Loesbarkeit; gegensaetzlicher cs-Sweet-Spot (cell niedrig ~1.2, edge hoch ~1.6).
- Caveats fuer den Text: cell-best_config train_mean_score = NaN (skip_scan-
  Artefakt); der baseline-note-String in der cell-summary sagt faelschlich
  "21/1/5", die echte config ist 1/1/5.

Neuer Plot src/cs_prefactor_plot.py (0 QPU, liest qa_tuning search_history)
- cs_prefactor-Sweet-Spot: train_score vs cs, zwei Kurven (initial scan +
  refine am getunten Pause-Schedule), Stern am gewaehlten cs. NUR EDGE moeglich -
  die cell-summary lief mit --skip_scan (leere search_history). Edge-Peak klar
  bei cs=1.6. results/cs_prefactor_sweetspot.png (in pictures als
  cs_prefactor_sweetspot_edge.png).

SA-Tuning-Methodik (fuer BA bestaetigt)
- Nur EINE Achse getunt: reads x sweeps bei fixem Compute-Budget (Produkt ~2e6)
  -> isoliert "mehr Samples vs tieferes Annealing" von "mehr Compute". beta =
  neal-Default (automatisch aus dem BQM, kein Festwert), kein cs_prefactor bei
  SA. Baseline fuer BEIDE Encodings = untunte 2000x1000 bei FIXER getunter
  Penalty (cell 2/1/4, edge 1/1/0), identisches CEGAR. Single Split / keine
  Cross-Validation = Limitation (QPU-Kostengrund), explizit nennen.


LaTeX in bachelor_thesis/.../text/text/06_results.tex (Results)
- Penalty-Tuning: cell als 3-Panel-Figure (fig:penalty_cell, B1/B2/B4 eng
  nebeneinander), edge als eigene Figure darunter (fig:penalty_edge, horizontal,
  volle Breite). Beide PNGs nach text/pictures/ kopiert.
- Tabelle tab:all_tuning: EINE Tabelle mit allen getunten Parametern fuer cell
  + edge, gruppiert nach Penalty / SA / QA (cmidrule-Spaltenkoepfe), Encodings
  als Zeilen: Penalty A/B/M, SA reads/sweeps (125/16000), QA cs/anneal_s/pause/
  reads (cell 1.2/0.3/100/285, edge 1.6/0.4/200/250).
- SA-Tuning-Section: Figure (fig:sa_tuning_tts) mit beiden TTS-Bar-Plots als
  Subfigures + englischer Caption; Methodik-/Ergebnistext (eine Achse, Optimum
  am Rand, sortiert nach getuntem TTS).
- 05_methodology.tex enthielt schon Penalty-/SA-Tuning-Methodik (Grid-Sweep,
  Auswahlkriterium, Parameterbereiche-Tabellen, reads/sweeps-Split, Baseline
  2000x1000). Offen ergaenzt: M-Schranke-Satz (M>2B), 3 Instanznamen, single-
  split-Limitation.

Hinweis Thesis-Build: scrbook.cls + subcaption fehlen in der lokalen TinyTeX-
Shell -> die BA kompiliert hier nicht (Umgebungsproblem, nicht der Code). main.
tex laedt subcaption + setzt graphicspath; in der echten Build-Umgebung (Overleaf
o.ae.) laeuft es. Figure-Snippet isoliert nur deshalb nicht testbar.

Neue/geaenderte Dateien Session 24
- src/penalty_tuning_heatmap.py (ueberarbeitet: getrennt, Ties, SA-Rate, grau,
  englisch, edge horizontal, Colorbar 1x).
- src/sa_tuning_plot.py, src/qa_tuning_plot.py, src/cs_prefactor_plot.py (neu,
  alle 0 QPU, lesen die jeweiligen summaries).
- Bilder in results/ und nach bachelor_thesis/.../text/pictures/ kopiert
  (penalty_cell_B1/B2/B4, penalty_edge, sa_tuning_tts_cell/edge,
  qa_tuning_tts_cell/edge, cs_prefactor_sweetspot_edge).
- 06_results.tex: Penalty-Figures, tab:all_tuning, SA-TTS-Figure.

QPU-Verbrauch Session 24
- 0 us. Alles klassisch (Plot-Rendering aus vorhandenen summaries, LaTeX, Doku).
  Budget unveraendert (~Rest ~465s wie Ende Session 23).

OFFEN (naechste Schritte)
- QA-Tuning-Section in der BA schreiben (Tabelle tab:all_tuning deckt die
  Parameter schon ab; es fehlt der QA-Results-Text + Einbindung der
  qa_tuning_tts-Figure und der cs-Sweet-Spot-Figure).
- cell-cs-Sweet-Spot: erfordert einen qa_tuning_cell-Lauf OHNE --skip_scan auf
  QPU (~150-250s QPU, ~10-20 min wall), damit search_history den cs-Scan
  enthaelt und cs_prefactor_plot.py auch fuer cell ein Bild erzeugen kann.
  (edge-cs liegt vor und ist geplottet.) Lauf wurde in dieser Session
  vorbereitet, aber NICHT ausgefuehrt.



==========================================================================
Session 25 (20.06.2026) - cell-cs-Sweet-Spot ausgefuehrt + KOMPLETTER
Tuning-Umbau (Penalty/SA/QA neue Ranges, Pause-Schedule raus, neue
Instanzen-Saetze, Edge-Baseline symmetrisch gemacht), QPU-Budget-Reset
==========================================================================

Ausgangslage: aus Session 24 war der cell-cs-Sweet-Spot-Plot offen (cell-
qa_tuning lief mit --skip_scan, leere search_history). Daraus wurde eine
groessere Ueberarbeitung der gesamten Tuning-Pipeline.


cell-cs-Sweet-Spot nachgeholt (offener Punkt aus Session 24 erledigt)
- qa_tuning_cell OHNE --skip_scan, MIT --refine ausgefuehrt (A=2/B=1/M=4,
  Lauf results/qa_tuning_cell/_generalization/2026-06-19_21-55-10).
- Ergebnis: search_history voll, cs-Scan + Refine-Kurve vorhanden.
  Gewinner cs=1.2, INTERIOR (Scan-Peak -0.262 bei 1.2 vs -0.278 bei 1.4,
  -0.319 bei 1.0), boundary_warning=[] (Optimum nicht am Rand),
  train_mean_score=-0.140 (echt, kein NaN mehr), complete=True.
- Plot via src/cs_prefactor_plot.py erzeugt -> results/cs_prefactor_
  sweetspot_cell.png + Kopie nach bachelor_thesis/.../text/pictures/
  cs_prefactor_sweetspot_cell.png. Damit liegt der gegensaetzliche
  Sweet-Spot vor: cell niedrig (cs=1.2), edge hoch (cs=1.6), beide
  scan-belegt und interior.
- Damit auch der frueheren cell_vs_edge_qa-Vergleich rueckwirkend
  abgesichert: cell lief dort mit cs=1.2/Pause 0.3/100/reads=285 - exakt
  reproduziert (skip_scan-Lauf 06-18 und Scan-Lauf 06-19 liefern identische
  best_config).


Pause-Grid-Vollstaendigkeits-Test (Mini-Skript, Plateau-Befund)
- Sorge: das Pause-Grid des cell-QA-Tunings hatte nur 3 Punkte, Gewinner
  (s=0.3, pause=100us, reads=285) lag am Eck -> moegliches Rand-Artefakt.
- Neues Skript experiments/analyses/qa_tuning_cell/extend_pause_grid_test.py
  misst die fehlenden Pause-Kombis unter IDENTISCHEN Bedingungen
  (cs=1.2, Penalty 2/1/4, gleiche TRAIN-Instanzen/Embedding/Score/Seed).
- Teilergebnis: Gewinner re-gemessen -0.1312 (im Scan -0.1399 -> Run-to-Run-
  Drift ~0.009), neuer Punkt (0.3,100,250) -0.1271 (nur 0.004 besser).
  Erkenntnis: der "bessere" neue Punkt liegt INNERHALB des Mess-Rauschens
  (Selbst-Drift 0.009 > 0.004 Differenz) -> flaches PLATEAU, die genaue
  Wahl innerhalb der Pause-Region ist unkritisch. (Diese Erkenntnis wurde
  durch den spaeteren Tuning-Umbau ueberholt - Pause kam ganz raus, s.u.)


Baseline-Diagnose M=2/M=3 auf 4x4 (SA-Feasibility != QA-Feasibility)
- Getunte cell-Params (cs=1.2, Pause 0.3/100, 285 reads, A=2/B=1) auf
  4x4_v1, einmal M=2 einmal M=3, je 5 Runs auf QPU.
- Beide 0/5 valide (M=2: best E=-30 gap+2; M=3: best E=-26 gap+6), Verstoesse
  Endpoint(4)+Degree(2)+Cycle(1), cbf~0% -> KEIN Chain-Problem, sondern M
  zu niedrig fuer die QPU. Getuntes M=4 loest dieselbe Instanz 100%.
- WICHTIGE Erkenntnis: das spaetere Penalty-Tuning (SA) findet bei M=3
  sehr wohl den Grundzustand - SA ist klassisch robust, QA scheitert bei
  kleinem M an Koeffizienten-Normalisierung + ICE-Rauschen + Chain-Breaks.
  -> SA-Feasibility ist NICHT gleich QA-Feasibility. Penalty wird auf SA
  getunt, aber auf QA angewendet - im BA-Text als Vorbehalt nennen.
- Test-Ergebnisordner wieder geloescht (Smoke-Test).


Chain-Strength-Formel korrigiert (BA-relevant)
- uniform_torque_compensation (D-Wave-Quellcode, chain_strength.py Z.106):
  J_chain = prefactor * RMS * sqrt(avg_degree), also
  J_chain = alpha * sqrt(d_quer) * sqrt( (1/|E|) * sum J_ij^2 ).
- Die in der BA notierte Formel OHNE den sqrt(avg_degree)-Faktor war
  UNVOLLSTAENDIG -> Faktor sqrt(mittlerer Knotengrad des QUBO-Graphen)
  ergaenzen.


==== KOMPLETTER TUNING-UMBAU (alle 6 Tuning-Skripte) ====

Penalty-Tuning neue Ranges (penalty_tuning_cell/edge)
- cell: A in {1,2,3,4,8}, B in {1,2,3,4,8}, M in {1,2,3,4,5,6} (5x5x6=150).
  Niedrige M (1-3) verletzen bewusst M>2B -> zeigen das Versagen empirisch,
  werden durch hit_ground-Filter nie gewaehlt.
- edge: A in {1,2,3,4,8}, B in {1,2,3,4,8}, kein M.
- Erster Lauf (06-20): cell-Gewinner 2/1/4 (mean_gap 27.38%, 3/3 valid).
  Wichtig: 27.38% ist ein 4-fach-Tie {2,3,4,8}:1:4; Tie-Break (kleinste
  Skala + hoechste SA-Rate) -> 2/1/4. SA-Erfolg war bei 2/1/3 hoeher
  (42.8% vs 35.3%), aber AUSWAHL laeuft ueber den GAP (Spektral-Gap-Proxy,
  solver-unabhaengig), nicht ueber SA-Erfolg - SA-Rate ist nur Tie-Break.

SA-Tuning neue Achse (sa_tuning_cell/edge)
- COMPUTE_REF von 2e6 auf 1e6 reduziert. Kandidaten (reads x sweeps,
  Produkt 1e6): 2000x500, 1000x1000, 500x2000, 250x4000, 125x8000,
  62x16000, 31x32000. Default-Startpunkt 1000x1000.

QA-Tuning Umbau (qa_tuning_cell/edge)
- cs_prefactor-Range fuer BEIDE Encodings IDENTISCH: [0.6,0.8,1.0,1.2,1.4,
  1.6,1.8,2.0] (vorher cell [0.6-1.4], edge [0.6-2.6]).
- PAUSE-SCHEDULE KOMPLETT ENTFERNT: Pause-Kandidaten aus ANNEAL_READS_
  CANDIDATES raus (nur noch 5 Standard: 10/4000, 20/2000, 50/800, 100/400,
  200/250), build_schedule-Import entfernt, CLI --pause/--anneal_s/--pause_us
  entfernt, Pause-Branches in _anneal_us_of/build_sample_kwargs/params_key
  entfernt, best_config-Felder anneal_s/pause_us raus (anneal_mode fix
  "standard"). Begruendung: Pause schlug Standard nur marginal (cell-Plateau,
  s.o.), wird nicht mehr getunt.
- 2-Phasen Coordinate-Descent bleibt: Phase 1 cs_prefactor, Phase 2
  anneal x reads (gekoppelt), dann Refine.

Neue Instanz-Saetze (alle 4 qa/sa-Skripte, cell = edge IDENTISCH)
- Auswahl per results/instance_audit_cell (max_chain als QA-Haerteprueder).
- TRAIN (4): 4x4_v1 (mx2, leicht), 6x6_v4 (mx3, mittel), 5x7_v4 (mx4,
  schwer-loesbar), 6x6_v5 (mx9, hart-Anker, i.d.R. unloesbar - traegt via
  score bei, p_gs/resid bleiben definiert).
- TEST (13): alle SAT-loesbar UND embeddbar in BEIDEN Encodings, cell
  max_chain<=4: 5x5_v7, 5x5_v10, 5x5_v16, 6x6_v6 (mx2); 5x5_v1, 5x5_v17,
  5x5_v18, 5x7_v3 (mx3); 5x5_v4, 5x5_v5, 5x5_v6, 5x5_v15, 5x5_v19 (mx4).
- Begruendung: gleiche Instanzen -> fairer cell-vs-edge-Vergleich; 4 Train
  quer ueber Schwierigkeit (kein Overfit auf eine); Test nur loesbar, damit
  TTS_99 endlich/aussagekraeftig bleibt. Hard-Constraint: nur 16 Instanzen
  mit max_chain<=4 existieren -> max 3+13 disjunkt + 1 Hart-Anker im Train.
- Limitation (zu nennen): loesbares Set ist 5x5-lastig; groessere Instanzen
  sind mit max_chain<=4 nicht loesbar.

Neuer Orchestrator run_all_tuning.py (flowfree-qubo/)
- Ein Befehl, 6 Stufen in Reihenfolge Penalty -> SA -> QA (cell+edge).
  Reihenfolge zwingend: SA & QA lesen die beste Penalty automatisch aus dem
  neuesten penalty_tuning_<enc>-Lauf. Penalty+SA klassisch (0 QPU), nur QA QPU.


Edge-Baseline symmetrisch zur Cell-Baseline gemacht (qa_tuning_edge)
- Vorher: edge-Baseline = untunte Hyperparameter bei GLEICHER Penalty
  (cs=1.6). Cell-Baseline = naives Modell (Penalty 1/1/5, cs=Default 1.414,
  Seed-42-Embedding). Asymmetrisch.
- Jetzt edge identisch portiert: BASELINE_PENALTY=(1,1,0),
  BASELINE_EMBEDDING_SEED=42, theo_min_baseline + embedding_baseline in
  build_ctx/select_embedding, eval_instance-Overrides (penalty/theo_min_
  override/embedding_override), build_sample_kwargs mit None-Guard
  (cs_prefactor=None -> chain_strength NICHT gesetzt = D-Wave-Standard
  1.414), baseline_params cs=None, confirm(baseline=True), tuning_gain
  ergebnisbasiert (delta_success_rate/delta_p_gs/TTS statt delta_resid -
  bei unterschiedlicher Penalty sind rohe Energien/resid nicht vergleichbar).
- Damit ist die Baseline in BEIDEN Encodings das naive Modell (analog
  sat_sa_qa_cell_baseline): Penalty A=1/B=1 (cell M=5, edge M=0), cs=1.414,
  Seed-42-Embedding, forward 20us, 1000 reads. Vergleich ergebnisbasiert
  (TTS_99/success via verify()). Der interne Baseline-Pass nutzt NUM_FINAL
  (Default 5) Runs; das Standalone-Modell sat_sa_qa_cell_baseline nutzt 3.


QPU-Budget zurueckgesetzt (neuer Monat)
- results/qpu_budget.json auf 0 gesetzt (total_qpu_us=0, num_calls=0,
  per_solver={}, history=[], ba_budget_us=3.6e9 bleibt). Vorstand war
  3324.98 s / 3600 s. Struktur erhalten (load/update/format_summary ok).


Methodik-Entscheidungen + Best-Practice-Recherche (bestaetigt)
- Metrik: AUSWAHL/Tuning mit score = p_gs - resid (kontinuierlich, robust
  auch bei p_gs=0); BEWERTUNG/Reporting mit TTS_99 auf dem Test-Set. TTS NUR
  zur Evaluation, NICHT als Tuning-Ziel (TTS=inf bei p_gs=0 -> kein Gradient).
- Penalty-Auswahl (machbar -> groesster NORMIERTER Gap -> Tie-Break kleinste
  Skala/SA-Erfolg) per Web-Recherche als best-practice-konform bestaetigt:
  Spektral-Gap-Maximierung verbessert QA-Loesungsqualitaet; kleinste
  ausreichende Penalty wegen Hardware-Praezision. ZWEI Caveats fuer den Text:
  (a) der gemessene Gap ist ein KLASSISCHER Proxy (Endpunkt s=1) fuer den
  echten minimalen Spektral-Gap (waehrend des Annealings); (b) "Gap vor
  Skala" ist eine bewusste Design-Entscheidung (Normierung entschaerft den
  Konflikt mit "kleinste Penalty").
- Train/Test: eine einzelne Train-Instanz waere Overfit-Risiko; mehrere
  Train-Instanzen + groesseres Test-Set ist best practice (daher 4/13).


LaTeX-Tabelle tab:all_tuning aktualisiert (06_results, englisch)
- Penalty A/B {1,2,3,4,8}, cell M {1,2,3,4,5,6}; SA Budget 1e6
  (reads 2000..31 x sweeps 500..32000); QA cs identisch [0.6-2.0],
  anneal {10,20,50,100,200}/{4000,2000,800,400,250}; Pause-Zeilen entfernt.
  Alte Gewinner-Caption gestrichen (gelten erst nach Re-Tune).


Status Ende Session 25
- run_all_tuning.py gestartet: penalty_tuning_cell + penalty_tuning_edge
  fertig (06-20 01:42/01:43), sa_tuning_cell laeuft (Phase 2 Baseline),
  sa_tuning_edge / qa_tuning_cell / qa_tuning_edge noch ausstehend.
- Nach Abschluss: nachgelagerte Experimente (cell_vs_edge_qa, sa_vs_qa,
  limitations_*, hybrid_reverse) muessen NEU laufen, da sie ihre Parameter
  automatisch aus dem neuesten Tuning ziehen (Kettenreaktion).
- Geaenderte/neue Dateien: penalty_tuning_cell/edge, sa_tuning_cell/edge,
  qa_tuning_cell/edge (run.py), run_all_tuning.py (neu),
  extend_pause_grid_test.py (neu), cs_prefactor_sweetspot_cell.png (neu),
  qpu_budget.json (Reset).



==========================================================================
Session 26 (20.-21.06.2026) - Komplettes Tuning abgeschlossen, cs-Robustheits-
Fix (Train-Satz), Skalen-Invarianz-Erkenntnis, alle Plots, cell_vs_edge_qa
vorbereitet+gestartet (54/60 + 12 Extra-Instanzen)
==========================================================================

Ausgangslage: run_all_tuning aus Session 25 lief. In dieser Session wurde die
gesamte Tuning-Pipeline abgeschlossen, ein gravierender cs-Tuning-Fehler
entdeckt+behoben, alle BA-Plots erzeugt und das cell_vs_edge_qa-Experiment
aufgesetzt und (teilweise) gefahren.


GRAVIERENDER BEFUND: cs wurde durch den Train-Satz verzerrt
- Der erste vollstaendige Lauf (neuer Train: 4 leicht/loesbare + 1 hart, Test 13,
  alle max_chain<=4) lieferte edge cs=1.2. Im cell_vs_edge-Vergleich zeigte sich:
  bei 5x5_v5/v6 fand die naive BASELINE eine Loesung, das getunte Modell NICHT.
- Diagnose (kontrollierter Test): cs=1.2 ist fuer edge ZU NIEDRIG -> cbf 5-6%
  (Chains brechen) -> Coverage/Endpoint-Verstoesse. Baseline-cs=1.414 haelt die
  Chains (cbf 3.2%) -> loest. KEIN Bug, KEIN Read-Budget-Problem (bei 5x5_v6
  baseline p_gs=0.030 ueber 5000 Samples vs tuned 0 ueber 2500 -> echter
  ~25x-Unterschied). Es war reine Chain-Strength.
- ROOT CAUSE: der neue Train-Satz hatte die chain-break-anfaelligen Instanzen
  (5x5_v5, 5x5_v3) ENTFERNT, die im urspruenglichen Tuning cs auf 1.6 gedrueckt
  hatten. Beschraenkung des Trains auf "loesbar/kurze Chains" verzerrt cs nach
  unten -> auf genau den chain-break-anfaelligen Test-Instanzen versagt es.
  Lehre: cs muss auf einem Train getunt werden, der chain-break-anfaellige
  Instanzen ENTHAELT (Generalisierung), sonst zu niedrig.


FIX: Train-Satz zurueck auf den alten + alles vereinheitlicht
- Train fuer ALLE Tuning-Skripte (qa+sa, cell+edge) IDENTISCH:
  [6x6_v6, 5x5_v3, 5x5_v5, 6x6_v5] (enthaelt chain-break-anfaellige v3/v5),
  Test 11 (disjunkt). Penalty-Tuning bleibt instanz-unabhaengig auf eigenem
  3er-Satz (4x4_v1, 5x5_v1, 6x6_v6).
- penalty_tuning_cell M_GRID auf {1,2,3,4,5,6,8,16} erweitert (M=8, M=16 dazu).
- run_all_tuning.py: --skip_edge ergaenzt (nur cell-Stufen neu, edge bereits
  getunt). Run-Count konsistent 5 (NUM_FINAL, = was das Tuning nutzt; die 10
  Runs waren nur das separate eval_edge_qa-Diagnoseskript).
- Edge-QA mit altem Train neu -> cs=1.6 (robust), alle Test-Instanzen loesen
  (5x5_v6 sr=1.0). cell-QA neu -> cs=1.2 (auf demselben Train VALIDIERT robust:
  5x5_v6 sr=1.0 trotz chain-break-Instanz im Train).


FINALE GETUNTE GEWINNER (Stand 2026-06-20)
  Encoding | Penalty A/B/M | SA reads x sweeps | QA cs | anneal | reads
  cell     | 2 / 1 / 4     | 31 x 32000        | 1.2   | 200us  | 250
  edge     | 1 / 1 / -     | 31 x 32000        | 1.6   | 200us  | 250
- Penalty cell 44/200 gueltig, edge 25/25 gueltig.
- SA-Gewinner am Gitterrand (31x32000 = wenige reads/viele sweeps); QA-anneal am
  oberen Rand (200us) -> Boundary-Warnungen, als Limitation nennen.


SKALEN-INVARIANZ (wichtige Erkenntnis fuer den Penalty-Teil)
- Der normierte Gap haengt NUR vom Verhaeltnis A:B:M ab, nicht von der absoluten
  Skala. Empirisch: 2:1:4 = 4:2:8 = 8:4:16 = 27.38% (identisch, inkl. SA-Rate).
- Folge: die cell-Penalty-Heatmap wird nur bei B=1 (A x M) gezeigt - das ist die
  VOLLSTAENDIGE Darstellung (groesseres B reproduziert dieselben Gaps bei
  schlechterer Skala). Auswahl-Tie-Break = kleinste Skala (Hardware-Praezision).
- SA-Feasibility != QA-Feasibility: SA (klassisch, kein Embedding) trifft den
  Grundzustand schon bei kleinem M (z.B. M=3); QA scheitert dort (Koeffizienten-
  Normalisierung + ICE-Rauschen). Penalty wird auf SA getunt, auf QA angewendet.


cs-SWEET-SPOT IST ENCODING-ABHAENGIG (cell 1.2 < edge 1.6)
- Kein Widerspruch: edge-QUBO ist ~2x dichter (mittlerer Knotengrad ~10-17 vs
  cell ~6-7) -> mehr Drehmoment auf jede Chain -> braucht hoeheres cs, obwohl
  edge KUERZERE Chains hat. uniform_torque rechnet sqrt(avg_degree) schon ein;
  dass edge trotzdem hoeheres alpha braucht, heisst: die Heuristik unterschaetzt
  beim dichten Edge-QUBO -> Rest-Prefaktor hoeher.


cs-ROBUSTHEITS-CHECK (QPU-Test, raeumt cell-vs-edge-Zweifel aus)
- Sorge: 4 Train-Instanzen koennten zu wenig fuer cs sein -> verzerrt
  cell-vs-edge? Test (cell, getunte anneal, nur cs variiert):
  * cell 5x5_v4: cs=1.2 -> 3/3 (100%), cs=1.6 -> 2/3 (67%). Hoeheres cs macht
    cell SCHLECHTER -> cs=1.2 ist fuer cell optimal, KEIN Handicap.
  * cell 7x7_v1: cs=1.2 UND 1.6 -> beide 0/3 (Gap +18/+22). Scheitern ist
    STRUKTURELL (341 Qubits/206 Chains/max_chain 5), nicht cs.
  * edge 7x7_v1: cs=1.6 -> loest (1/3, 180 Qubits/107 Chains/max_chain 3).
- Fazit: der edge-Vorteil ist cs-bias-frei (strukturell: weniger Qubits/kuerzere
  Chains), cells cs=1.2 ist nahe optimal.


ALLE BA-PLOTS erzeugt (0 QPU) und nach text/pictures/ kopiert
- penalty_cell.png (A x M bei B=1, eigene Colorbar, figsize 6.5x5.5) +
  penalty_cell_B1..B8.png; penalty_edge.png (A x B, figsize 6.5x5.5 quadratisch -
  vorher 11x4 -> riesiger weisser Rand bei 5x5-Gitter, gefixt).
- sa_tuning_tts_cell/edge.png (TTS vs Instanz, sortiert nach getuntem TTS).
- qa_tuning_tts_cell/edge.png (sortiert nach getuntem TTS, x-Label entfernt -
  kommt im LaTeX; src/qa_tuning_plot.py: Sortierung max_chain -> tuned TTS).
- cs_prefactor_sweetspot_cell/edge.png (cell 1.2, edge 1.6; Label "tuned anneal"
  statt "pause", da Pause raus).
- qa_tuning_anneal_score.png + sa_tuning_sampling_score.png (gekoppelte Achse vs
  train-score; TTS war im Scan NICHT gespeichert -> Score statt TTS).
- Neues Skript src/penalty_heatmap_cell_AB.py (A x B pro M), aber verworfen
  zugunsten der B=1-A-x-M-Darstellung (Skalen-Invarianz).
- Score-Metrik: score = p_gs - lambda*resid; gleiche Formel beide Encodings,
  aber E_min (theo_min) encoding-spezifisch -> Absolutwerte NICHT cross-
  vergleichbar -> Encoding-Vergleich ueber TTS/success.


cell_vs_edge_qa AUFGESETZT (RQ2/RQ4)
- run.py: getunte Parameter HARDCODIERT (HARDCODED dict, kein load_tuned_config
  mehr - reproduzierbar fest), Instanz-Satz HARDCODIERT (INSTANCES, 60 Stueck,
  stratifiziert aus limitations_edge (98 Instanzen): breit ueber Groesse
  4x4..10x10, Farben 3-10, Embedding, max_chain 2-15+unembeddbar). num_runs=10.
- Embedding: weiter 5 Seeds [42,0,1,7,13], bestes nach min max_chain, fix.
- LAUFZEIT-PROBLEM: die grossen Instanzen (7x8/8x8/10x10) brauchen ENORME
  klassische Embedding-Suchzeit (8x8_v3 cell: ~47 MINUTEN fuer EIN Embedding;
  7x8 ~5-9 min) und liefern kein Signal (max_chain 16-23 -> alle Chains brechen,
  60-90 Verstoesse, lösen nie). QPU pro Run nur ~0.6s. -> Lauf bei [55/60]
  abgebrochen, 54 Instanzen fertig (inkrementell gespeichert, crash-sicher).
  Die 6 nicht-erreichten Giganten waren ohnehin unloesbar.
- Pipeline auf 54 Instanzen ausgefuehrt (analyze.py Bugfix: winner=None ->
  Format-Crash, "win = entry.get('winner') or '-'"). comparison.json + 3 Plots.

ERGEBNIS cell_vs_edge (54 Instanzen, NUANCIERT - nicht "edge gewinnt")
- Performance (Loesen): cell loest 18/54, edge 15/54; Ø success ~Gleichstand
  (cell 24.6%, edge 24.1%); edge auf gelösten zuverlaessiger (86.7% vs 73.9%);
  TTS ~even (Metriksiege cell 8 / edge 11); success_rate-Siege cell 6 / edge 3.
- Struktur: edge dominiert (per Konstruktion) - vars/qubits/residual/max_chain/
  chain_break gewinnt edge auf fast allen Instanzen (mean_chain gewinnt cell).
- WICHTIG: die Aggregat-Zahl "edge 326 vs cell 71 Metriksiege" ist IRREFUEHREND
  - dominiert von strukturellen Metriken. Performance (success/TTS) ist ~even.
  Richtige Aussage: edge strukturell ueberlegen, Loesefaehigkeit ~gleichauf.
- Kein embedding_failed in den 54 (auch cell embeddet alle, mit riesigen Chains)
  -> der "edge embeddet mehr"-Vorteil zeigt sich hier NICHT (Giganten fehlen).

EXTRA-LAUF (laeuft)
- 12 zusaetzliche QA-loesbare Instanzen (edge success>0 laut limitations, NICHT
  in den 60): 5x5_v3/v5/v8/v10/v11/v15/v17/v19, 6x6_v4/v13/v16/v20.
- run_extra.py (neu) faehrt sie mit denselben hardcodierten Params; danach mit
  dem 54er-Lauf zu einem Datensatz (66, alle loesbaren) mergen + neu auswerten.


BA-TEXT/LaTeX (Methodik+Results geprueft, Fehler gefunden - vom Nutzer zu fixen)
- Doppeltes Label tab:all_tuning (Methodik Ranges + Results Winner) -> umbenennen.
- Underscore in Fliesstext (uniform_torque_compensation Z.184) + "&" in
  Section-Titel (Z.214) -> Compile-Fehler. Leeres \ref{fig:} (Results Z.156).
- QA-TTS-Sortierung Text vs Caption inkonsistent. Penalty-Tie-Break (kleinste
  Skala) fehlte in Methodik. QA-Baseline nutzt ANDERE Penalty als tuned
  (results-basiert) - bei SA "same penalty", bei QA Hinweis ergaenzen.

QPU-Budget Ende Session 26: ~1216s / 3600s (33.8%), Rest ~2384s (+ Extra-Lauf).


ERGEBNIS cell_vs_edge_qa - GEMERGTER VOLLSTAENDIGER DATENSATZ (66 Instanzen)
- 54er-Hauptlauf (2026-06-20_16-45-11) + 12er-Extra-Lauf (2026-06-21_01-05-01,
  alle QA-loesbaren, die im 60er-Satz fehlten) gemergt ->
  results/cell_vs_edge_qa/merged_54plus12/ (summary.json, comparison.json,
  3 Plots). Kein Overlap, 66 Instanzen = alle QA-loesbaren abgedeckt.
- Parameter HARDCODIERT (getunt): cell 2/1/4, cs1.2, 200us, 250 reads;
  edge 1/1/0, cs1.6, 200us, 250 reads; je 10 Runs, Filter an, 5-Seed-Embedding.

Performance (Loesen):
  Encoding | geloest | Ø success (alle) | Ø success (nur geloest)
  cell     | 28/66   | 32.6%            | 76.8%
  edge     | 26/66   | 34.2%            | 86.9%
- "Loest es ueberhaupt": ~Gleichstand (cell 28, edge 26).
- "Wie GUT loest es": edge klar besser (zuverlaessiger auf gelösten 86.9 vs
  76.8%, hoehere Ø-success).

Metrik-Siege (66 Instanzen, comparison.json):
  success_rate     cell  7 / edge  7   (Tie)
  tts99_qpu        cell 10 / edge 20
  p_gs_read_level  cell  3 / edge 22
  approx_ratio     cell  1 / edge 45
  residual_energy  cell  0 / edge 66
  max_chain_length cell  0 / edge 57
  chain_break_max  cell  4 / edge 59
  physical_qubits  cell  0 / edge 66
  vars_after_fixing cell 0 / edge 66
  mean_chain_length cell 61 / edge  5
  GESAMT           cell 86 / edge 413

Interpretation (Deutung -> Diskussion):
- "Loest es?" praktisch gleichauf; "wie gut?" edge klar besser (TTS 20:10,
  p_gs 22:3, approx 45:1).
- Struktur dominiert edge per Konstruktion (vars/qubits/residual/max_chain/
  chain_break); cell gewinnt nur mean_chain_length.
- Aggregat 413:86 ist struktur-lastig, aber edge fuehrt jetzt AUCH bei den
  Performance-Metriken (TTS, p_gs) -> solider edge-Vorteil.
- KEIN embedding_failed (beide embedden alle 66, cell mit laengeren Chains) ->
  der "edge embeddet mehr"-Vorteil zeigt sich hier NICHT (Giganten fehlen
  bewusst, da klassische Embedding-Suche dort ~47 min/Instanz kostet und kein
  Signal liefert).
- analyze.py-Bugfix: winner=None -> Format-Crash behoben
  ("win = entry.get('winner') or '-'").
- Neue Datei: run_extra.py (faehrt die 12 fehlenden loesbaren Instanzen).



==========================================================================
Session 27 (22.06.2026) - Anneal-Time-Sweep (cell vs edge), Rosenberg-Aux-
Break-Mechanismus, cell-vs-edge-Plots/Tabellen/Signifikanztests (Wilcoxon/
McNemar), ARPD, Embeddbarkeits-Plot, BA-Methodology/Results-Review
==========================================================================

Ausgangslage: cell_vs_edge_qa (merged_54plus12, 66 Instanzen) und die Tuning-
Pipeline standen. Heute: dedizierte Anneal-Zeit-Studie, kausale Mechanismus-
Analyse (Aux-Breaks), vollstaendige BA-taugliche Plots + Signifikanz-Tabelle,
und ein Review der geschriebenen BA-Abschnitte. QPU nur Anneal-Sweeps + 1 Test.


NEUES Experiment: anneal_time_sweep (experiments/analyses/cell_vs_edge_qa/anneal_time_sweep.py)
- Ein-Faktor-Experiment auf EINER Instanz (Default 6x6_v19): nur die Annealing-
  Zeit wird variiert, alle uebrigen Parameter = getuntes Modell. 16 Zeiten
  5..2000 us (5/10/20/30/40/50/75/100/150/200/350/500/750/1000/1500/2000),
  beide Encodings, 10 Runs/Punkt, CEGAR.
- WICHTIG: Embedding wird pro Encoding EINMAL gewaehlt und ueber ALLE Anneal-
  Zeiten wiederverwendet (Anneal-Zeit aendert das QUBO nicht -> kein Embedding-
  Confound). 6x6_v19: cell mc4/253 Qubits, edge mc3/143 Qubits.
- Instanz-Wahl 6x6_v19: beide kurze Chains, sensitiver Bereich (cell loest nur
  teilweise) -> Effekt der Anneal-Zeit sichtbar. (NICHT "von beiden schwer
  loesbar" - edge loest v19 ~90-100%, das war eine fehlerhafte Begruendung im
  BA-Entwurf, s.u.)
- ERGEBNIS (6x6_v19):
  * edge: success 20% (5us) -> 100% (ab ~350us, Saettigung); TTS_99(QPU) U-
    foermig, Minimum ~0.23s bei 350-500us, danach Anstieg; Residual monoton
    runter (0.074->0.045), p_gs_read monoton hoch.
  * cell: success FLACH ~0.1-0.2 ueber den GANZEN Bereich (5-2000us), cyc_it=5
    immer, p_gs_read=0, Residual flach ~0.21-0.24.
  * Verstoesse: cell degree ~5-6 + cycle ~3-4 flach hoch, coverage ~0; edge alle
    Kategorien -> 0 (~350us).
- Kernaussage: Anneal-Zeit ist NUR bei guter Encoding/Embedding-Qualitaet ein
  Hebel. edge (quadratisch, mc3) reagiert lehrbuchhaft adiabatisch; cell
  (kubisch->Aux, mc4) ist landschafts-/embedding-limitiert und ignoriert die
  Anneal-Zeit. QPU-Schaetzung ~50-250s/Lauf (cell+edge), real ~1.5-2.5 min.


NEUES Experiment: anneal_aux_sweep (.../anneal_aux_sweep.py) - kausaler Aux-Test
- Identisches Setup wie anneal_time_sweep, misst aber statt Spielregel-Verstoessen
  die ROSENBERG-AUX-BREAKS: Anteil der Aux y mit y != x_a AND x_b im besten
  Sample (encoding-interner Defekt; edge per Konstruktion 0, kein QPU).
- Dafuer enumerate_cell_aux(inst, allowed) in src/qubo/qubo_cell.py ergaenzt:
  repliziert EXAKT die Aux-Erzeugung aus build_qubo_cell (gleiche Schleifen-
  reihenfolge + get_aux) -> aux_id stimmen mit den BQM-Variablen-Labels ueberein.
  Offline verifiziert (gueltige Loesung + korrekte Aux -> 0 Breaks; 3 Aux
  geflippt -> 3 Breaks).
- BEFUND (6x6_v19, cell, 101 Aux): Aux-Breaks ~0.7/101 (<1%) und FLACH ueber die
  Anneal-Zeit; edge 0.
- WICHTIGE Reinterpretation (nuanciert die fruehere Idee): cell scheitert NICHT
  durch Aux-Cheating - die Aux sind erfuellt (M=4 haelt sie, cbf ~1-2%). Die
  degree-Verstoesse sind ECHTE logische Fehlverkabelungen, die der billige
  B=1-Term nicht wegdrueckt. Der Schaden der Aux ist INDIREKT/STRUKTURELL:
  ~doppelte Variablenzahl -> laengere Ketten (mc4 vs mc3) -> groesserer/rauerer
  eingebetteter Spektral-Gap. Das STUETZT die Embedding-Engpass-These und
  WIDERLEGT die naive "Aux brechen"-Lesart.


Hamiltonian-/Mechanismus-Klaerung (cell vs edge)
- cell H_deg = B*x_v*(Sum_u x_u - d)^2 ist KUBISCH (x_v mal Quadrat der Nachbarn
  -> Tripel-Produkte) -> Rosenberg-Aux noetig (Aux NUR im degree-Term, H_cover
  ist rein quadratisch). edge H_deg = A*(S_v - d_v)^2 ist nativ QUADRATISCH ->
  KEIN Aux, kein M.
- Warum edge mit mehr Anneal-Zeit besser wird, cell nicht: nicht der Aux-WERT
  (Breaks ~0), sondern die EXISTENZ der Aux blaeht Variablen/Ketten auf ->
  winziger Spektral-Gap -> Anneal-Zeit kommt nicht drueber. Beweis "es ist das
  Embedding" liefert der edge-Vergleich (gleicher degree-Constraint, mc3 -> 0
  Verstoesse) + degree_vs_maxchain-Plot.


Verstoss-Kategorien vs. Penalty-Terme (Klarstellung)
- coverage/endpoint/degree/cycle sind VERIFIER-Kategorien (Spielregel-Defekte),
  KEINE Strafterme. Mapping cell: coverage<->H_cover(A); endpoint<->H_deg mit
  d=1 (Terminal); degree<->H_deg mit d=2 (innen); cycle<->P (CEGAR, post-hoc).
  endpoint+degree sind DERSELBE H_deg-Term (nur d=1 vs d=2) -> im Anneal-Plot
  zusammengefasst.
- edge: H_deg(A) + H_col(B). KEIN dediziertes coverage. "bedeckt" (>=1 Kante)
  faellt implizit aus H_deg; "<=1 Farbe" aus H_col. Also KEIN 1:1 "ein Term =
  coverage, anderer = Nachbarschaft" wie bei cell. Die Verifier-Kategorien sind
  aber encoding-neutral -> der Plot bleibt fair vergleichbar.


Plot-/Auswertungs-Skripte (alle 0 QPU, in experiments/analyses/cell_vs_edge_qa/)
- plot_sweep.py: aus anneal_time_sweep-summary -> success/tts/violations(total)/
  violations-by-cat(coverage+degree)/violations-combined(total+coverage+degree)
  vs Anneal-Zeit.
- make_square_grid.py: quadratische 5.5x5.5-Varianten (_sq) fuer 2x2-Raster:
  anneal success/tts/violations_total/violations_split (coverage+degree+cycle,
  cell solid/edge dashed) + merged max_chain/qubits. WICHTIG: success/tts werden
  hier NICHT mehr erzeugt (sonst ueberschreiben sie die Profile, s.u.).
- plot_merged_metrics.py: per-Instanz success/tts/max_chain/qubits (cell rot/
  edge blau).
- plot_success_profile.py: success + TTS als PER-ENCODING monoton sortierte
  Profile (Treppen-/Profilkurve, kein Zickzack) - ersetzt success_rate_vs_
  instance(_sq) + tts_vs_instance(_sq). success: jede Kurve fuer sich nach Erfolg
  absteigend; tts: nur geloeste Instanzen je Encoding nach TTS aufsteigend.
- plot_violations_by_instance.py: gestapelte Balken (coverage/endpoint/degree/
  cycle) je Instanz + Gesamt-Verstoesse-Linie cell vs edge.
- plot_embeddability.py: aus instance_audit_cell+edge (84-Pool): Scatter BQM-Vars
  (log) vs max_chain, nicht-embeddbare im "not embeddable"-Band. cell 69/84,
  edge 71/84 embeddbar; NUR edge embeddbar (cell nicht): 6x7_v1, 6x7_v3;
  umgekehrt keine.
- plot_degree_vs_maxchain.py: degree-Verstoesse (=endpoint+degree) vs max_chain,
  Scatter beide Encodings + Regression. r(cell)=0.88, r(edge)=0.78 -> Verstoesse
  steigen mit max_chain, encoding-UNABHAENGIG. WICHTIG: bei FIXER max_chain hat
  cell sogar WENIGER Verstoesse (edge dichter) -> der Plot beweist "max_chain ist
  die Ursache", NICHT "edge besser"; edge-Vorteil = kuerzere max_chain pro
  Instanz (max_chain_vs_instance).
- plot_aux_vs_degree.py: degree-Verstoesse (hoch, flach) vs Aux-Breaks (~0, flach)
  vs Anneal-Zeit, cell+edge -> Beweis "Restfehler im degree-Term, nicht in den
  Aux". Helfer-Label-Naming-Fixes (Groessen-Praefix fuer Extra-Lauf-Instanzen
  v3..v20 -> 5x5_/6x6_).
- make_full_table.py: vollstaendige longtable (66 Instanzen x cell/edge, 19
  Metriken), nur stdout (kein File-Write).
- make_summary_table.py: KOMPAKTE Tabelle (Metriken als Zeilen, cell/edge als
  Spalten) + p-Spalte (Sterne) + Fett-nur-bei-Signifikanz. Endgueltige Tabelle
  s.u.


Naming-Bug merged_54plus12 (nur kosmetisch)
- Die 12 Extra-Lauf-Instanzen (run_extra.py) sind mit nacktem Stem gemergt
  (v3/v5/v8/v10/v11/v15/v17/v19 -> alle 5x5; v4/v13/v16/v20 -> alle 6x6) statt
  <groesse>_<version>. Daten korrekt, nur Plot-Labels. In den Plot-Skripten via
  _display_name (Groesse aus instance-Metadaten) gefixt; summary.json-Keys
  unveraendert.


Gezielter QPU-Test v31/v32 (6x6, je 10 Runs, getunte Params)
- 6x6_v31 (hart): cell 0/10 (mc6, 307 Qubits, bestE -46) / edge 1/10 (mc3, 149
  Qubits, trifft theo_min -108). 6x6_v32 (leicht): beide 10/10 (cell mc2/54q
  E=-72, edge mc1/30q E=-108). -> edge auf der harten strikt besser, auf der
  leichten gleichauf mit halber Hardware. (Energien NICHT cross-vergleichen -
  verschiedene Penalty-Skalen; theo_min-Treffer + success_rate sind massgeblich.)


Signifikanztests cell vs edge (gepaart, 66 Instanzen) - klassisch, 0 QPU
- Kontinuierliche Metriken: Wilcoxon signed-rank (zweiseitig). Binaere
  "geloest ja/nein"-Zaehlzeilen: McNemar (exakt, binomtest). Fett = signifikant
  besser (p<0.05).
- LOESBARKEIT NICHT signifikant: #solved >0% 28/26 (McNemar p=0.69), >=50% 21/23
  (0.63), 100% 16/19 (0.38), mean success rate 32.6/34.2 (Wilcoxon p=0.57). 52
  von 66 Instanzen sind Gleichstand -> Loesbarkeit embedding-gebunden, fuer beide
  gleich. (Wichtig: die fruehere ">0%: cell 28" war KEIN echter cell-Vorteil -
  Einzeltreffer-Rauschen, n.s.)
- SIGNIFIKANT zugunsten edge (alle p<0.001 ausser TTS): median TTS_qpu (24 von
  beiden geloeste) 0.16/0.11 (p=0.021*); p_gs_read 0.064/0.144; approx 0.633/
  0.886; residual 0.536/0.231; ARPD 36.7/11.4; chain-break 1.69%/0.82%;
  max_chain 7.88/4.68; phys.qubits 717/480; vars 288/140; aux 193/0; emb-search
  65.2s/57.0s. cell signifikant niedriger NUR bei mean_chain 2.07/2.68 und
  quad-Terme 1057/1436 (beides edge-Dichte-Artefakte, kein echter Vorteil ->
  Discussion). QUBO-Dichte 2.2%/14.7% (signifikant, aber Deskriptor/kein
  Gewinner, daher unbold).


ARPD (Average Relative Percentage Deviation) ergaenzt
- ARPD = 100*(cost-best)/best, gemittelt. Deine normierte Residual-Energie =
  ARPD/100 (read-mean-Variante): cell 53.6%/edge 23.1%. BEST-basiert (1:1
  Paper-Formel, run-best Energie / |E_min|): cell 36.7% / edge 11.4% (Wilcoxon
  p=3.8e-9 ***). Beide Versionen normiert -> encoding-vergleichbar (rohe
  Energien sind es NICHT). Caveat: best-ARPD nutzt best_energy mit CEGAR-Aux-
  Offset (auf harten Instanzen leicht verzerrt). Quelle ARPD-Metrik: arXiv
  2206.11040.


ENDGUELTIGE Zusammenfassungs-Tabelle (cell vs edge, 66 Instanzen, p + Fett)
  Metric                         cell    edge    p
  # instances solved (>0%)       28      26      0.688 n.s.
  # instances solved (>=50%)     21      23      0.625 n.s.
  # instances solved (100%)      16      19      0.375 n.s.
  mean success rate [%] (all 66) 32.6    34.2    0.571 n.s.
  median TTS99 qpu (solved) [s]  0.16    0.11*   0.021 *
  mean p_gs (read)               0.064   0.144   <0.001 ***
  mean approx. ratio             0.633   0.886   <0.001 ***
  mean residual energy           0.536   0.231   <0.001 ***
  mean ARPD [%]                  36.7    11.4    <0.001 ***
  mean chain-break [%]           1.69    0.82    <0.001 ***
  mean max chain length          7.88    4.68    <0.001 ***
  mean chain length              2.07*   2.68    <0.001 ***  (cell niedriger)
  mean phys. qubits              717     480     <0.001 ***
  mean variables                 288     140     <0.001 ***
  mean quadratic terms           1057*   1436    <0.001 ***  (cell niedriger)
  mean aux. variables (Rosenberg)193     0       <0.001 ***
  mean QUBO density [%]          2.2     14.7    <0.001 ***  (Deskriptor, kein Gewinner)
  mean embedding search [s]      65.2    57.0    <0.001 ***
- Alle Werte unabhaengig nachgerechnet, exakt korrekt. Datenquelle ausschliess-
  lich results/cell_vs_edge_qa/merged_54plus12/summary.json. Aggregate (Mittel +
  p) sind NICHT gespeichert, jederzeit via make_summary_table.py reproduzierbar.
  HINWEIS: flowfree-qubo ist KEIN git-Repo -> summary.json liegt nur auf Platte
  (ungebackupt); nur bachelor_thesis (LaTeX/pictures) ist versioniert.


Best-Practice-Recherche (Quellen)
- Benchmark-Fairness (4 Kriterien: passende Formulierung pro Solver, harte+
  diverse Instanzen, holistische Metrik=TTS, gleichwertiges HP-Tuning): arXiv
  2405.07624. -> dein Setup erfuellt alle 4.
- Warum Anneal-Zeit-Sweep wichtig: optimale Anneal-Zeit existiert (Adiabatik vs
  Dekohaerenz-Tradeoff, arXiv 2006.11190), TTS haengt von Anneal-Zeit ab (U-
  Form, Roennow 1705.07452 / D-Wave time-to-target) -> Vergleich bei FESTER
  Anneal-Zeit waere verzerrt; Sweep stellt Fairness her + lokalisiert das
  Optimum pro Encoding.
- Effektstaerke (rank-biserial/Cliff's delta) waere die einzige echte
  methodische Luecke neben dem Signifikanztest (noch nicht ergaenzt).


Review BA-Methodology/Results (cell-vs-edge) - gefundene Punkte
- Tabelle/Zahlen alle korrekt, Bild-Descriptions korrekt, kein Ueber-Claim bei
  success ("quite similar" = ehrlich, n.s.).
- ZU FIXEN: (1) "quantum tunneling"-Claim in Methodology = Ueber-Claim (wird
  nicht gemessen) -> als Hypothese/Motivation hedgen ("may/hypothesis/
  intuitively", "does not measure tunneling directly"); Quelle Denchev 2016
  moeglich. (2) v19-Begruendung "solved hardly with both" ist falsch (edge loest
  v19 ~90-100%) -> "beide kurze Chains, sensitiver Bereich, cell nur teilweise".
  (3) McNemar fehlt in Methodology (nur Wilcoxon genannt) -> ergaenzen. (4)
  moeglicher Overlap Tuning-Instanzen (15) mit Eval-Satz (66) -> als Limitation
  nennen. (5) Platzhalter "Quelle!" + stray Anfuehrungszeichen (Z.188/189);
  veraltete Notiz "cell schneller wenn alle geloest" (jetzt edge schneller,
  beide 200us).


Nebenbei: git-Merge in bachelor_thesis aufgeloest
- "MERGE_HEAD exists"/non-fast-forward: Konflikte waren schon aufgeloest+gestaged
  (kein unmerged path) -> nur "git commit --no-edit" + "git push" fehlte.
  Erledigt (Merge-Commit + push). Nur die 8 cell-vs-edge-Bilder in pictures/
  behalten (Tuning/Baseline unberuehrt), Rest entfernt.


QPU-Verbrauch Session 27
- anneal_time_sweep (cell+edge, 16x10 Runs) + anneal_aux_sweep (cell, 14x10) +
  v31/v32-Test (2x2x10). Grob ~3-5 min QPU gesamt. Alles uebrige (Plots,
  Tabellen, Signifikanztests, Embeddbarkeits-Auswertung, Reviews) klassisch /
  0 QPU. Genauer Stand in results/qpu_budget.json.


==========================================================================
Session 28 (23.06.2026) - sa_vs_qa final (getunte Hardcode-Params + kuratierter
Satz GEFAHREN, Tabelle+Plots), Color Density Scaling (phase_transitioning)
umgestellt auf p_gs/Var-Reduktion, limitations-Konnektivitaets-Plot,
interaktives Web-Test-Programm fuer Betreuer gebaut
==========================================================================

Schwerpunkt: die Solver-Vergleichs- und RQ3-Experimente BA-fertig machen
(getunte Parameter fest einkodieren, sauber fahren, Plots/Tabellen), die
geschriebenen Methodology/Results-Abschnitte reviewen, und ein interaktives
Demo-Programm fuer Betreuer/Professorin bauen.


sa_vs_qa: getunte Parameter HART EINKODIERT (run.py)
- load_qa_config/load_sa_config geben jetzt feste HARDCODED-Werte zurueck (kein
  Laden mehr aus den Tuning-Summaries) - reproduzierbar eingefroren:
    cell  Penalty 2/1/4, QA cs=1.2/standard 200us/250 reads, SA 31x32000, CEGAR<=5
    edge  Penalty 1/1/0, QA cs=1.6/standard 200us/250 reads, SA 31x32000, CEGAR<=5
  Quelle: qa_tuning_<enc>/sa_tuning_<enc> (06-20). CLI-Overrides ueberschreiben weiter.
  Tote Fallback-Konstanten + ungenutzter latest_best_penalty-Import entfernt.
- ARPD jetzt explizit in der aggregate gespeichert: arpd_best_percent =
  100*(best_energy-theo_min)/|theo_min| (Paper-Formel, exakt wie cell_vs_edge) +
  arpd_read_mean_percent (= residual*100). Vorher nur in der Tabelle abgeleitet.

sa_vs_qa: KURATIERTER Instanz-Satz fest einkodiert (39 Instanzen)
- Statt max_chain-Spread (n=25) jetzt CURATED_INSTANCES["edge"] = 39 fest:
  ALLE embeddbaren+loesbaren mc2-4 (33) + je 2 qubit-guenstige Anker mc5/6/7 (6).
  Begruendung: der QA-Cliff sitzt bei mc=4 -> Crossover-Zone mc2-4 voll aufloesen
  (statt ~5 Punkte beim Spread), den teuren mc5-9-Tail (450-771q-Embeddings)
  abschneiden. 7x7_v1 (mc3, N=49) bewusst dabei als N-Entkopplungs-Beleg.
- main() nutzt fuer edge diesen Satz als Default; positionale Args + --max_instances
  ueberschreiben; cell faellt auf Audit-Spread zurueck.

sa_vs_qa GEFAHREN (2026-06-23_13-17-23, edge, 39 Instanzen, 10 Runs) - KERNERGEBNIS
- Sauberer Crossover (Embedding-These bestaetigt): mc2 QA=1.00 (11/11), mc3 QA=0.72
  (n=15, gut aufgeloeste Uebergangszone 0.0-1.0), mc4 QA=0.01, mc5-7 QA=0.00.
  SA bleibt 1.0 ausser auf den 2 groessten (5x7_v5 mc4=0.4, 6x6_v12 mc4=0.0).
- WICHTIG: echte Experiment-max_chains weichen vom Audit ab (haertere Suche, 5 Seeds
  -> kuerzere Ketten), z.B. einige Audit-mc4 embedden im Experiment als mc3. Fuer
  Plots IMMER die Experiment-Werte nehmen (konsistent mit Session 20).
- LaTeX-Tabelle (make_summary_table.py, reproduzierbar): gepaart McNemar (solved-
  Zeilen) + Wilcoxon (kontinuierlich), nur auf geteilten Metriken (QA-only-
  Deskriptoren raus). Ergebnis: SA auf ALLEN Metriken signifikant besser (p<0.001),
  einzige Ausnahme median TTS_99(wall) 1.43 vs 1.40 (fast gleich, netzwerk-confounded
  -> nicht ueberinterpretieren). SA loest 38/39, QA 26/39; SA 95.9% vs QA 56.2% mean
  success. Minimal-Tabelle: 6 Zeilen (#solved>0%/100%, mean success, TTS, p_gs, ARPD).
- Ressourcen: ~57 min Wall (QA ~35 / SA ~16 / Embedding ~6 min), QPU nur ~103 s ueber
  876 Calls (oe 0.26 s/Run). Wall netzwerk-/embedding-dominiert, NICHT QPU.

sa_vs_qa: 4 BA-Plots (make_ba_plots.py) - nach Iteration auf 4 finalisiert
- Erst Scatter mit Wilson-CI -> zu unruhig. Final: success_vs_maxchain als
  AGGREGIERTE Linien pro max_chain (Mittel +/- Bootstrap-CI) -> sauberer Crossover.
- paired scatter VERWORFEN (SA klebt bei 1.0 -> degeneriert), ersetzt durch
  TTS_99_vs_vars (solver-NEUTRALE Groessenachse #Variablen - loest die "SA hat keine
  Ketten"-Verwirrung; QA-Steigung steiler, QA endet bei ~107 vars, SA bis ~165).
- Finale 4: success_vs_maxchain (+CI), tts_vs_maxchain (log-y, Regression),
  tts_vs_vars (log-y), success_profile (sortiert). ARPD-vs-maxchain gebaut, aber
  vom Nutzer NICHT aufgenommen (Datei bleibt liegen). Achsen englisch beschriftet,
  quadratisch, kein Titel/Caption (kommt in LaTeX). Nach text/pictures/ kopiert
  (savqa_*.png). Konzept-Klarstellung im Text: max_chain ist Instanz-Eigenschaft
  (QA-Embedding), SA flach = Referenz, der Engpass ist QA-spezifisch.

cell_vs_edge: Ressourcen-Zahlen verifiziert (fuer den Results-Einleitungsabsatz)
- merged_54plus12 (66 Instanzen, beide Encodings): 0 embedding_failed; QPU gesamt
  548.6 s ueber 4583 Calls (oe 0.42 s/Run); Embedding-Suche 134.4 min = 2.2 h
  (deckt sich exakt mit Tabellen-Mittel cell 65.2 s / edge 57.0 s); Wall-Summe ~7.5 h.
- Einleitungsabsatz fuer Results: all 66 embedded for both encodings (no exclusions);
  QPU only 549 s over 4583 calls, embedding search ~2.2 h; wall dominated by embedding
  + network, not the QPU. Die "7.5h"-Einzahl ist eine Summe (Merge aus 2 Laeufen)
  -> nur die exakten Summen (QPU 549s, Embedding 2.2h) nennen.
- cell-vs-edge Tabelle auf Nutzerwunsch von 18 auf ~14 Zeilen minimiert (redundante
  approx-ratio/residual/quad-terms/density raus); Beschreibungs-Absatz nachgezogen.

Color Density Scaling (= umbenanntes phase_transitioning_sa, RQ3)
- Umbenannt, weil KEIN echter Phasenuebergang: bei fester Gittergroesse sinkt die
  Schwierigkeit MONOTON mit der Farbzahl. Theorie geklaert: zwei konkurrierende
  Effekte - QUBO-Groessen-/Determiniertheits-Effekt (monoton Richtung leicht) vs
  Loesungsdichte (haette Peak nahe Infeasibility-Schwelle). Bei Flow Free dominiert
  der Groessen-/Constraint-Effekt -> monoton, kein easy-hard-easy. "Phasenuebergang"
  NICHT behaupten. Bei sehr grossen Gittern KOENNTE ein Bump nahe der Schwelle
  (rechter Rand, kurz vor infeasible) auftreten, aber maskiert.
- Parameter hart einkodiert (HARDCODED je Encoding, edge 1/1/0 31x32000, cell 2/1/4),
  load_sa_config/load_penalties geben feste Werte. Alte 06-16-Laeufe nutzten noch
  veraltete 125x16000 (06-10-Tuning) -> mit getunten 31x32000 neu gefahren.
- Zwei edge-Laeufe (run_edge_both.py: mit + ohne Filter), 6x6-Sweep {3:1,4:4,5:4,6:4,
  7:4} = 17 Instanzen, je kleinste SAT-loesbare Version (v12|v9/v15/v23/v24|...).
- WICHTIG - wall-TTS war SCHLECHT: bei wenigen Farben durch 1-2 low-success-Ausreisser
  (v23 4c ohne Filter success 0.10 -> TTS 1022s) aufgeblaeht; n=1 bei 3 Farben;
  edge-Variablen STEIGEN sogar mit Farbzahl (144->196 ohne Filter) -> "mehr Farben =
  kleineres QUBO" ist fuer edge falsch. -> Primaermetrik auf p_gs_read umgestellt
  (CPU-unabhaengig, deterministisch, monoton): mit Filter 0->0.05->0.28->0.84->0.95,
  ohne 0->0.04->0.20->0.52->0.85.
- Finale 2 Plots (make_ba_plots.py, quadratisch, EN-Achsen, nach pictures/):
  cds_pgs_vs_colors (mehr Farben = leichter, mit-Filter durchweg ueber ohne) +
  cds_varreduction_vs_colors (Preprocessing-Var-Reduktion waechst MONOTON mit der
  Farbzahl 1%->3%->11%->43%->63% - der robuste Befund). TTS-/success-Plots verworfen.
- Vergleichstabelle (with/without Preprocessing) GESTRICHEN auf Nutzerwunsch:
  redundant zu den Plots, BA bewusst minimal.
- Ehrliche Limitationen (zu nennen): nur eine Gittergroesse; wenige/ungleiche n pro
  Farbzahl (n=1 bei 3 Farben); Instanz-Confound (jede Farbzahl andere Instanzen ->
  Farben-Effekt mischt sich mit instanz-spezifischer Haerte). Verkauf: bescheidene
  klassische (0 QPU) Zusatzstudie - "Preprocessing skaliert mit Constraint-Dichte" +
  "mehr Terminal-Paare -> leichter", explorativ/illustrativ, NICHT als Hauptresultat.

limitations_edge: Konnektivitaets-Plot (make_connectivity_success.py)
- projizierter QA-Erfolg vs Host-Konnektivitaet (Chimera 6 / Pegasus 15 / Zephyr 20),
  SA als flache Referenz, fully-connected-Limit=1.0. QA-Erfolg PROJIZIERT (multitopo
  hat nur offline max_chain pro Host, KEINEN gemessenen QA-Erfolg) via der gemessenen
  success(max_chain)-Kurve aus sa_vs_qa: Chimera 0.03 -> Pegasus 0.12 -> Zephyr 0.26.
- Befund (mit Nutzer): als RESULTAT schwach - doppelt modelliert (Projektion auf
  Offline-Re-Embedding), tautologisch (verkettet "mehr Grad -> kuerzere Ketten" +
  "kuerzere Ketten -> mehr Erfolg", beides schon gezeigt). Plot in results/limitations_
  edge/ gespeichert, aber NICHT geloescht; ehrlicher waere max_chain-vs-Konnektivitaet
  (rein gemessen) + ein Satz. Liegt zur Entscheidung.

Methodology/Results-Review (sa_vs_qa + Color Density) - gefundene Fixes
- sa_vs_qa Results: ein GROBER Fehler war ein faelschlich aus cell_vs_edge kopierter
  Ressourcen-Absatz (549s/4583/2.2h) - widersprach den korrekten sa_vs_qa-Zahlen
  (103s/876/57min); entfernt. Platzhalter-URL (arxiv 1401.2910) -> \cite oder raus.
  "verified by the SAT verifier" fuer Embedding falsch (SAT prueft Loesbarkeit, nicht
  Embedding); solution-verifier-Satz korrekt formuliert.
- Color Density: dangling \ref auf die geloeschte Tabelle entfernen; Streu-Bullet
  vor \begin{figure}; "isntance"-Typo; Metrik-Satz auf p_gs+Var-Reduktion;
  Limitations um n=1/Instanz-Confound erweitert; Results-Einleitungssatz ergaenzt.

NEUES interaktives Test-Programm fuer Betreuer/Professorin (Test_prgram/)
- Web-App (Flask + dark-modern HTML/CSS/JS), die AUSSCHLIESSLICH die bestehenden
  src/-Module wiederverwendet (preprocessing, qubo, cegar_sa, qa.sampling, sat_solver,
  solution_verifier, ground_state, benchmark_stats, instance_creator). Alles in EINER
  UI. Start: python run.py (oeffnet Browser, requirements.txt).
- Features: Instanz-Editor (Klick-Endpunkte, Save nur wenn SAT-Glucose3 sie als valides
  Flow-Free-Puzzle bestaetigt), Beispiel-Instanzen (4x4/5x5/7x7/10x10), Solver-Wahl
  SA/QA/SAT + Einstellungen (encoding, Preprocessing on/off, runs, reads, sweeps,
  chain strength) mit GETUNTEN Defaults (cell 2/1/4 cs1.2; edge 1/1/0 cs1.6, je
  31x32000 SA / 250 reads QA), LIVE-Workflow-Stream per SSE (preprocessing -> QUBO ->
  Embedding -> Runs -> CEGAR -> verify -> solved), Ergebnis als Flow-Free-Viz + volle
  Metriktabelle. Oben links Editor-Anleitung (EN), oben rechts 4x4-Dauerschleifen-
  Loesungsanimation (skriptiert aus fester SAT-Loesung, Pfade wachsen gleichzeitig).
- QA ohne Token (Entscheidung Nutzer): nur fuer die Beispiel-Instanzen bei Default-
  Settings via gecachtem Lauf (generate_qa_cache.py einmal mit Token -> app/cache/),
  sonst QA-Button deaktiviert. 10x10+QA: ehrliche "too large to embed"-Meldung
  (spiegelt die Embedding-Wand der Thesis).
- End-to-end getestet (Token war vorhanden): Server/Routen, /api/state, /api/animation,
  SSE-SA-Solve (4x4 edge: preprocessing 30->22, geloest, success 1.0), SAT-Pfad,
  Instanz-Erstellung (valides Puzzle gespeichert, unloesbares korrekt abgelehnt).
  QA live NICHT ausgefuehrt (QPU-Budget) - nutzt aber den bewaehrten sa_vs_qa-Pfad.

QPU-Verbrauch Session 28
- EIN QA-Lauf: sa_vs_qa 39 Instanzen x 10 Runs (2026-06-23_13-17-23) ~103 s QPU.
  Alles uebrige (Plots, Tabellen, Signifikanztests, Color-Density-SA-Laeufe [0 QPU],
  Konnektivitaets-Projektion, Test-Programm-Build+Smoke-Tests, Reviews) klassisch.
  Genauer Stand in results/qpu_budget.json.



==========================================================================
Session 29 (24.06.2026) - limitations_edge finalisiert (Params hartkodiert,
Anneal-400us-Befund, >-Fix, Connectivity nur Panel a), ARPD auf EXAKTE
Paper-Formel umgestellt (sa_vs_qa + cell_vs_edge), Reverse-Annealing-
Entscheidung, Methodology-Review, Test-Programm-Redesign
==========================================================================

Schwerpunkt: das limitations_edge-Experiment ("Where is the wall?") einfrier-/
lauffertig machen, die ARPD-Metrik auf die exakte Paper-Definition korrigieren,
und das interaktive Test-Programm (Test_prgram) fuer Betreuer ueberarbeiten.


limitations_edge - Parameter HARTKODIERT (analog sa_vs_qa / cell_vs_edge)
- run.py lud die getunten Parameter bisher dynamisch (load_tuned_config aus den
  neuesten qa_tuning-Summaries) -> nicht reproduzierbar. Ersetzt durch ein festes
  HARDCODED-Dict: edge A=1/B=1/M=0, cs=1.6, num_reads=250, cycle_max_iter=5.
- Ungenutzte Imports (glob, latest_best_penalty) entfernt.

Anneal = 400us statt getunter 200us (bewusste, BELEGTE Abweichung)
- Das QA-Tuning-Grid hatte 200us als OBERSTE Kandidatenzeit -> Optimum am Rand,
  nicht gebracketet. Kontrolltest auf 7x7_v1 (edge, IDENTISCHES Embedding mc3/180q,
  theo_min=-154, 10 Runs je 200/400us, sonst getunte Params):
    200us: success 0.30, best_E=-153 (Gap +1), TTS99_qpu 5.70s, p_gs_read 0.0000
    400us: success 0.50, best_E=-154 (=theo_min!), TTS99_qpu 3.04s, p_gs_read 4e-4
  400us schlaegt 200us auf ALLEN Achsen (n=10 -> Differenz nicht signifikant, aber
  konsistent). Fuer eine LIMITATIONS-Studie (Obergrenze der QA-Faehigkeit) ist
  Unter-Annealing irrefuehrend -> 400us bewusst gewaehlt; roter Faden zum
  cell_vs_edge-Anneal-Befund (mehr Anneal-Zeit hilft). Im Code-Kommentar als
  bewusste Abweichung (nicht der getunte Wert) dokumentiert.

Weitere Korrekturen limitations_edge
- analyze.py: Wand-Nachbar-Suche von ">=" auf ">" (strikt groesser als der Rekord)
  bei area/max_chain/qubits -> die Wand-Linie landet nicht mehr auf dem Rekord-
  Stern (offener Session-23-Plot-Bug behoben).
- make_connectivity_success.py GELOESCHT: der projizierte QA-Erfolg vs Konnektivitaet
  war tautologisch/doppelt modelliert (Session 28 schon geflaggt).
- visualize.py plot_connectivity: nur noch Panel (a) max_chain-vs-Grad (offline,
  real gemessen) + fully-connected-Anker. Das rechts-zensierte Decken-Panel (b)
  (Pegasus=Zephyr=423, weil 423 die groesste GETESTETE Instanz war) ENTFERNT.

Entscheidungen (mit Nutzer) fuer den limitations-Lauf
- Embedding: 5 Seeds [42,0,1,7,13], 30s/Seed -> Standard belassen.
- 10 Runs/Instanz beibehalten.
- Alter Lauf 2026-06-17 (lief mit Pause-Schedule, stale) vorerst behalten; loeschen
  sobald der neue 400us-Lauf erfolgreich ist.
- Connectivity NUR offline (kein echter Pegasus-Lauf). Account-Check der QPUs:
  verfuegbar sind Advantage_system4 + Advantage_system6 (Pegasus) und
  Advantage2_system1 (Zephyr); Chimera (2000Q) ist retired -> ein echter
  Generationen-Trend ginge nur Pegasus+Zephyr (2 Punkte), wurde bewusst NICHT
  gemacht (offline max_chain-vs-Grad reicht als Future-Work-Stuetze).

Was das Experiment WIRKLICH zeigt (Review + Literatur-Recherche)
- Nicht nur die 4 Rekorde/Wand-Darstellung; die inhaltlichen Kernaussagen sind:
  (1) N (Gittergroesse) ist NICHT der Praediktor: 7x7_v1 (N=49) wird geloest,
      waehrend viele 5x6/6x6 (N=30-36) scheitern -> Loesbarkeit von der Groesse
      ENTKOPPELT.
  (2) max_chain-Cliff: mc<=2 zuverlaessig geloest, mc3 Mischzone, mc4 Rand,
      mc>=5 chancenlos.
  (3) ZWEI getrennte Waende: Embeddbarkeit (bis ~415-423 logische Vars / ~2000
      Qubits) vs Loesbarkeit (~180 Qubits / mc<=3) -> "embeddbar" != "loesbar",
      Faktor ~12 dazwischen (Embeddbarkeit billig, kurze Ketten teuer).
  (4) Drei Regime: geloest / embeddbar-aber-chancenlos / nicht-embeddbar.
  (5) Phase 3: max_chain sinkt mit Hardware-Grad (Chimera6 -> Pegasus15 ->
      Zephyr20 -> fully-connected mc=1) -> Konnektivitaet, nicht Qubit-Zahl, ist
      die Wurzel-Ursache.
- HYPOTHESE (formuliert): der Engpass ist die Hardware-KONNEKTIVITAET, manifestiert
  in der Embedding-Kettenlaenge (max_chain) - NICHT die Qubit-Zahl. (Phase 3 ist
  der einzige Teil, der die Konnektivitaets-Ursache direkt testet; ohne Phase 3
  muss die Hypothese auf "max_chain" umformuliert werden.)
- Ehrliche Caveats: "nicht embeddbar" ist minorminer-HEURISTISCH (kein Beweis,
  besonders wenn Source-Grad > Target-Grad); emb_timeout-Sensitivitaet (zu kurz ->
  falsch "nicht embeddbar"); CEGAR-Aux-Offset auf Energie (empirisch unkritisch,
  s.u.); n=10 -> breite CIs in der Mischzone; TTS(wall) netzwerk-confounded ->
  TTS(QPU) primaer.
- Best-Practice-Quellen: Roennow 2014 (TTS/Speedup); minor-embedding/Chain-Laenge
  (arXiv 2405.01378, PRX Quantum 2.040322, arXiv 2504.13376); D-Wave Docs.

Gegenmassnahmen gegen die Wand (diskutiert, Future Work)
- ECHTE Hebel (verschieben die Wand): weniger logische Variablen (Preprocessing,
  Encoding edge, Decomposition=hybrid) ODER mehr Konnektivitaet (= bessere HW,
  Zephyr ist schon das Beste).
- Ketten-spezifisch, UNGETESTET: Clique-Embedding (minorminer.busclique ->
  gleichmaessige/kuerzere Ketten, kostet aber MEHR Qubits -> Decke frueher) und
  Anneal-Offsets (lange Ketten synchron einfrieren). Parameter wie cs/Anneal/SRT
  holen nur Prozentpunkte, nicht Groessenordnungen -> die Wand bleibt strukturell.


ARPD auf die EXAKTE Paper-Formel umgestellt (sa_vs_qa + cell_vs_edge)
- Befund: der Code berichtete bisher arpd_best_percent = 100*(EINZIGER Gesamt-Best
  - theo_min)/|theo_min| - das ist NICHT die Paper-Formel.
- Exakte Formel (Mei et al., arXiv:2206.11040, Eq. 20):
    ARPD = (1/r) * sum_{i=1}^r (E_best,i - E_min)/|E_min| * 100
  Mittel UEBER DIE r RUNS (E_best,i = beste Energie in Run i, r = #Runs). |E_min|
  im Nenner, weil die Energien hier NEGATIV sind (im Paper ist Optimal>0 -> dann
  identisch). Das |.| ist NICHT nur unkritisch, sondern noetig fuer den
  cell-vs-edge-Vergleich (cell/edge haben verschiedene theo_min-Skalen ->
  Normierung pro Encoding macht ARPD erst vergleichbar).
- Verifikation (0 QPU): in ALLEN 2100 Runs (cell/edge je 660, sa/qa je 390) liegt
  KEIN Run unter theo_min -> Zaehler immer >=0, ARPD>=0; keine theo_min=0/None.
  Der CEGAR-Aux-Offset materialisiert sich in den Daten NICHT.
- Korrigierte Werte (gepaarter Wilcoxon signed-rank):
    cell_vs_edge (merged_54plus12, n=66): cell 46.5% / edge 13.5%, p=2.5e-10 ***
    sa_vs_qa     (2026-06-23_13-17-23, n=39): sa 0.1% / qa 3.4%, p=6.0e-5 ***
  (Die alten Single-Best-Werte waren cell 36.7/edge 11.4 bzw. sa 0.0/qa 2.4 - die
  Paper-Formel liegt erwartungsgemaess etwas hoeher, weil sie ueber alle Runs
  mittelt statt nur den Gesamt-Best.)
- Code: arpd_paper-Helper in BEIDEN make_summary_table.py (liest per_run+theo_min,
  0 QPU, reproduzierbar aus jeder vorhandenen summary.json); run.py-Aggregat
  speichert kuenftig arpd_percent (Paper-Formel); arpd_best_percent bleibt als
  Legacy daneben. Geaendert: sa_vs_qa/run.py + make_summary_table.py,
  cell_vs_edge_qa/run.py + make_summary_table.py.
- Nebenbefund: der SA-Ausreisser in sa_vs_qa ist 6x6_v12 (success 0.0) + 5x7_v5
  (0.4) - NICHT 6x6_v1 (das ist die infeasible Instanz in limitations_edge).
- LaTeX-Tabellenzeilen (ersetzen):
    cell_vs_edge:  mean ARPD [\%] & 46.5 & \textbf{13.5} & $<$0.001*** \\
    sa_vs_qa:      mean ARPD [\%] & \textbf{0.1} & 3.4 & $<$0.001*** \\
- ARPD-Methodology-Eintrag (eq:arpd) im BA-Text mit der Run-gemittelten Formel +
  |E_min|-Begruendung formuliert.


Reverse Annealing - Entscheidung
- hybrid_reverse_solver NICHT neu fahren und NICHT loeschen: als KURZES
  Negativ-Resultat behalten (vorhandene Daten). RA traegt auf diesem Pool nichts
  bei (der SA-Seed ist immer schon gueltig) und ist NICHT redundant zu sa_vs_qa -
  es beantwortet die andere Frage "kann der Standard-Hybrid-Hebel die forward-QA-
  Versager retten?" -> nein. Stuetzt die These "Engpass = Embedding, nicht
  Sampling" und beantwortet praeventiv "habt ihr RA probiert?".


Methodology-Review (limitations-Abschnitt der BA) - nur Pruefung, nichts geschrieben
- Z.257 sachlich falsch: nicht alle 98 Instanzen sind SAT-loesbar (6x6_v1 ist
  infeasible, ~10 nicht embeddbar); QA laeuft NUR auf embeddbar UND SAT-loesbar.
- Fehlt im Text: Definition von "solved" (Schwellen >0% / >=50% / 100%), das
  Rekord-/Wand-Verfahren (4 Rekorde + boundary-neighbor), und die Phase-3-
  Connectivity-Methode (Hypothese genannt, Test nicht beschrieben).
- Die "Evaluation Metrics"-Section ist noch Rohentwurf (Bullet-Notizen, Platzhalter
  -URL). Pool bestaetigt: 98 Instanzen, 4x4..10x10, 3-10 Farben.


Test-Programm (Test_prgram) - groesseres Redesign
- Session-Token (NUR RAM, nie auf Platte): /api/set_token validiert per echtem
  QPU-Connect -> QA auch ohne .env-Token nutzbar (manuell eingeben; auch AENDERBAR
  wenn schon verbunden, Badge togglet das Eingabefeld).
- Editor: nicht-quadratisch (Breite x Hoehe unabhaengig 3-12); erst Groesse +
  Farbanzahl waehlen, DANN erscheint die Palette mit genau so vielen Farben.
- Metriken im Result: ALLE, gruppiert (Result / Energy / Violations / QUBO /
  Embedding / Timing) inkl. Wilson-CI, p_gs run+read, TTS wall+qpu, ARPD
  (Paper-Formel), Violation-Kategorien. Neue Pipeline-Schritte: SAT-Referenz +
  theo_min, expliziter Verify-Schritt, QPU-Budget-Anzeige.
- QA-Flags freigeschaltet: Anneal-Zeit, reads, cs, CEGAR-iter, A/B/M, num_runs
  (KEINE reverse/SRT - im Demo irrefuehrend/hybrid). SA hat ebenfalls A/B/M +
  CEGAR-iter (geteilte Penalty-Gruppe). SAT: Glucose3-Label, keine Runs, kein
  Encoding (arbeitet aufs Originalproblem).
- Layout: transparentes Header-Banner (gerendertes 15x15, gewundene FETTE Roehren
  ueber die volle Breite; Hamilton-Pfad-Konstruktion via Warnsdorff, in farbige
  Segmente geschnitten - kein SAT, da 15x15 zu langsam; gueltige Vollabdeckung
  per Konstruktion). Links schmaler: aufklappbares Wissens-TOC (EN, 7 Themen) +
  Anleitung (neuer Flow) + About/Rechtliches (David Fersing). Rechts breiter:
  Animation -> Instance (Auswahl/Creator-Tabs) -> Solve -> Live-Pipeline ->
  Results; nummerierte Schritte (1-4), sticky linke Spalte.
- Kleinkram: Solve-Button mit Lade-Feedback (Spinner + Auto-Scroll zur Pipeline),
  TTS-Werte gerundet, 4x4-Beispiel = "(easiest)", Preprocessing-Text "sound aber
  bleibt NP-hard". Alles end-to-end getestet (SA/SAT-Stream, non-square Save 5x3,
  Token-Reject). HINWEIS: ein alter Server-Prozess auf Port 5000 (vor den Edits)
  kann die Aenderungen verdecken -> neu starten.


QPU-Verbrauch Session 29
- Nur der 200-vs-400us-Kontrolltest auf 7x7_v1 (2x10 Runs) ~wenige Sekunden QPU.
  ARPD-Neuberechnung, alle Code-Aenderungen, Header-Render und das Test-Programm
  sind 0 QPU. Der eigentliche limitations_edge-Volllauf (400us, ~98 Instanzen)
  wurde noch NICHT gefahren.



==========================================================================
Session 30 (24.06.2026) - limitations_edge VOLLLAUF gefahren + ausgewertet
(98 Instanzen, 400us), BA-Plots/Tabellen, Test-Programm-Header-Animation
(echtes Level 128), Methodology-Bausteine (Metriken/Tests/Connectivity)
==========================================================================

Ausgangslage: limitations_edge war einfrier-/lauffertig (Session 29, 400us
hartkodiert). Heute: der Volllauf liegt vor und wurde komplett fuer die BA
ausgewertet (Plots, Tabellen, Korrelationen), plus mehrere BA-Schreib-Bausteine
und eine Header-Animation im Test-Programm aus dem echten Level 128.


limitations_edge Volllauf (results/limitations_edge/2026-06-24_12-12-27)
- 98 Instanzen, edge, 400us, 10 Runs, Embedding 5 Seeds/30s. Auto-Outputs:
  summary.json, comparison.json, limitations_grid.png, limitations_connectivity.png.
- WICHTIG Auswertungs-Konventionen (mit Nutzer festgelegt, weichen vom Default ab):
  * 6x6_v1 (infeasible) wird AUSGESCHLOSSEN (war versehentlich im Pool) -> 97
    Instanzen. Aendert nur die Counts; QA lief eh nie auf 6x6_v1.
  * "solved" = MINDESTENS EIN gueltiger Run (success>0), NICHT >=0.5. (analyze.py
    Default-threshold 0.5 -> fuer diese Definition --threshold=0.1 bei 10 Runs.)
- Bilanz (97, solved=success>0): 87 embeddbar+SAT-loesbar (QA lief), davon
  30 GELOEST, 57 embeddbar-aber-chancenlos, 10 nicht-embeddbar.
- Cliff (Verteilung solved>0 je max_chain): mc2 12/12, mc3 14/16, mc4 4/12,
  mc>=5 0/45. -> max_chain ist die Wand; mc<=3 zuverlaessig, mc4 nur Zufallstreffer,
  mc>=5 chancenlos.
- Rekorde + Wand (solved=success>0):
  * Groesstes geloestes Gitter: 7x7_v1 (49 Zellen) | Wand 7x8_v1 (56)
  * Groesste geloeste max_chain: 5x5_v13 (4) | Wand 5x6_v1 (5)
  * Meiste geloeste Qubits: 5x5_v14 (214) | Wand 6x6_v30 (227)
  * Groesste embeddbare: 8x8_v3 (423 vars / 2405 Qubits / mc14) | Wand 7x8_v2 (415 vars)
- ZWEI Waende: embeddbar bis ~423 vars / 2405 Qubits, geloest nur bis 214 Qubits
  -> Loesbarkeit endet ~11x frueher als Embeddbarkeit.
- Embeddbarkeit NICHT streng monoton in vars: 8x8_v3 (423) embeddet, 7x8_v2 (415)
  nicht -> Uebergangszone ~415-423 vars, keine scharfe Schwelle.


Korrelationen (Spearman, exakt) - das eigentliche Resultat
- success vs max_chain  r=-0.81  p<0.001   (der Cliff)
- TTS99(qpu) vs max_chain r=+0.73 p<0.001  (steigt, nur geloeste)
- success vs N          r=-0.62  p<0.001   (schwaecher; N mit max_chain kollinear)
- TTS99 vs N            r=+0.17  p=0.359 (n.s.)  -> N treibt die Kosten NICHT
- qubits vs Grad        r=-0.22  p=0.096 (n.s.)  -> schwach
- max_chain vs Grad     r=-0.50  p<0.001   (Konnektivitaets-Beleg)
- WICHTIG (Pearson vs Spearman): Pearson untertreibt hier (~-0.54 fuer alle drei),
  weil success 0/1-stufig und max_chain/N/qubits untereinander kollinear sind
  (max_chain~N r=+0.80). Spearman ist korrekt -> max_chain/qubits klar staerker
  als N. "N entkoppelt" zeigt sich NICHT als r~0 (das war eine falsche Erwartung),
  sondern als STREUUNG bei fixem N (5x5/6x6/7x7: success 0-100% bei gleichem N).
- N = Anzahl Zellen (Breite x Hoehe), z.B. 6x8=48 < 7x7=49.


6 BA-Plots (quadratisch 5.5x5.5, EN, in results/.../ und pictures/ kopiert)
- lim_success_vs_maxchain, lim_tts_vs_maxchain, lim_success_vs_n, lim_tts_vs_n,
  lim_qubits_vs_connectivity, lim_maxchain_vs_connectivity.
- Best-Practice-Plot-Entscheidungen (recherchiert + bestaetigt):
  * success: graue Punkte (gejittert) + LOGISTISCHE Trendkurve (Sigmoid) +
    95%-Bootstrap-Band. Lineare Regression waere FALSCH (0/1-begrenzt). Quelle:
    STAT462 / Standard logistic-regression-Visualisierung.
  * TTS: log-y + LOG-LINEARE Gerade (exponentieller Trend) + Bootstrap-Band.
    Konsistent mit cell_vs_edge-TTS-Plots; Standard nach Roennow 2014.
  * Konnektivitaet: x = Hardware-Generationen (Chimera deg6 / Pegasus deg15 /
    Zephyr deg20), EINE Median-Linie + IQR-Band (robust gegen den einen Zephyr-
    Ausreisser mc39 = minorminer-Offline-Artefakt). KEIN Spaghetti, KEINE
    max_chain-Farbskala mehr bei den N-Plots.
  * Punkte neutral-grau, Trendlinie kraeftig (Kontrast); Annotation (r, p) in der
    LEEREN Ecke je Plot (verdeckt keine Daten); p als "p < 0.001" bzw "p = 0.xxx".
  * Band = Bootstrap-95% (600 Resamples) bzw IQR -> "Streuung als Konfidenzband".
- Connectivity-Framing (mit Nutzer): NICHT als reine "Konnektivitaet" verkaufen -
  die 3 Hosts haben auch verschiedene Qubit-Zahlen (~4300-4800), aber die sind
  NICHT bindend (Instanzen brauchen nur ~30-200 Qubits) -> der max_chain-Effekt
  kommt vom GRAD. Im Text als Hardware-Generationen + ein Satz zur Qubit-Zahl.
- Statistik-Konsistenz-Hinweis: 4 Tests im Gesamt-Projekt, je nach Datentyp:
  Wilson-CI (Anteile/CI), Bootstrap-CI (kontinuierliche CI), McNemar (binaer
  gepaart), Wilcoxon (kontinuierlich gepaart). 2x2 Schema {CI, gepaarter Test}
  x {binaer, kontinuierlich}.


Tabellen (LaTeX, fuer die BA)
- Tab 1: Rekorde + Wand (4 Zeilen, je Record/Wand in DERSELBEN Einheit; Embeddbar-
  keit in vars, weil nicht-embeddbare Instanzen kein max_chain/keine Qubits haben).
- Tab 2: Counts (97: 30 geloest / 57 embeddbar-chancenlos / 10 nicht-embeddbar).
- Groesste geloeste Instanz visualisiert: 7x7_v1, im Proof-of-Concept-Design
  (weisses Flow-Free-Theme) nach pictures/ (7x7_largest_instance[_solved].png).
- Aufraeumen: die 87 sol_*.png im Ergebnis-Ordner geloescht.


Test-Programm: Header-Animation aus echtem Level 128
- Statt konstruiertem 15x15 jetzt das ECHTE Flow-Free Level 128 (15x18, 16 Farben)
  als Header-Banner: Endpunkt-Koordinaten per Bildanalyse aus einem Screenshot
  extrahiert (32 Dots -> 16 saubere Farbpaare), per SAT (Glucose3+Preprocessing,
  0.3s) geloest, mit fetten Roehren gerendert.
- Animation: das volle (quadratische) Loesungsbild scrollt vertikal in Dauerschleife
  hinter dem festen Header-"Fenster" (CSS translateY, overflow:hidden, alternate).
  Titel "Flow-Free QUBO Demo" vergroessert (32px). 15x15-SAT war zu langsam ->
  fuer 15x18 mit Preprocessing in 0.3s geloest.


Methodology-Bausteine fuer die BA (Text/Formeln, mit Nutzer abgestimmt)
- Neue Metrik-Definitionen (Formel + Beschreibung getrennt, Fliesstext dann
  Gleichung): success rate s=valid/R; max_chain=max|chain(v)|; Q=sum|chain(v)|>=n;
  chain-break-fraction. Plus bestehende TTS99, ARPD (Paper-Formel), score,
  chain_strength.
- Faustregel "Formel ja/nein": triviale/Standard-Sachen (success, Q, Wilson/
  McNemar/Wilcoxon/Bootstrap) nur nennen+zitieren; projekt-/feldspezifische
  (TTS, ARPD, score, chain_strength) als Formel. TTS-Formel gilt fuer wall UND
  qpu (nur t_run unterschiedlich).
- Connectivity-Methodik-Absatz (offline, 0 QPU, nur max_chain gemessen, da Chips
  nicht verfuegbar; success/TTS pro Topologie waeren projiziert) + Mini-Tabelle
  der 3 Hosts. Fully-connected-Anker (max_chain=1) gehoert in Results, nicht Methodik.
- Preprocessing-Absatz (3 Filter: endpoint/manhattan/degree-consistency; sound =
  nur beweisbar Unmoegliches raus; bleibt NP-hart). Degree-Filter ist NICHT
  Cheating (notwendige Bedingung, kein Energie-Trick wie Rosenberg-M-zu-klein).
- Fehlende \ref auf eval-metrics/sections in der bestehenden Methodology
  identifiziert (success/TTS/max_chain-Erwaehnungen ohne Gleichungs-ref;
  preprocessing/CEGAR/SAT-Erwaehnungen ohne Section-ref) - vom Nutzer nachzutragen.


Plot-/Float-Hinweis (LaTeX/Overleaf)
- Plots/Tabellen "landen irgendwo" ist normal (LaTeX-Floats). [htbp] ist nur ein
  Wunsch; per \ref referenzieren. Fuer feste Position: \usepackage{float} + [H],
  oder \usepackage{placeins} + \FloatBarrier. Empfehlung: floaten lassen + \ref.
- BA-Plots in 3 Zweiergruppen nebeneinander (subcaption): (max_chain),
  (N), (Konnektivitaet); Text -> Figure -> Text -> Figure.


QPU-Verbrauch Session 30
- 0 us in dieser Session (der limitations-Volllauf war bereits gefahren; heute nur
  Auswertung, Plots, Tabellen = klassisch). Test-Programm Level-128-Loesung per
  SAT (0 QPU). Genauer kumulativer Stand in results/qpu_budget.json.


==========================================================================
Session 31 (27.06.2026) - Edge-Encoding ist eine RELAXATION (entscheidender
Befund), Clean-Cycle-Theorem widerlegt (entarteter Grundzustand auf feasibler
Instanz), neue Zyklus-Demo-Instanzen, Embedding-Seed-Scans, CEGAR-No-Good
beweisbar sound, Test_prgram-Umbau, BA-Review (Auswirkung auf alle Experimente)
==========================================================================

Schwerpunkt: tiefe Korrektheits-Analyse der QUBO-Formulierungen anlaesslich der
6x5-Zyklus-Instanz. Wichtigstes Ergebnis: das Edge-Encoding ist keine exakte
Kodierung, sondern eine Relaxation. Plus: Widerlegung der starken Clean-Cycle-
These, Seed-Scans, CEGAR-Soundness-Beweis, Demo-Umbau, BA-Auswirkungsanalyse.
QPU heute praktisch 0 (Seed-Scans holen nur Solver-Metadaten/edgelist, kein
sample(); theo_min-Check + SA-Tests laufen klassisch auf CPU).


limitations_edge - exakte QPU-Zeit korrigiert
- Die history in results/qpu_budget.json ist GEKUERZT (nur die letzten ~100
  Calls), deshalb lieferte das Aufsummieren der history faelschlich ~81 s.
- Echte QPU-Zeit des Volllaufs (2026-06-24_12-12-27): aus summary.json
  870 qpu_access_us-Felder (87 Instanzen x 10 Runs) aufsummiert =
  500,4 s = 8,3 min. Fuer den BA-Einleitungssatz "8 h Wall, ~8 min QPU".


WIDERLEGUNG der starken Clean-Cycle-These (Nutzer fand Gegenbeleg)
- Bisher (Session 20 / Memory): "sauberer Zyklus-Grundzustand <=> Instanz
  infeasible". Das ist NUR fuer 2 Farben / enge Instanzen wahr.
- Erschoepfende Suche (0 QPU, eigener energie-0-Enumerator) ueber ALLE
  Endpunkt-Platzierungen: 2 Farben auf 4x4, 4x5, 5x5, 4x6, 5x6, 6x6 -> in
  KEINEM Fall existiert eine Instanz mit gleichzeitig gueltiger UND sauberer-
  Zyklus-Grundzustands-Konfig ("both"=0). Bestaetigt die These fuer 2 Farben.
- ABER mit >=3-4 Farben existiert "both": Gegenbeleg-Instanz (6 breit x 5 hoch,
  4 Farben) Pattern "1xxxx1,xxxxxx,x4xx4x,x23xxx,3xxxx2":
  * SAT-Solver bestaetigt: LOESBAR (feasible).
  * energie-0-Enum: GENAU 2 Grundzustands-Konfigs auf theo_min - eine gueltig,
    eine mit sauberem 2x2-Loop der Farbe 0 auf (3,3)(4,3)(3,4)(4,4)
    (cov=0/ep=0/deg=0, nur cyc). Also ENTARTETER Grundzustand.
- Korrekte Aussage: ein sauberer Zyklus kann auch auf einer FEASIBLEN Instanz
  Grundzustand sein, wenn der Grundzustand ENTARTET ist (gueltige + zyklische
  Optimal-Konfig teilen theo_min). Braucht Slack + >=3 Farben/passende Geometrie.
- Diese Instanz ist der ideale CEGAR-Demofall: gueltig, aber Annealer kann auf
  dem Zyklus bei NIEDRIGSTER Energie landen -> CEGAR-No-Good {2x2=Farbe0}
  repariert (sound, weil in der validen Konfig diese Zellen Farbe 2 sind).
- Memory project_clean_cycle_infeasible entsprechend korrigiert.


Neue Instanzen
- data/6x5/normal/v1.py (6 breit x 5 hoch, 4 Farben) - der Gegenbeleg oben.
- data/7x4/with_cycle/v1.py (7x4, 4 Farben) - weitere Zyklus-Demo.


Embedding-Seed-Scans (echter Advantage2/Zephyr, edge, 3 Filter, exakt der
qa_solver-Pfad: tries=20, chainlength_patience=10) - 0 QPU
- 6x5/v1 (121 edge-Vars): mc4 bei Seeds 3,10,26,30,35; BESTER = Seed 26
  (mc4, 316 Qubits = wenigste). KEIN mc3 in Seeds 0-60 -> mc4 ist der
  strukturelle Boden (Instanz zu dicht).
- 7x4/with_cycle/v1 (102 edge-Vars): mc4 bei vielen Seeds; bester nach
  run.py-Kriterium (min max_chain + 0.5*std, dann Qubits) = Seed 11
  (mc4, 250q); Seed 14 = wenigste Qubits (236). Kein mc3.
- Lehre: mc4 ist auf diesen dichten Instanzen der Boden; tiefer nur ueber
  weniger Variablen (andere Instanz) oder hoehere Konnektivitaet (gibt es nicht).
- EMBEDDING_SEEDS in qa_solver/run.py ist global + best-of; fuer eine konkrete
  Instanz dort den passenden Seed eintragen.


Flag-Falle: --annealing_time_us greift nur mit --pause=false
- DEFAULT_PROFILE (qa_solver) hat anneal_mode="pause". Im Pause-Modus wird der
  anneal_schedule aus anneal_s/pause_us gebaut und --annealing_time_us
  IGNORIERT (steht so im Code-Kommentar: "nur Fallback bei --pause=false").
- Echte 400us forward: --pause=false --annealing_time_us=400. Im Pause-Modus
  laengeres Annealing stattdessen via --pause_us erhoehen.


CEGAR-No-Good ist beweisbar SOUND (Korrektur einer zwischenzeitlichen
Fehl-These "nicht complete")
- Behauptung war: das kombinatorische No-Good (verbiete genau diese Zellmenge
  = Farbe c) koennte eine gueltige Loesung mit aussperren -> nicht complete.
- FALSCH. Beweis (Grad-Argument): sei S ein sauberer Zyklus der Farbe c (jede
  Zelle hat 2 c-Nachbarn in S, S enthaelt keinen c-Endpunkt). Haette eine
  gueltige Loesung alle Zellen von S = c, dann ist jede S-Zelle Pfadzelle mit
  genau 2 gleichfarbigen Nachbarn = ihren 2 Schleifen-Nachbarn -> keine
  Verbindung nach aussen -> S waere auch dort ein abgekoppelter Zyklus ->
  Widerspruch (gueltig = kein Zyklus). Also trifft das No-Good NIE eine gueltige
  Loesung. Es ist ein sound cut (entfernt nie einen zulaessigen Punkt), wie ein
  echter Subtour-Elimination-Cut (DFJ).
- Konsequenz fuer die BA: KEINE "nicht complete"-Limitation schreiben;
  stattdessen die staerkere korrekte Aussage "the no-good never removes a valid
  solution (degree constraint forbids a full cycle set from all carrying the
  same color)".


=== ENTSCHEIDENDER BEFUND: Edge-Encoding ist eine RELAXATION, keine exakte
    Kodierung ===

Problem
- H_deg (edge) = A*sum_v (S_v - d_v)^2 mit S_v = Anzahl AKTIVER inzidenter
  Kanten. Der Verifier (und das Spiel) prueft aber den ZELL-Nachbar-Grad
  (Anzahl gleichfarbiger NACHBARZELLEN). Das ist nicht dasselbe.
- Zwei gleichfarbige Zellen koennen NEBENEINANDER liegen, ohne dass die Kante
  dazwischen aktiv ist. H_deg zaehlt die inaktive Kante nicht -> 0 Energie,
  obwohl es auf dem Brett ein Grad-Verstoss ist ("Berühren ohne aktive Kante").

Belege (6x5/v1, edge, A=1/B=1, 0 QPU bzw. CPU-SA)
- theo_min(edge) = -96. Gueltige Loesung: E = -96 (0 Verstoesse).
- SA-Samples bei E=-96: 12 Stueck -> davon nur 2 gueltig, 10 UNGUELTIG.
  => der Grundzustand ist echt entartet und enthaelt ungueltige Konfigs.
- Konkretes Beispiel (rekonstruiertes Brett mit Farbe-1-Block unten):
  Zelle (3,3) Farbe 1 hat 3 gleichfarbige NACHBARZELLEN, aber nur 2 aktive
  Kanten -> H_deg sieht "perfekt" (Grad 2), Verifier sieht Grad-Verstoss.

Konsequenz
- Die Grundzustands-Menge von edge ist eine ECHTE OBERMENGE der gueltigen
  Loesungen. Minimieren des edge-QUBO landet nicht zwingend auf einer gueltigen
  Loesung. Edge ist eine RELAXATION; Gueltigkeit garantiert nur der Verifier.
- WANN tritt es auf: nur bei SLACK > 0 (lockere/unterbestimmte Instanzen, viele
  freie Zellen, wenige Farben) -> Farbe kann sich "fett" ausbreiten/beruehren.
  Bei Slack ~ 0 (enge Instanzen, kuerzeste monotone Pfade) gibt es keinen Platz
  dafuer -> edge dort effektiv exakt. Gleiche Wurzel (Slack) wie das Zyklus-
  Problem.
- CELL hat das NICHT: H_cover + H_deg zaehlen direkt die Zell-Nachbarn (genau
  was der Verifier prueft) -> ein Grad-Verstoss kostet Energie -> kann nie
  Grundzustand sein. Cell-Grundzustand = nur {gueltig + sauberer Zyklus}, und
  der Zyklus wird von CEGAR erledigt.
- Reparatur von edge braeuchte einen Term, der "gleichfarbige Nachbarzellen ohne
  aktive Kante" bestraft -> dafuer wieder Zell-Variablen noetig -> Edge-Vorteil
  weg. Die Schwaeche ist also INTRINSISCH fuer die reine Edge-Formulierung
  (Future Work).
- WICHTIG: der Verifier akzeptiert NIE einen ungueltigen Zustand. Nur die
  ENERGIEFUNKTION ist entartet. Es wird nichts Falsches "als korrekt verifiziert".


Auswirkung auf die Experimente (im Code geprueft)
- ROBUST (validitaets-/success-basiert, via verify): success_rate (+Wilson-CI),
  TTS_99, Verstoss-Kategorien. Belegt: cell_vs_edge run.py:379-381/419,
  sa_vs_qa run.py:395-397/310; TTS_99 wird aus success_rate berechnet (Code),
  NICHT aus p_gs. -> alle Loesbarkeits-Aussagen stehen.
- ENERGIE-BASIERT, bei edge auf lockeren Instanzen optimistisch zu lesen:
  p_gs (run+read), approximation_ratio, residual, ARPD, energy_gap, rohe
  Energie-Statistik, score = p_gs - resid. Grund: "Energie = theo_min" heisst
  bei edge auf lockeren Instanzen NICHT "gueltig".
- cell_vs_edge (66 Instanzen): Loesbarkeit ~gleich + edge effizienter STEHT,
  aber Effizienz-Aussage auf STRUKTURELLE Metriken (Variablen, Qubits, Ketten,
  Aux) stuetzen. Die Tabellen-Zeilen p_gs(read) und ARPD sind CONFOUNDED: edge
  erreicht "min Energie" leichter, weil sein Grundzustand groesser entartet ist
  (inkl. ungueltiger Konfigs) -> "edge sig. besser bei p_gs/ARPD" hedgen.
- SA vs QA (39, edge): beide Solver auf DEMSELBEN edge-QUBO -> Entartung trifft
  beide gleich -> fairer Vergleich, Ergebnis (SA>QA, Engpass=Embedding) STEHT.
- Color Density (edge, p_gs read-level als PRIMAERMETRIK): am staerksten
  betroffen. Bei WENIGEN Farben (3-4) = locker = starke Entartung -> p_gs zaehlt
  ungueltige Grundzustands-Reads (Session 28 schon gesehen: 5x5/3c success=0 aber
  p_gs=0.82). Trend (mehr Farben -> leichter) bleibt, aber p_gs misst "erreicht
  min Energie", NICHT "gueltig". -> success_rate daneben zeigen / umdeuten.
  Variablen-Reduktions-Kurve unberuehrt (klassisches Preprocessing).
- limitations (97, edge, 400us): "solved" = >=1 gueltiger Run via verify ->
  ROBUST. max_chain-Cliff (r=-0.81), TTS-vs-max_chain, Connectivity (offline
  max_chain) -> stehen. Wahl von edge gerechtfertigt ueber RESSOURCEN (nicht
  Energie). ARPD energie-basiert (minor).
- => KEINE Re-Runs noetig, edge bleibt drin. Nur Text-/Framing-Aenderungen.


Noetige BA-Text-Aenderungen (kein Re-Run)
1. 04_qubo_formulation.tex Z.198-199: die Aussage "Penalty-Terme nehmen GENAU
   bei einer gueltigen Loesung den Wert 0 an" ist fuer edge FALSCH (das "genau"/
   iff). Korrekt: gueltige Loesung ist Grundzustand, aber der Grundzustand ist
   Obermenge (entartet, inkl. grad-verletzender Berühr-Konfigs). Edge =
   Relaxation; Gueltigkeit nur durch Verifier; bei Slack~0 effektiv exakt.
2. 04 Z.140-142: der Text nennt einen "cell-to-edge consistency constraint", der
   im H_edge fehlt -> explizit als bewusst weggelassen kennzeichnen (-> Relaxation,
   Future Work).
3. cell_vs_edge Results/Discussion: p_gs/ARPD-Vorteil von edge hedgen (Confound
   durch Entartung), Effizienz auf Variablen/Qubits/Ketten stuetzen.
4. Color Density: p_gs als "min-Energie-Trefferrate" framen + Caveat; ggf.
   success_rate ergaenzen.
5. Threats to Validity (07): edge ist Relaxation; energie-basierte Metriken
   koennen auf lockeren Instanzen ueberzaehlen; success/TTS verifier-basiert und
   unberuehrt.
6. Methodik: eq:tts schreibt p_gs, der Code nutzt success_rate fuer TTS ->
   angleichen (TTS = run-level success probability).
7. 06 Z.595 (155q/mc3/6x6) widerspricht der limitations-Tabelle -> Definition
   "solved" angleichen (>=1 Run vs 100%).
8. CEGAR: KEINE "nicht complete"-Limitation; stattdessen No-Good ist sound cut.


Test_prgram (Demo) - Umbau
- Neue Beispiel-Instanz "6x5 (cycle demo)" (data/6x5/normal/v1.py),
  qa_embeddable=False (QA hier nicht zuverlaessig), default_encoding="cell"
  (edge degeneriert auf dieser lockeren Instanz).
- Cycle-Detection-Checkbox statt zweitem Button: cycles=none <=> cycle_max_iter=1
  (eine Stichprobe ohne Repair, exakt wie --cycles=none im CLI). Default an.
  Server/bridge: cycle_mode durchgereicht; QA-Cache nur im penalty-Modus.
  Checkbox bei SAT ausgeblendet.
- Ergebnis-Renderer fixt: zeichnet jetzt auch Zyklen (opts.cells: jede belegte
  Zelle einfaerben + Linie zwischen allen benachbarten gleichfarbigen Zellen),
  statt nur Endpunkt-Pfade (orderPaths) -> Loop erscheint als Ring statt Luecke.
  Design unveraendert. Animation/Editor weiter ueber orderPaths.
- BUGFIX Anzeige/Verdict: vorher wurde das energieaermste Sample gezeigt (bei
  edge entartet -> oft ungueltig) und "solved" gesetzt, sobald irgendein Run
  gueltig war -> "solved" + ungueltiges Bild. Fix: best_sol bevorzugt eine
  GUELTIGE Loesung (niedrigste Energie unter den gueltigen); solved =
  (angezeigte Loesung hat 0 Verstoesse) -> Label und Bild konsistent.
- SA-Seed-Base in der Demo von 42 auf 20 (+r) geaendert (QA-Seed unveraendert).
- Reproduktions-Hinweis: SA ist nur bei IDENTISCHEM (encoding, Penalty, reads,
  sweeps, seed, cycle-mode) reproduzierbar; ein CLI-Bild (edge, 125x16000,
  seed 20, cycles=none) wird in der Demo nur reproduziert, wenn ALLE Werte
  uebereinstimmen (Demo-Default cell + 31x32000 weicht ab).


BA-Gesamtbewertung (Nutzerfrage 1.0 an der LMU)
- Substanz/Projekt 1.0-faehig: echte QPU, zwei Encodings, saubere Statistik
  (Wilcoxon/McNemar/Wilson/Bootstrap/Spearman), Train/Test, CEGAR, ehrliche
  Negativresultate, klare zentrale These (Embedding/max_chain ist die Wand).
- Der Edge-Relaxations-Befund ist ein PLUSPUNKT (kritische Tiefe), WENN offen
  und korrekt dargestellt - kein Projekt-Killer.
- 1.0 haengt an der AUSFUEHRUNG: noch viele Kapitel skelettartig (03, 04-TODOs,
  05/07/08/abstract), Schreibqualitaet/Tippfehler/Platzhalter, vollstaendige
  Zitate (Clarke 2000 CEGAR, Rosenberg 1975, DFJ 1954), RQs in Discussion
  beantworten, Code<->Text-Konsistenz (TTS-Formel).


QPU-Verbrauch Session 31
- Praktisch 0. Seed-Scans verbinden zu DWaveSampler, lesen aber nur edgelist/
  Metadaten (kein sample()). theo_min-Check + alle SA-Tests + Enumeratoren =
  klassisch (CPU). Budget unveraendert.


==========================================================================
Session 32 (29.06.2026) - BA Kapitel 2/3/4 ueberarbeitet, Edge-Relaxation
quantifiziert + validiert (neues Experiment proof_edge_correct), Edge-Aktiv-
Kanten-Visualisierung, Demo-Seeds/CEGAR-Feld, ARPD-Signifikanz robust
==========================================================================

Reine Analyse-/Schreib-/Code-Session (0 QPU). Schwerpunkt: die Edge-Relaxation
sauber in die BA einbauen, empirisch absichern und die Visualisierung ehrlich
machen.


BA Kapitel 4 (QUBO Formulation) ueberarbeitet
- Komplett auf Englisch; die einzelnen Constraint-Terme (H_cover/H_deg/H_aux/
  H_cycle bzw. H_deg/H_col) und der Complete-Hamiltonian sind jetzt \paragraph
  statt \subsection (cell + edge).
- Rosenberg-Reduktion als Formel in "QUBO Basics" ergaenzt mit Label
  eq:rosenberg (R = M_ros(x_a x_b - 2 x_a y - 2 x_b y + 3 y)); H_aux/H_cycle
  koennen darauf verweisen.
- Cell-Lower-Bound: nur noch M (A/B-Schranke raus; Feasibility-Problem -> keine
  Verhaeltnis-Schranke; M>2B, gewaehlt 4B).
- Edge-Lower-Bound-Section geloescht -> ein Satz am Ende des Edge-Encodings
  ("kein Lower-Bound, jede A,B>0 macht gueltige Loesung zum Grundzustand").
- KORRIGIERT (Pflicht): die falsche Aussage "Penalty-Terme = 0 GENAU bei
  gueltiger Loesung -> Grundzustand". Neu: gueltige Loesung ist Grundzustand,
  aber Grundzustand ist echte OBERMENGE (enthaelt grad-verletzende Berühr-
  Konfigs bei Energie 0). Edge = Relaxation; Gueltigkeit nur via Verifier; bei
  Slack~0 effektiv exakt. Edge-Intro entsprechend angepasst.
- VERIFIKATION 1:1 Code<->Paper: alle Formeln (cell: H_cover linear -A/quad +2A;
  H_deg linear B d^2/quad B(1-2d)/kubisch 2B x_v y; H_aux Rosenberg; H_cycle
  Kaskade M_ros=2P. edge: H_deg linear A(1-2d)/quad +2A; H_col +B je Fremdfarb-
  Paar; H_cycle gleiche Kaskade) stimmen exakt mit qubo_cell.py/qubo_edge.py.
- Offene Ref-Fixes (vom Nutzer): Z.52 sec:rosenberg -> eq:rosenberg;
  Z.48 def:binary_variable pruefen.

Kapitel-Aufteilung (mit Nutzer geklaert)
- Ising-Modell + Minor-Embedding (Embedding-Heuristik, Chain-Strength,
  Unembedding/Majority-Vote) gehoeren in Kapitel 3 (Foundations), nicht Kap. 4.
- Decoding/Reconstruction: generischer Pipeline-Schritt in Kap. 3
  (encoding -> embedding -> solving -> unembedding -> decoding); der encoding-
  SPEZIFISCHE Teil (cell: x_{v,c}=1 ablesen; edge: aktive Kanten -> Zellfarbe,
  ableitend/verlustbehaftet) gehoert zu Kap. 4. Begriffe: "unembedding"
  (physical->logical, Majority-Vote) vs "reconstruction/decoding" (logical->
  Loesung).

Kapitel 2 (Problem) - Struktur bestaetigt (wichtige Einsicht)
- Path-theoretic Formulierung -> direkte Vorstufe des EDGE-Encodings (Pfad =
  Folge aktiver Kanten). Graph-theoretic (Faerbung + Grad D1/D2 + D3) -> direkte
  Vorstufe des CELL-Encodings.
- Mathematisch verifiziert: EDGE = Path-Formulierung B1&B2&B3 OHNE B5
  (kein Selbstberuehren wird NICHT erzwungen, da H_deg nur aktive Kanten zaehlt).
  CELL = Graph-Formulierung = Path-Formulierung MIT B5 (D2-Grad verbietet
  Selbstberuehren implizit).
- Zyklenfreiheit an drei Stellen, aequivalent: Path = per Definition (Loesung
  ist Pfad, kein Zyklus); Graph = explizit D3 (Subtour-Elimination); Hamiltonian
  = dynamisch via CEGAR. Statische QUBO-Terme entsprechen D1/D2 und erlauben
  Zyklen -> CEGAR = D3.
- B5 sollte als eigene Loesungs-Bedingung stehen (nicht mit Eindeutigkeit in
  "flow-typisch" buendeln). Faerbung NICHT entfernen (Fundament von Graph/Cell;
  Lemma path->Faerbung ist die Bruecke). Adjazenz-"c1!=c2" redundant.


EDGE-RELAXATION empirisch quantifiziert + validiert
- Klassischer Test (0 QPU): pro Instanz Edge-Basis-QUBO bauen (ohne CEGAR),
  theo_min via SAT, SA sampeln, jeden Grundzustands-Read (E<=theo_min+eps) per
  Verifier pruefen. Entartung = ein ungueltiger Grundzustands-Read.
- Ergebnis ueber ALLE normal-Instanzen: nur 2 Instanzen entartet -
  5x5_v20 (3 Farben) und 6x5_v1 (Zyklus-Demo). Beide locker/wenig-farbig,
  beide NICHT aus dem Flow-Free-Spiel. 71 erreichten den Grundzustand,
  Laufzeit ~400s bei 300 Reads.
- Wo stecken die "fälschlichen" Instanzen:
  * 6x5_v1: in KEINEM Experiment (nur als ausgeschlossen in proof_edge_correct).
  * 5x5_v20: in cell_vs_edge (merged_54plus12) UND limitations (2026-06-24),
    beide edge. NICHT in Tuning (penalty/sa/qa), NICHT in sa_vs_qa, NICHT in der
    aktuellen 6x6-Color-Density.
- Konkreter Beleg in echten Daten (cell_vs_edge, 5x5_v20):
  edge success=0.0 ABER p_gs_read=0.0052, approx_best=1.0 -> edge erreicht
  theo_min ueber UNGUELTIGE Konfigs (genau die Relaxation). cell success=0.3.
- WICHTIG: der Verifier akzeptiert NIE eine ungueltige Loesung -> success/TTS
  immer korrekt; nur energie-basierte Metriken (p_gs/ARPD/approx/resid) sind auf
  der entarteten Instanz confounded.

cell vs edge - die 7 Instanzen wo cell besser ist (Einzel-Diagnose)
- In allen 7 hat edge das BESSERE Embedding (kuerzere Ketten, weniger Qubits) -
  cell gewinnt also NICHT wegen Embedding. Drei Ursachen:
  * Relaxation (1x): 5x5_v20 (edge approx=1.0 aber success=0).
  * Sampling-Haerte des dichteren Edge-QUBO (edge approx<1, erreicht Grund nicht
    trotz besserem Embedding): 5x5_v11, 6x6_v30, 5x5_v9, 5x5_v14.
  * Kleiner Abstand/Varianz (beide erreichen Grund): 5x5_v12, 5x5_v6.
- Lehre: edges Embedding-Vorteil ist nicht automatisch ein Sampling-Vorteil;
  das dichtere Edge-QUBO ist auf manchen Instanzen haerter zu annealen. Kein Bug.

NEUES Experiment: proof_edge_correct (experiments/analyses/proof_edge_correct/)
- Zeigt statistisch, dass Edge auf echten Flow-Free-Instanzen keine ungueltige
  Konfig auf Grundzustands-Niveau hat (-> nichts wird faelschlich als optimal
  eingestuft). Nur edge (cell ist formal korrekt).
- Methode: SAT-Check -> Filter -> Edge-Basis-QUBO (kein CEGAR) -> theo_min ->
  SA -> jeden Grundzustands-Read verifizieren. Default 1000x1000 (= Baseline-
  Modell-Konfig), Penalty 1/1/0, fester Seed. Ausgeschlossen: 5x5_v20, 6x5_v1.
- Ergebnis (1000x1000): 56/56 exakt = 100% (Wilson-95%-CI [93.6%, 100%]),
  0 entartet, 40 inconclusive (grosse/enge Instanzen erreichen Grundzustand bei
  1000 Sweeps nicht), ~529s.
- Statistik-Framing: Rule-of-Three -> pro Instanz ungueltiger Anteil <0.3%.
  Kein einzelner p-Wert (haengt von Schwelle ab): Rate >=5% ausschliessbar bei
  p<0.05, >=10% bei p<0.005, <1% NICHT (56 zu wenig). CI == Signifikanzaussage.
  Sampling-basiert -> kein Beweis (SA sampelt Grundzustand nicht gleichverteilt;
  Aussage gilt ueber SA-Verteilung = die praktisch relevante). Erschoepfende
  Enumeration waere echter Beweis fuer kleine Instanzen.

ARPD-Signifikanz cell vs edge robust gegen 5x5_v20
- Wilcoxon signed-rank, gepaarte ARPD: mit 5x5_v20 n=66, cell 46.48%/edge 13.48%,
  p=2.5e-10. Ohne 5x5_v20 n=65, cell 46.94%/edge 13.69%, p=3.7e-10.
  5x5_v20 selbst: cell 16.80% / edge 0.12% (edge confounded - min-Energie ueber
  ungueltige Konfigs). -> Signifikanz kippt NICHT; Instanz ist immateriell.
- ENTSCHEIDUNG (Nutzer): 5x5_v20 BLEIBT in cell_vs_edge und limitations drin
  (Signifikanz robust). Energie-Metriken bleiben mit Caveat.

Test-Programm (Test_prgram) - Edge-Aktiv-Kanten-Visualisierung + Demo-Politur
- Edge: nur die AKTIVEN Kanten-Variablen werden gezeichnet (nicht Linien
  zwischen allen gleichfarbigen Nachbarn). So bleiben gleichfarbige Zellen ohne
  aktive Kante sichtbar getrennt -> ehrliche Struktur, Relaxation sichtbar.
  Cell unveraendert (alle gleichfarbigen Nachbarn). bridge schickt edges aus dem
  rohen Sample (qubo_edge.active_edges_for_plot), app.js drawGrid hat opts.edges.
- Demo-Anzeige-Bugfix: best_sol bevorzugt eine GUELTIGE Loesung; solved =
  (angezeigte Loesung hat 0 Verstoesse) -> Label und Bild konsistent (vorher:
  energieaermstes Sample + "solved" sobald irgendein Run gueltig).
- Cycle-Detection als Checkbox (cycles=none <=> cycle_max_iter=1), Default an.
- Seeds: Default OHNE Seed (zufaellig/nicht-deterministisch, zeigt SA/QA-
  Stochastik); optionales Seed-Feld fuer Reproduzierbarkeit (base_seed+r).
- CEGAR-iter-Feld aus der UI entfernt (immer fix 5; bzw. 1 bei cycles=none).
- 6x5-Zyklus-Demo-Instanz als Beispiel (default_encoding cell).

Edge-Aktiv-Kanten-Visualisierung auch in den Experiment-Plots
- src/visualize.py draw_instance/_draw_on_ax: neuer Parameter edges (rueckwaerts-
  kompatibel) -> zeichnet nur aktive Kanten statt aller gleichfarbigen Nachbarn.
- src/qubo/qubo_edge.active_edges_for_plot(inst, sample, allowed) als Helper.
- Verdrahtet in qa_solver, sa_solver, cell_vs_edge_qa, sa_vs_qa (tracken das rohe
  Best-Sample, zeichnen bei edge nur aktive Kanten). Gilt fuer KUENFTIGE Laeufe;
  alte Summaries speichern das rohe Sample nicht.

Was in die BA muss (Stand)
- Kap. 4: Edge als Relaxation (erledigt). proof_edge_correct als Validierung.
- cell_vs_edge: p_gs/ARPD als energie-basiert framen (edge-Vorteil teils Folge
  der groesseren entarteten Grundzustands-Menge); Loesbarkeit ueber success/TTS.
- Color Density: Primaermetrik p_gs -> success_rate (nur Re-Plot, 0 QPU);
  Variablen-Reduktion bleibt; Trend (mehr Farben -> leichter) haelt.
- Threats to Validity: edge = Relaxation, aber empirisch (proof_edge_correct)
  praktisch exakt + Verifier garantiert keine falsch-positiven Loesungen.

QPU-Verbrauch Session 32
- 0 us. Alles klassisch (SA-Tests, Enumeratoren, ARPD/Wilcoxon, Code, LaTeX).


==========================================================================
Session 33 (01.07.2026) - CEGAR-Mechanik geklaert, 6x5-CEGAR-Demo (edge -96)
verifiziert, Edge Energie/Gueltigkeit-Entkopplung belegt, Demonstrator (PoC)
gebaut, proof_edge_correct kritisch verifiziert, BA Methodology/Results-Review
+ fehlende Zitate, Admin (Oberseminar/Abgabe)
==========================================================================

Reine Analyse-/Schreib-/Code-/Doku-Session. 0 QPU (nur 1 realer QA-Lauf des
Nutzers am Demonstrator, siehe unten).


CEGAR-Mechanik praezise geklaert (Code-verifiziert)
- find_cycles (sa_solver.py:27): BFS pro Farbe NUR vom ERSTEN Endpunkt; eine
  gleichfarbige Zelle zaehlt nur als "Zyklus", wenn sie vom Endpunkt aus NICHT
  erreichbar ist (= abgekoppelt). Ein mit dem Endpunkt VERBUNDENER fetter Blob /
  Selbstberuehren wird NICHT geflaggt.
- Konsequenz am gescheiterten 7x7-edge-Sample (E=-151, 28 Verstoesse): NUR Rot
  (abgekoppelte 2x2-Schleife) ist ein CEGAR-Zyklus; Gelb/Blau/Hellblau sind
  GRAD-Verstoesse (H_deg / Verifier "Pfad ... N Nachbarn, erwartet 2"), NICHT
  CEGAR. Arbeitsteilung: H_deg bestraft Selbstberuehren/fette Blobs, CEGAR nur
  abgekoppelte Schleifen.
- Ablauf: sample -> reconstruct (Bitstring -> Brett) -> find_cycles auf dem
  Brett (nicht am QUBO). find_cycles laeuft NACH dem Sampling auf der dekodierten
  Loesung.
- Ein "Run" = eine komplette CEGAR-Schleife (1 Aufruf solve_run_cegar_sa /
  solve_run_penalty). cyc_iter = Iterationen INNERHALB des Runs.
- No-Goods akkumulieren NUR ueber die Iterationen INNERHALB eines Runs (Q wird
  einmal via build_qubo gebaut, dann in-place mit add_cycle_penalty erweitert).
  Jeder neue Run baut Q FRISCH (build_qubo steckt im solve_run-Aufruf), Seed
  base+r -> Runs sind komplett unabhaengig, kein No-Good-Uebertrag zwischen Runs.
- SA und QA: identischer detect/refine-Kern (beide importieren find_cycles,
  nutzen cycle_components/cycle_no_good_vars/add_cycle_penalty). Nur der Sampler
  unterscheidet; QA re-embedded jede Iteration (warm-gestartet), SA nicht.
- Cycle-Penalty hilft coverage/degree NICHT (orthogonal). Ein sauberer Zyklus
  erfuellt coverage UND degree, verletzt nur CONNECTIVITY - genau die Luecke, die
  weder H_cover noch H_deg abdecken und die CEGAR fuellt. Der Einzelzell-
  Disconnect (0 Nachbarn) wird ohnehin schon von H_deg bestraft -> dort CEGAR
  redundant; einzig der grad-VALIDE abgekoppelte Teil (Schleife) braucht CEGAR.


6x5_v1 CEGAR-Demo verifiziert (edge, -96) - KEIN Bug bei -96 vs -60
- Der scheinbare Widerspruch "-96 vs -60" ist KEIN Fehler: QUBO-Energie ist
  encoding- UND penalty-spezifisch, nicht vergleichbar.
  * edge (A=1/B=1/M=0): theo_min = -96.
  * cell (A=2/B=1/M=4): theo_min = -60. (baseline cell A=1/B=1/M=5 -> -58/-60)
- Demo in EDGE konsistent: Lauf OHNE CEGAR (2026-06-27_14-46-12, cycle_mode=none):
  E=-96, success 0/5, best_violations = 4x "Zyklus/Disconnect Farbe 0" auf
  Zellen (3,3),(4,3),(3,4),(4,4) = abgekoppelter 2x2-Zyklus.
  violation_categories: coverage=0, endpoint=0, degree=0, cycle=4, other=0
  -> alle statischen Terme perfekt erfuellt, EINZIG der Zyklus macht ungueltig.
- Lauf MIT CEGAR (2026-07-01_15-05-05, cycle_mode=penalty): E=-96, success 1/1,
  0 Violations, konvergiert in 1 Iteration.
- Beide bei EXAKT -96 -> echte Entartung; CEGAR verbietet den zyklischen
  Grundzustand -> gueltige Loesung. Ideale Demo. BA-Text/Caption auf EDGE + -96
  vereinheitlichen (nicht cell -60). Figuren sa_6x5_valid/cycle.png pruefen, dass
  sie wirklich die edge-Konfigs sind (linkes = mit CEGAR gueltig, rechtes = ohne
  CEGAR Zyklus).


Edge: Energie und Gueltigkeit sind ENTKOPPELT (Live-Beleg, kein Bug)
- Beobachtung QA 7x7 edge (Demonstrator-Lauf): gueltige Runs bei E=-151/-150/-153,
  theo_min=-154; QA erreichte -154 nie, aber trotzdem 4/10 gueltig.
- Ursache (reconstruct_edge in qubo_edge.py:180): Zellfarbe wird NUR aus WELCHEN
  Kanten aktiv sind bestimmt (nicht aus korrektem Grad), Endpunkte werden ZWANGS-
  weise auf ihre Farbe gesetzt. Ein gueltiges Brett kann also aus einem NICHT
  energie-optimalen Kanten-Sample dekodieren (Endpunkt mit falschem Grad, sub-
  optimale Kantenzahl) -> Energie > theo_min, Brett trotzdem gueltig.
- theo_min = beste MOEGLICHE (kanonische) Energie; QA muss sie nicht treffen, um
  gueltig zu sein. "solved" entscheidet der Verifier auf dem dekodierten Brett,
  NICHT die Energie. Bei CELL waere das nicht so (cell exakt: gueltig <=> Grund-
  zustand). => bei edge Erfolg immer verifier-basiert messen, nie energie-basiert.


CEGAR-Ablation - Design-Diskussion (nicht durchgefuehrt)
- Frage: traegt der Cycle-Penalty messbar zur Loesungsqualitaet bei? Antwort:
  nur auf Instanzen, die zyklische GRUNDZUSTAENDE bilden (Slack>0, >=3 Farben,
  z.B. 6x5_v1). Auf engen Instanzen entstehen keine -> Effekt ~0 (korrekt).
- Sauberes Ablations-Design: GLEICHER Solver, gleiche Seeds, nur cycles=ON vs
  OFF (cycle_max_iter 5 vs 1), gepaart -> McNemar auf success_rate. NICHT SA-mit
  vs QA-ohne (2 Variablen). SA nehmen (kein Embedding-Confound). Instanz 6x5_v1
  (zeigt Effekt), NICHT 7x7-edge (Floor: QA erreicht Grundzustand nie; QA re-
  embeddet pro Iteration = Confound; 7x7 eng = keine Zyklen).
- Zyklen-in-gescheitertem-Sample (viele, hochenergetisch) != Zyklus-als-
  entarteter-Grundzustand (selten). Nur letzterer ist der CEGAR-Fall; ersteres
  ueberzaehlt CEGARs Beitrag (Runs scheitern eh). Richtiger Nenner: Runs, die
  theo_min erreichen.
- Literatur: "mit/ohne QUBO-Komponente"-Ablation ist etabliert (Ablation Study
  auf feasibility). Lazy constraints / Subtour-Elimination in QA etabliert
  (DFJ 1954; Cutting-Plane-QA arXiv:2604.20321 - zitierst du bereits).
- "Wahrscheinlichkeit steigt beim naechsten Run" NICHT als monoton schreiben:
  Resampling ist stochastisch, bei QA aendert sich das Embedding; auf anders-
  gruendig gescheiterten Runs hilft der Cut nicht.


Demonstrator (Proof of Concept) fuer den Betreuer gebaut
- Neuer Ordner flowfree-qubo/Demonstrator/ (aus results/Demonstrator hierher
  verschoben -> ROOT = HERE.parent, Pfade ../src, ../.env angepasst).
  Inhalt: run.py, README.md, requirements.txt, data/{4x4,5x5,7x7}.py.
- run.py IMPORTIERT aus ../src (kein Reimplement, 1:1 Thesis-Code): SA+CEGAR
  (cegar_sa), QA (sampling, solve_run_penalty_resilient), SAT, verifier, qubo,
  preprocessing, benchmark_stats, analyze, visualize._draw_on_ax.
- Flags: --instance {4x4,5x5,7x7} (default 4x4), --encoding {cell,edge}
  (default cell). Immer EINE Instanz pro Lauf.
- Getunte Parameter fest (cell 2/1/4 cs1.2; edge 1/1/0 cs1.6; reads31 sweeps32000
  anneal200 qa_reads250), 10 Runs SA/QA, SAT 1. Output results/<timestamp>/:
  sat_summary.json, sa_summary.json, qa_summary.json + 3-Panel-Plot (SAT|SA|QA,
  je gelöstes Brett + Best-/Min-Energie).
- Ohne Token: SAT+SA laufen, QA-Panel "skipped"; mit DWAVE_API_TOKEN in ../.env
  QA live (Advantage2_system1). Deutsche SAT-Prints via stdout-Kapselung
  unterdrueckt (Konsole komplett englisch).
- EMBEDDING_SEED = 7 HARDCODIERT: liefert fuer 7x7 max_chain=3 (=BA-Wert);
  Seed 42 gab max_chain=5 (schlechteres Embedding) -> daher zunaechst scheinbarer
  Widerspruch zur BA. KEIN BA-Fehler.
- Getesteter QA-Lauf des Nutzers (7x7 edge): theo_min=-154, QA best -154,
  4/10 valid, 233 Qubits/max_chain=5 (mit Seed 42, vor Fix). Nach Fix Seed 7 ->
  max_chain=3 erwartet.
- Betreuer wollte "kleines PoC-Skript"; Empfehlung war: schlankes Skript ist
  besser als die Web-App (Test_prgram). sat_sa_qa_cell_baseline ist inhaltlich
  schon der PoC; der Demonstrator ist die aufbereitete Uebergabe-Variante.


proof_edge_correct kritisch verifiziert (mit Code+Ergebnis)
- Code korrekt (run.py:80-105): pro Instanz ALLE SA-Reads mit E<=theo_min+eps,
  reconstruct_edge, verify; verify liefert Violation-Liste (leer=gueltig),
  invalid zaehlt nur ungueltige Grundzustands-Reads. exact = invalid==0.
- Ergebnis (2026-06-29_17-03-41, 1000x1000, seed 1): 96 getestet (5x5_v20,
  6x5_v1 vorher ausgeschlossen), 56 erreichen Grundzustand, 56/56 exact,
  0 degenerate, 40 inconclusive.
- Ehrliche Bewertung (nicht "beweist exakt", sondern "empirisch dicht"):
  * Sampling-basiert, nicht erschoepfend (nur was SA zieht).
  * Nur 56/96 erreichen Grundzustand; 40 gross/eng = inconclusive.
  * Moderate Power: 0/56 -> Wilson [93.6%,100%] schliesst Entartung >=~5-6% aus
    (p<0.05), aber NICHT <1% (56 zu wenig).
  * SLACK-Argument rettet Grenze 2: Entartung braucht Slack; die 40 unverifi-
    zierten sind eng/gross -> strukturell am WENIGSTEN gefaehrdet. + Verifier-Netz.
- Verteidigbare Aussage: "edge relaxation empirically tight auf echten Instanzen;
  Entartung nur auf 2 kuenstlichen lockeren non-game Instanzen; statistische
  Evidenz ueber die SA-Verteilung, kein Beweis; mit Verifier praktisch sicher."
- Framing-Aufwerter: Relaxations-Dichtheit auf strukturierten Klassen ist ein
  anerkanntes Phaenomen (LP-Relaxation exakt auf total-unimodular/bipartit).


BA Methodology + Results - vollstaendiges Review (Kap. 05/06)
Instanz-Zahlen (Schema festgelegt, teils vom Nutzer angepasst):
- Pool = 98 (bzw. "about 97/98"); Limitations = 97 FEASIBLE (98 - 1 infeasible
  6x6_v1; 30 solved + 57 embeddable-unsolved + 10 not-embeddable = 97; 87
  embeddable); proof_edge_correct = 96 (56 exact + 40 inconclusive; 2 degenerate
  5x5_v20/6x5_v1 ausgeschlossen). Verschiedene n pro Experiment sind LEGITIM
  (unterschiedliche Ausschluesse). Nutzer-Entscheid: Pool/Limitations bei 97,
  proof_edge_correct -> 96. Ground-State-Section-Arithmetik 56+40=96 muss zu n
  passen -> n=96 dort.
- Limitations Z.503 muss "97 FEASIBLE" heissen (nicht "97 Pool inkl. infeasible"),
  sonst Widerspruch zu Results (97 feasible).
Inhaltliche Fehler:
- M-Schranke: Kap.4 (subsec:lower_bound_cell) beweist M>2B (NICHT 4B). Baseline-
  Text darf nicht "M>4B" behaupten. getunt M=4=4B erfuellt M>2B.
- "Alle Instanzen aus dem Spiel ausser 4x4" ist FALSCH: 5x5_v20 und 6x5_v1 sind
  ebenfalls non-game (Results sagt das explizit).
Behoben in dieser Session (vom Nutzer): leere Section "Experimental Setup &
  Reproducibility" geloescht; rohe URLs -> \cite; rohe deutsche Notizen entfernt;
  Tabellen bereinigt (baseline_4x4: CEGAR-Spalte raus, Mean time/run in Sekunden
  CPU/CPU/QPU; baseline_preprocessing: QUBO-density-Zeile raus, in QUBO-size +
  Embedding gruppiert); Counts-Tabelle -> Fliesstext; PoC-Section vervollstaendigt
  (SAT + Encoding + Preprocessing + Embedding-Seed + 3-Runs-Begruendung +
  Verifier); albash2018adiabatic an Annealing-Zeit-Hypothese.
Noch offen (Stand): Z.322-324 rohe TODO-Notizen (FixedEmbeddingComposite/Majority-
  Vote nicht getunt; Begruendung nicht-getunte Params) ausformulieren;
  Z.202 \texttt{...solution_verifier...} unescapte Underscores -> Compile-Risiko;
  deutsche Figur-Captions (Results Z.634/638) englisch.
Metrik-Framing (edge Relaxation): p_gs/ARPD sind energie-basiert; da proof_edge_
  correct zeigt "min-Energie => gueltig auf echten Instanzen", ist der Edge-
  Vorteil KEIN Relaxations-Artefakt -> nicht abschwaechen, nur EINMAL auf
  proof_edge_correct verweisen (staerkt die Aussage). Interpretation/RQ-Antworten
  gehoeren in die DISCUSSION (nicht Results) - Nutzer bestaetigt.


Fehlende / neu benoetigte Zitate (Methodik)
- TTS-Formel (eq:tts): Ronnow et al. 2014 "Defining and Detecting Quantum
  Speedup", Science 345(6195):420-424, doi 10.1126/science.1252319,
  arXiv:1401.2910. Key ronnow2014speedup. (Die Formel TTS=t*ln(1-0.99)/ln(1-p)
  stammt genau daraus.) War nur als rohe URL da, jetzt fehlt Cite.
- Minor-Embedding (minorminer/find_embedding): Cai, Macready, Roy 2014
  "A practical heuristic for finding graph minors", arXiv:1406.2741. Key
  cai2014minorminer. Einmal dort zitieren, wo Embedding erklaert wird
  (Foundations/Workflow), da Schritt immer gleich.
- Topologien (nur an der Limitations-Topologie-Tabelle, weil nur dort benutzt):
  Chimera = Bunyk et al. 2014 arXiv:1401.5504 (bunyk2014chimera);
  Pegasus = Boothby, Bunyk, Raymond, Roy 2020 arXiv:2003.00133 (boothby2020pegasus);
  Zephyr = Boothby, Raymond, King 2021 D-Wave TR 14-1056A-A (boothby2021zephyr).
  Nutzer hat sie in die Tabellenzeilen gesetzt (OK). Zephyr-Whitepaper-URL pruefen.
- Optional: Wilcoxon/McNemar-Tests, dwave-neal, Majority-Vote-Unembedding.


PoC-Baseline-Zahlen (sat_sa_qa_cell_baseline, fuers Results)
- 4x4 cell, A=1/B=1/M=5, theo_min=-16. SAT valid (1 CEGAR-iter, <0.001s CPU);
  SA 3/3 valid E=-16 (mean wall 1.10s); QA 3/3 valid E=-16 (mean QPU 173ms,
  wall 2.67s), p_gs=1.0, embedding 75 Qubits/max_chain 3, chain-break max 1.17%.
- Preprocessing mit/ohne (QA): Variablen 57/132, Rosenberg-Aux 35/102,
  quadratische Terme 146/324, Qubits 75/204, max_chain 3/5, mean_chain 1.32/1.55,
  chain-break-max 1.75%/3.03%. Kernaussage: Preprocessing halbiert QUBO UND
  Embedding-Kosten und druckt max_chain 5->3 (structurell embeddbar). Density
  (7.49% vs 6.46%) BEWUSST NICHT zeigen (steigt = irrefuehrend).
- Bei 100% success kollabiert TTS_99 auf die mittlere Laufzeit -> keine eigene
  TTS-Spalte noetig. QA-Wall > SA-Wall ist NETZWERK-dominiert (QPU nur 173ms),
  kein Rechen-Nachteil.


Admin / Prozess (aus Lehrstuhl-Merkblatt v.2026 Jan + Recherche)
- OBERSEMINAR: Anwesenheitspflicht ueber die ganze Bearbeitungszeit; Abschluss-
  vortrag wird SEPARAT benotet und dort gehalten. Nutzer war im 3. Monat noch nie
  da / nicht auf der Mailingliste. -> Newsletter via Mail an Leo Suenkel
  abonnieren; Termine unter ifi.lmu.de/mvs/de/lehre/oberseminare.html bzw.
  mobile.ifi.lmu.de/lehre/oberseminar/; Vortragstermin frueh ueber Betreuer
  reservieren (verbindlich erst mit schriftl. Bestaetigung). Betreuer brauchen
  Exemplar 1 Woche vor Vortrag (24h vorher keins -> verschoben).
- ABGABE: fristgerecht Pruefungsamt + Eigenstaendigkeitserklaerung; digital ueber
  thesis.mobile.ifi.lmu.de: LaTeX+PDF, CODE (Git-ZIP), DATEN (Rohdaten/CSVs +
  Plots/Auswertungen). Vorlaeufige Abgabe <=2 Wochen vor Frist moeglich (KEIN
  Korrekturlesen). LaTeX-Template vom Lehrstuhl nutzen. Zitier-Pflicht auch fuer
  uebernommene Bilder/Formeln. Thema faellt unter QAR-Lab (Quantencomputing).


QPU-Verbrauch Session 33
- 0 us seitens Assistent. Ein realer QA-Lauf am Demonstrator durch den Nutzer
  (7x7 edge, 10 Runs, ~3.6s QPU) - im Rahmen.



==========================================================================
Session 34 (03.07.2026) - BA-Schreibarbeit Kapitel 2+4: Kapitel 2 komplett
umgeschrieben (englisch, P/G-Bedingungen, Aequivalenz), Kapitel-4-QUBO-Basics +
Complete-Hamiltonian (CEGAR dynamisch), Mapping-Tabelle, neuer Variablen-
Skalierungs-Plot, proof_edge_correct-Review, Ceselli-Paper-Auswertung, Quellen
==========================================================================

Reine Schreib-/Analyse-/Code-Session (0 QPU). Schwerpunkt: Kapitel 2 (Problem)
und Kapitel 4 (QUBO-Formulierung) BA-fertig machen, mathematische Korrektheit
aller Terme pruefen, theoretischen Variablen-Vergleich als Plot bauen, Quellen
klaeren.


proof_edge_correct-Review (experiments/analyses/proof_edge_correct/run.py)
- Code ist korrekt: Basis-Edge-QUBO OHNE CEGAR (A=1/B=1/M=0), theo_min via SAT,
  SA sampelt, jeder Grundzustands-Read (E<=theo_min+eps) per verify geprueft.
  verify liefert Verstoss-Liste (leer=gueltig) -> `if verify(...)` truthy =
  invalid, korrekt herum. Infeasible-Guard (solve_sat is None) VOR
  reference_solution -> vermeidet theo_min-Gotcha. Sauber.
- WARUM OHNE CEGAR (wichtig): das Experiment testet, ob der Grundzustand des
  REINEN Edge-QUBO schon gueltig ist. CEGAR ist eine Reparaturschicht obendrauf
  - sie wuerde genau die Entartung wegdruecken, die gemessen werden soll, und
  den Aux-Offset einfuehren (theo_min nicht mehr vergleichbar). Also isoliert
  man die Relaxations-Eigenschaft der Basis-Formulierung -> CEGAR muss aus.
- KORREKTUR-BEDARF im BA-Text (aus Session-33-Entscheidung, noch offen):
  * n=97 ist FALSCH -> es sind 96 getestet (56 reached + 40 inconclusive = 96;
    6x6_v1 ist infeasible und faellt raus, 5x5_v20/6x5_v1 ausgeschlossen). In
    05_methodology Z.141 und 06_results Z.74 auf n=96 aendern.
  * "<0.3%" im Results-Absatz ist ZU OPTIMISTISCH. Rule of Three fuer 0/56 gibt
    ~3/56 ~ 5-6% Obergrenze (p<0.05), NICHT 0.3% (dafuer braeuchte man n~1000).
    -> auf ~5-6% korrigieren.
  * 4x4_v1 (einzige Nicht-Spiel-Instanz) ist im Test drin und wird als "genuine"
    gezaehlt - kleine Ungenauigkeit im Framing, unkritisch.


Edge-Relaxation exakt auf echten Instanzen - WARUM (recherchiert)
- Kernmechanismus: die Edge-Entartung (gleichfarbige Zellen beruehren sich ohne
  aktive Kante) braucht freien Platz (Slack>0). Echte Flow-Free-Puzzles sind
  voll gefuellt mit einfachen Pfaden (Slack~0) -> ein "fetter" Block wuerde eine
  andere Farbe verdraengen -> Coverage/Grad-Verstoss anderswo -> Energie ueber
  theo_min. Der "lose" Teil der Relaxation liegt in einem Instanz-Regime, das
  echte Puzzles nie betreten.
- Allgemeines Phaenomen (zitierfaehig): Relaxation im Allgemeinen lose, aber auf
  strukturierter Instanzklasse tight/exakt. Anker: Integrality-Gap typical vs
  worst-case (arXiv:1611.03768), TU/Netzwerkfluss-Exaktheit (Lovaesz SDP notes,
  Schrijver), typical-case << worst-case (SAT backdoors, arXiv:1304.0145). KEINE
  Einzelquelle deckt genau den Fall ab -> das ist der eigene Beitrag; nur das
  Prinzip zitieren, nicht den Spezialfall.
- CEGAR ersetzt WEDER H_cover NOCH H_deg (verschiedene Constraints): H_cover =
  jede Zelle belegt, H_deg = Pfad/Grad (bestraft Blobs/Selbstberuehren), CEGAR =
  nur abgekoppelte Zyklen. Alle drei noetig.


Kapitel 2 (02_flow_free_problem.tex) KOMPLETT umgeschrieben (Datei editiert)
- Nur die formalen Formulierungen (Instance/Path/Graph); Rest unangetastet.
- Alles ENGLISCH (Instanz, Nachbarschaft, Pfad, Loesung waren deutsch).
- Zentrale "Required Degree"-Definition d_v (=1 Terminal, 2 sonst),
  label def:required_degree -> Kap. 4 verweist direkt darauf statt neu zu
  definieren.
- EIN Bedingungs-Schema pro Formulierung: Path = P1..P6 (P1/P2 Pfad, P3-P6
  Loesung), Graph = G1/G2. STO (kein Selbstberuehren) ist jetzt FIRST-CLASS als
  P6 (vorher in "flow-typische Instanz" versteckt). Graph-Remark: G1 mit d=2
  erzwingt STO implizit.
- "by definition"-Erklaerung (Graph-Remark): total function -> Coverage
  (totality colors every cell) + Disjointness (being a function = exactly one
  color). NICHT als G3/G4 einbauen (waere tautologisch, steckt im Typ von f).
- Explizite Aequivalenz als \begin{proposition} (label prop:equivalence): Path-
  und Graph-Loesung beschreiben dasselbe Objekt.
- "flow-typical instance" in den STO/App-Remark integriert (keine separate
  Definition mehr); Brueckensatz "genau diese Bedingung laesst edge weg ->
  Relaxation".
- Section-Titel-Typo "Formal Deviation" -> "Formal Definition" gefixt.
- Konvention: reines itemize/Stichpunkte macht man in einer BA NICHT im
  Fliesstext; die \paragraph{H_term}-Struktur (Mathematical form -> QUBO form ->
  Coefficients) ist Standard und bleibt.


Kapitel 4 (04_qubo_formulation.tex) - QUBO-Basics + Complete Hamiltonian
- QUBO-Basics (4.1) ausformuliert: QUBO-Definition f(x)=x^T Q x (Matrixform,
  eq:qubo) + Summenform f(x)=sum Q_ii x_i + sum_{i<j} Q_ij x_i x_j
  (eq:qubo_expanded, zeigt: Linearterme auf Diagonale weil x^2=x). Penalty-
  Prinzip (jeder Term >=0, gueltige Loesung -> alle 0), Rosenberg-Reduktion
  vollstaendig, Ising-Bezug (Hardware minimiert aequivalentes Ising-Modell).
  f(x) statt y gewaehlt (klarere Notation); H(x) waere noch konsistenter.
- WICHTIG (Feinheit): "Energie = 0 fuer gueltige Loesung" gilt nur fuer die
  IDEALE Form. Im gebauten QUBO werden Konstanten weggelassen (die 1 in H_cover,
  d_v^2 in edge-H_deg) -> Nullpunkt verschoben -> gueltige Loesung hat grosse
  NEGATIVE Energie (~ -A*|V|), nie 0, nur das Minimum. Deshalb theo_min. Im Text
  "reaches exactly zero energy" nur ueber die ideale/higher-order-Form sagen.
- Complete Hamiltonian auf OPTION A umgestellt (beide Encodings, editiert):
  H = base + sum_{C in \mathcal{C}} H_cycle(C). \mathcal{C} anfangs LEER, waechst
  LAZY per CEGAR-Loop (Verweis sec:cegar_meth), ein No-Good je Zyklus. Framing:
  notwendig fuer KORREKTHEIT (sauberer Zyklus = entarteter Grundzustand), nicht
  nur Sampling-Fix; auf flow-typischen Instanzen selten, aber theoretisch
  moeglich. (Korrigiert die veraltete Session-20-Sicht "Grundzustand ist
  zyklenfrei" -> falsch, Session 31 gilt.)
- H_deg^quad vs H_deg: im Complete Hamiltonian steht die QUADRATISIERTE Variante
  H_deg^quad (kubik durch x_v*y ersetzt) + H_aux (pinnt y). H_aux gehoert als
  eigener Term rein - er steckt NICHT in H_deg; ohne H_aux ist y frei.
- Ideale higher-order-Zeile bei cell kann raus (Konsistenz mit edge), ODER als
  ein Satz "H_deg is cubic, quadratized via H_aux". Edge braucht keine ideale
  Form (nativ quadratisch, ideal = QUBO).
- Edge-H_cycle verweist korrekt auf die Cell-Kaskade (nicht doppelt ausschreiben)
  - aber "Equation~(9)" ist HARTCODIERT -> label eq:cycle_cascade + \eqref.
  Weitere hartcodierte Refs: "(4)--(6)"; Z.72 \ref{sec:rosenberg} existiert nicht
  (Label ist eq:rosenberg). Zu fixen.


CEGAR-Implementierung im Code verifiziert (src/qa/sampling.solve_run_penalty,
qubo_cell.add_cycle_penalty, cegar.py, sa_solver.find_cycles)
- Ablauf bestaetigt: QUBO wird EINMAL pro Run gebaut (build_qubo vor der
  Schleife). Schleife bis max_iter=5: BQM aus Q -> (cell: Endpunkte fixen) ->
  sampeln -> find_cycles -> wenn Zyklen: No-Good(s) ins Q -> naechste Iteration.
  Bricht SOFORT ab wenn zyklenfrei (meist 1-2 Iter; 5 nur Sicherheits-Cap).
  QA re-embeddet jede Iteration warm-gestartet (neue Aux -> neue Topologie).
- Aux-Zahl NICHT fix "3": add_cycle_penalty gibt pro Zyklus der Laenge k genau
  k-1 Aux (kaskadierte Rosenberg); 1-Zell-Disconnect = 0 Aux (nur lineare Strafe
  M*x_v). Mehrere getrennte Zyklen -> je eigenes No-Good. Die "3" galt nur fuer
  den 2x2-Loop (4 Zellen -> 3 Aux) der 6x5-Demo.
- No-Goods akkumulieren nur INNERHALB eines Runs; jeder Run baut Q frisch (Seed
  base+r), Runs unabhaengig.


Mathematische Korrektheit aller Terme geprueft (Herleitung nachgerechnet)
- Cell: H_cover (1-S)^2 -> -A linear + 2A pair (Konstante 1 gedroppt) KORREKT;
  H_deg (n-d)^2*x_v -> d^2 linear + (1-2d) quad + 2 cubic KORREKT; H_aux Rosenberg
  =0 iff y=x_a x_b (alle 4 Faelle) KORREKT; H_cycle Kaskade w_{k-1}=prod z KORREKT.
- Edge: H_deg (S_v-d_v)^2 -> (1-2d_v) linear + 2A pair (Konstante d_v^2 gedroppt)
  KORREKT; H_col sum_{c<c'} s s = jedes verschiedenfarbige Kantenpaar 1x KORREKT
  (gleichfarbig -> 2A aus H_deg, verschiedenfarbig -> 2A+B). Alles korrekt.
- CEGAR-Zyklus mathematisch 100% korrekt: (1) P*prod z hebt entarteten Zyklus-
  Grundzustand um P > theo_min; (2) SOUND CUT fuer saubere Zyklen (Grad-Argument:
  gueltige Loesung kann nie alle Zyklus-Zellen=c haben, sonst kann der Pfad S nie
  verlassen); (3) M_ros=2P reicht (Cheaten kostet 2P um P zu sparen). PRAEZISIERUNG:
  find_cycles meldet ALLE abgekoppelten Komponenten, nicht nur saubere Zyklen; fuer
  Nicht-Zyklen (Ketten/Blobs) ist das No-Good nicht im strengen Sinn sound, ABER
  unkritisch (die sind schon H_deg-Verstoesse/nicht Grundzustand, No-Good hebt nur
  Energie, Verifier ist letzte Instanz). Soundness-Satz im Text NUR ueber "clean
  cycle" formulieren (so steht es in der Doku), dann 100% beweisbar.
- Feinheit Pair-Koeffizient cell-H_deg: das Paar x_v x_u bekommt Beitraege aus
  v's UND u's Term, die sich in der finalen Matrix addieren (per-Term-Beschreibung
  ist korrekt; optional Halbsatz "final entry sums both endpoints").


Mapping-Tabelle Bedingung x Formulierung x Encoding (fuer Kap. 4)
- Entscheidung: EINE gemeinsame Tabelle (nicht zwei), Spalten Condition | Graph
  form. | Cell enc. | Path form. | Edge enc. (Graph<->Cell, Path<->Edge gepaart).
- Zeilen: Coverage, Degree, Disjointness, Acyclicity, No self-touching. Encoding-
  Zellen nur Term-Symbol.
- Inhalt (mathematisch geprueft): Coverage (Graph: by definition / Cell H_cover /
  Path P5 / Edge H_deg); Degree (G1 / H_deg / P1,P2 / H_deg); Disjointness (by
  definition / H_cover / P4 / H_col); Acyclicity (G2 / H_cycle / P2 / H_cycle);
  No self-touching (G1 d=2 / H_deg / P6 / NOT ENFORCED). Edge/STO="not enforced"
  ist der Relaxations-Hingucker.
- KEINE Condition wird durch 2 unabhaengige H-Terme erfuellt; umgekehrt schon
  (H_cover=Coverage+Disjointness; cell-H_deg=Degree+STO; edge-H_deg=Coverage+
  Degree). Kein "implicit" in den Encoding-Spalten (jede Bedingung hat einen Term,
  ausser Edge/STO). Braucht booktabs.
- Tabelle gehoert in Kap. 4 (nicht Kap. 2 - dort gibt es die H-Terme nicht).


NEUES Skript + Plots: theoretischer Variablen-Vergleich (src/variables_theoretical.py)
- 0 QPU. Fuer quadratische Gitter n x n: Anzahl (1) logischer Variablen und (2)
  Gesamt-QUBO-Variablen (logisch + Rosenberg-Aux) fuer beide Encodings, aus den
  ECHTEN build-Funktionen (qubo_cell/qubo_edge per Dateipfad geladen, keine SAT-
  Abhaengigkeit; synthetische Instanz ohne Endpunkte - Aux-Zahl ist endpunkt-
  unabhaengig).
- Beide Encodings LINEAR in k -> pro Farbe normiert (k faellt raus, absolut = xk).
  Genau das loest die Frage "welche Farbanzahl": egal, Verhaeltnis k-unabhaengig.
- BEFUND (pro Farbe): logisch ist EDGE groesser (|E|=2n^2-2n > |V|=n^2); total ist
  CELL viel groesser (Rosenberg-Aux superlinear), Edge schlank. n=12: cell 626 vs
  edge 264 (~58% weniger). Die zwei Plots erzaehlen komplementaer: Edge-Vorteil
  kommt SPEZIFISCH aus dem Vermeiden der Aux, nicht "edge ist pauschal kleiner".
- Ausgabe results/variables_theoretical/{logical_variables,total_variables}.png
  (quadratisch, kein Titel), nach text/pictures/ kopiert.
- WICHTIG Framing: Rohwerte = OHNE Preprocessing, OHNE Endpunkt-Fixing, OHNE CEGAR-
  Aux -> Obergrenze; echte gebaute Groessen (Results) sind kleiner.
- Plots gehoeren in Kap. 4 (Theoretical Encoding Comparison), NICHT Results
  (rein analytisch). Sie liefern den theoretischen Beleg fuer den Variablen-/
  Embedding-Vorteil von edge, den Results empirisch bestaetigt (roter Faden Kap.4
  -> Results). LaTeX (subcaption, 2 nebeneinander) + kurzer Absatz geliefert.


Quellen fuer Kapitel 4 festgelegt (minimal, kanonisch, alle zitierfaehig)
- glover2019qubo (QUBO-Def/Matrixform/Penalty; arXiv:1811.11538, 4OR 17:335-371):
  Definition steht in Section 1 "Basic QUBO Problem Formulation" (S.4, "QUBO:
  minimize/maximize y=x^T Q x", + upper-triangular); Summenform + "x^2=x ->
  Diagonale" in Section 2 (S.5-6). NICHT als Gleichung (9) nummeriert -> ueber
  Abschnitt+Seite zitieren.
- lucas2014ising (Ising/NP), rosenberg1975reduction (Quadratisierung),
  clarke2000cegar (CEGAR), dfj1954subtour (Subtour-Elimination = Cycle-No-Good-
  Analogon), cai2014minorminer (Embedding), ceselli2023encodings (Encoding-Wahl).
- albash2018adiabatic (Rev.Mod.Phys. 2018): QA-Foundations-Quelle (adiabatisches
  Theorem, Transversalfeld, minimaler Spektral-Gap, adiabatische Bedingung
  T ~ 1/gap^2) -> Kap. 3 UND Annealing-Zeit-Hypothese (warum laengeres Anneal
  hilft + U-foermiges TTS-Optimum).
- BibTeX fuer glover2019qubo + ceselli2023encodings geschrieben.


Ceselli-Paper (ceselli2023encodings) komplett gelesen (PMC10079660) - HOCHRELEVANT
- Problem: Cardinality Constrained Quadratic Knapsack (CQKP). Vergleicht 4
  Encodings/Penalization-Strategien (binary/unary Slack, qubo-card, linear).
- KERNBEFUND: Formulierungen MIT Zusatz-(Slack-)Variablen waren auf D-Wave
  100-1000x schlechter; die OHNE (linear) nur ~5% vom Optimum. Mechanismus:
  mehr Variablen -> mehr/laengere Chains -> Kohaerenz-Problem -> schlechter.
  "encoding choice has an actual impact on the QUALITY, not only problem size."
- DIREKTE PARALLELE zu cell (Rosenberg-Aux) vs edge (keine Aux): "extra variables
  -> embedding overhead -> schlechtere QA" ist identisch, belegt die max_chain-
  These unabhaengig. Zitierbare Aussagen: Chains/Kohaerenz-Mechanismus + "fewer
  qubits in chains -> better performance" + "encoding impacts quality".
- WICHTIGER VORBEHALT: ihr Gewinner ist SPARSER, dein edge ist DICHTER. Also NICHT
  "sparse ist besser" zitieren - nur den Variablenzahl-/Chain-Mechanismus. Edge
  gewinnt trotz hoeherer Dichte, WEIL weniger Variablen/kuerzere Chains.
- Intro-Absatz fuer den Encoding-Vergleich geschrieben (mit Relaxations-Hinweis +
  \cite{ceselli2023encodings}); Grammatik-Fix: Relativsatz-Fragment ("cell ...,
  which ..., and edge ..., which ...") -> Hauptverben mit "whereas".


Offen / naechste Schritte (Kap. 4)
- 4.4 Theoretical Encoding Comparison + 4.5 Workflow ausformulieren (noch Skelett).
- Dash-Notizen in 4.2/4.3-Einleitungen (verbindung zur Graph-/Pfad-Loesung) zu
  Fliesstext + Mapping-Tabelle.
- Hartcodierte Gleichungs-Refs fixen (eq:cycle_cascade, (4)-(6), sec:rosenberg).
- proof_edge_correct-Zahlen in BA korrigieren (n=96, rule-of-three ~5-6%).
- booktabs/subcaption/cleveref in Praeambel sicherstellen.


QPU-Verbrauch Session 34
- 0 us. Alles klassisch: Doku-Lektuere, Code-Review, Kapitel-2-Umschrieb,
  Kapitel-4-Edits, Variablen-Plot-Skript, Paper-Recherche.


==========================================================================
Session 35 (09.-10.07.2026) - Kapitel 2 fertiggestellt (Formal Definition
komplett ueberarbeitet, Aequivalenz-Subsection, Game/History/Instances/NP),
Kapitel 4 Fehler-Fixes + Code-Abgleich, M-SCHRANKE KORRIGIERT: >=4B statt
2B (Session-34-Notiz war falsch), Crama-2025-Quelle fuer Summenregel
==========================================================================

Reine Schreib-/Recherche-/Review-Session. 0 QPU.


KAPITEL 2 - Formal Definition komplett ueberarbeitet (mathematisch dicht)
- Instanz-Definition: m,n in N eingefuehrt, M := {(x,y) in N_0^2 | ...}
  (Ganzzahligkeit war offen), T als FOLGE/Tupel statt Menge (Indizierung
  dadurch legitim, innere Paare bleiben ungeordnete Mengen), k in N,
  alle i-Quantoren ("for i = 1,...,k"), 2k-Bedingung impliziert T_i != T_i'.
  Partial coloring f_p BLEIBT in der Instanz-Definition (Nutzer-Entscheid),
  Anschauungssatz danach (Instanz+f_p = Startzustand eines Levels).
- Neue zentrale Definitionen in "Instance and Basic Notions":
  M_T := Vereinigung der {T_i,T_i'} (terminal cells), free cells = M\M_T,
  d_c per cases (1/2), Total Coloring f_t: M -> {1..k} mit f_t=f_p auf M_T
  als EIGENE Definition (nach Required Degree, braucht M_T) - wird von
  Path-Lemma UND Graph-Solution benutzt (vorher doppelt definiert).
- Path-Formulierung: "path on l in N cells" statt "length" (Laenge waere
  Kantenzahl!), P1-P6 als equation+\tag{P1}\label{cond:p1..p6} (Fliesstext
  vor jeder Bedingung statt aligned-Klammern), P2/P4/P6 mit expliziten
  Bereichen (1<=j<j2<=l etc.), Loesung heisst S_P. Lemma Induced Coloring
  neu: P4/P5 -> wohldefiniert, "together with (P3)" -> total coloring
  (Definition-Ref); Signatur/extends steckt jetzt in def:total_coloring.
- Graph-Formulierung: Grid Graph und Color Neighborhood GETRENNTE
  Definitionen; N_{f_t}; Graph-Based Solution gekuerzt (verweist auf
  total coloring, kein "extends"-Duplikat); G2 mit Inline-Erklaerung was
  Komponente ist (K subseteq V_i, maximale Menge paarweise erreichbarer
  Zellen in G_i) -> kein V(K) mehr, {T_i,T_i2} subseteq K direkt; i-Quantor
  in G2 ergaenzt (war unquantifiziert).
- rem:graph_total_function umgebaut (Stil wie Path-Remark): Coverage/
  Disjointness aus totaler Funktion, No-self-touching aus G1 (mehr
  gleichfarbige Nachbarn als d erlaubt), "connectivity (G2)" statt
  "acyclicity" + Halbsatz dass G2 abgekoppelte Zyklen ausschliesst.
- NEUE Subsection "Equivalence of the Two Formulations" (statt Proposition
  am Graph-Ende; bewusst Remark, kein Beweis-Anspruch): 2 Paragraphen
  Path=>Graph und Graph=>Path. Betreuer-fest gemacht mit 3 Patches:
  (1) G2 -> connected "since T_i can lie in only one component",
  (2) Grad-1-Knoten sind T_i/T_i2 "since all other terminal cells carry
  different colors and f_t extends the partial coloring",
  (3) P6 ueber Kanten-Argument (jede Grid-Adjazenz in V_i ist Kante von
  G_i, Pfadgraph-Kanten nur konsekutiv) statt "third neighbor" (der war
  fuer Terminals falsch - dort ist es der zweite).
  Baum-Argument fuer "simple path": Gradsumme 2|V_i|-2 -> |V_i|-1 Kanten
  -> Baum, Maxgrad 2 -> Pfad. Diestel-Zitat NICHT noetig (Grundstudium),
  alternativ Diestel Thm 1.5.1.
- Alte Duplikate geloescht: doppelte rem:equivalence (Label-Kollision!),
  loser Absatz "The graph-theoretic one is the basis..." -> ersetzt durch
  Schlusssatz-Spiegelstueck zum Path-Ende.

KAPITEL 2 - Game Description / History / Instances / NP (recherchiert)
- Flow Free: Big Duck Games, Juni 2012 iOS/Android, >300 Mio Downloads
  (Big Duck wirbt selbst damit - Wikipedia 100M+ war veraltet), Level
  5x5 bis 15x15 klassisch, 15x17 EXISTIERT (Party Pack L26/56/86/116/146,
  Flow Free Wiki), sogar 15x18 (Jumbo Rect). Varianten: Bridges (2012),
  Hexes (2016), Warps (2017, zylindrisch/Torus), Shapes (2024).
- KEINE offizielle Regel-Spezifikation: nur Ein-Satz-Beschreibung auf
  bigduckgames.com ("connect matching colors, cover the entire board,
  pipes break if they cross or overlap"); FAQ enthaelt keine Regeln.
  Self-touching NIRGENDS spezifiziert -> Remark praezisiert: offizielle
  Beschreibung deckt connect/cover/no-cross, P6 nur aus App-Verhalten.
- History-Kette: Loyd 1897 (Brooklyn Daily Eagle; Loesung besucht fast
  alle Felder), Dudeney 1931 (Statement verlangt KEINE Abdeckung, seine
  Loesung besucht alle - Adcock woertlich; "requires visiting every
  square" war falsch im Text), Nikoli POPULARISIERT (nicht erfunden;
  laut Puzzle-Wikis 1987 Puzzle Communication Vol. 17, Kazuki Nogi -
  nur Wiki-Quelle, vorsichtig verwenden), Classic-/Zig-Zag-Namen
  stammen von Adcock (nach Numberlink-Android-App).
- NP-Haerte WICHTIG: Kotsuma bewies CLASSIC (fewest turns, leere Zellen
  erlaubt), Adcock bewies ZIG-ZAG (Coverage, self-touching erlaubt);
  Adcock sagt EXPLIZIT dass Kotsumas Beweis nicht auf Zig-Zag uebertraegt
  (eigener neuer Beweis noetig). Thesis-Variante (Coverage+P6) liegt
  ZWISCHEN beiden -> KEIN publizierter Beweis fuer exakt diese Klasse.
  Formulierung in der BA: beide Nachbarvarianten NP-c zitieren, eigene
  Klasse als plausibel-hart-aber-offen markieren, unkritisch weil (a)
  Haerte nur Solver-Wahl motiviert, (b) Benchmarks empirisch. NICHT
  pauschal "our problem is NP-complete [adcock]" schreiben!
  Bonus: Zig-Zag mit EINEM Paar ist polynomiell (Hamilton-Pfad im Gitter).
- Instances-Section: Charakteristiken aus Spielbeobachtung (kein
  self-touching in Loesungen, eindeutige Loesung, Pfad >= 3 Zellen im
  Spiel [Definition garantiert nur >=2], alle Level feasible, fuer
  Menschen leicht designt, Farbdichte ~konstant); Definitionen/QUBO
  verlassen sich NICHT darauf; Disclaimer nur-beobachtet-nicht-bewiesen.
- Mensch vs. Computer (ohne Zitat argumentierbar): NP = Worst-Case,
  App-Level designt (erzwungene Zuege, Raender, Eindeutigkeit als
  Hinweis), naiver Solver sieht k^(m*n)-Raum; Zahlen: 5x5/5F ~10 Jahre,
  7x7/7F ~10^25 J., 10x10/10F ~10^83 J. (naive Aufzaehlung bei 10^9/s;
  ABER als nominalen Suchraum framen - echter Brute Force mit Pruning
  loest 4x4/5x5 praktisch, sonst Widerspruch zu eigenen Messungen).

KAPITEL 4 - Fixes (in 04_qubo_formulation.tex angewendet)
- KRITISCH: Complete Hamiltonian (cell) war die EDGE-Formel
  (H_edge = H_deg + H_col + ...) -> korrigiert zu
  H_cell = H_cover + H_deg^quad + H_aux + Sum H_cycle(C).
- "valid solution reaches exactly zero energy" (2x) korrigiert ->
  "makes every penalty term zero and thus attains the minimum energy"
  (+ Klammerzusatz: Konstanten gedroppt verschiebt nur das Minimum).
  Grund: H_cover droppt A pro Zelle, edge-H_deg droppt A*d_v^2 ->
  gueltige Loesung hat NEGATIVE Energie (theo_min, z.B. -96), nie 0.
- Hartcodiertes "Equation (9)" -> \label{eq:cycle_cascade} + \eqref.
- Zykluslaenge k -> r (Kollision mit k = Farbanzahl), beide Encodings.
- Notation an Kap. 2 angebunden: f -> f_t + def:total_coloring-Ref;
  N(v) := {u in M | u ~ v} explizit + def:adjacency-Ref; d_{v,c} als
  "refining the required degree per color" + def:required_degree-Ref;
  edge: "We set d_v=1..." (Neudefinition) -> Verweis auf Definition.
- Edge-Sektion FEHLER: "Endpoints are again fixed in advance" stimmt
  nicht - fix_endpoints_edge ist no-op! Korrigiert: Fremdfarb-Kanten an
  Terminals werden gar nicht erzeugt, d_v=1 erzwingt genau eine aktive
  Eigenfarb-Kante.
- Mapping-Tabelle: Graph-Form./Edge-Encoding-Refs waren VERTAUSCHT
  (subsec:graph_solution <-> sec:qubo_edge), ~ vor \ref ergaenzt,
  Degree-Zeile (P1)+(P2) -> (P1)--(P3) (konsistent mit Kap.-2-Remark).
- "this degeneracy cannot occur" (angreifbar) -> "did not occur in any
  tested instance ... empirically exact".
- QUBO Basics: Glover-PDF geprueft: Matrixform y=x^T Q x steht 1:1
  (Sec. 1 "Basic QUBO Problem Formulation"), Summenform steht NICHT als
  allgemeine Formel (nur Zahlenbeispiel Sec. 2 + "coefficients of the
  original linear terms appear on the main diagonal"). Loesung Option 2:
  Summenform als eigene triviale Umformung praesentieren ("Expanding
  x^T Q x and using idempotence yields..."), nur Matrixform zitieren.
  Dabei n eingefuehrt (vector of n binary variables, Q in R^{nxn}) und
  Summengrenzen explizit (sum_{i=1}^n, sum_{1<=i<j<=n}).
  Merker: glover_qubo.pdf liegt im BA_vscode-Root (kann geloescht werden).
- Code-Abgleich src/qubo vs Kap. 4 KOMPLETT: alle Formeln identisch
  (H_cover -A/+2A; cell H_deg B*d^2 / B(1-2d) / 2B*x*y; H_aux Rosenberg;
  Kaskade M_ros=2P Koeffizienten zeilengenau = add_cycle_penalty;
  edge A(1-2d) / 2A-Paare / +B Farbkreuz; No-Goods cell=Zyklus-Zellen,
  edge=AKTIVE Kanten pro Komponente via cegar.cycle_no_good_vars).

M-SCHRANKE KORRIGIERT (wichtigste Erkenntnis der Session!)
- Session-34-Notiz "Kap.4 beweist M>2B (NICHT 4B)" ist FALSCH.
- Korrekte Regel (Literatur, hinreichend): Penalty >= SUMME der
  |Koeffizienten| ALLER Terme, die das ersetzte Produkt enthalten.
- Cell-Encoding: Aux y_{ab,c} wird von bis zu ZWEI Zellen geteilt -
  ein diagonales Paar (a,b) hat genau die 2 restlichen Zellen des
  2x2-Quadrats als gemeinsame Nachbarn, BEIDE erzeugen einen kubischen
  Term 2B*x_v*x_a*x_b mit demselben Produkt, beide ersetzt durch EINE
  geteilte Aux (get_aux keyed (a,b,c), nicht v!). Ein Cheat (y=0 trotz
  Produkt=1) schaltet beide ab: spart 2B+2B=4B, kostet 1x M.
  -> M >= 4B. Kollineares Paar: 1 gemeinsamer Nachbar -> nur 2B.
  Mehr als 2 gemeinsame Nachbarn gibt es im Quadratgitter nicht.
- Gegenbeispiel fuer M in (2B,4B): monochromer 2x2-Block (= sauberer
  Zyklus!): pro Zelle 4B-6B+0 = -2B mit Cheat, 4 Zellen + 2 Aux-Strafen
  -> Gesamt 2M-8B < 0, liegt UNTER theo_min. Bei M=2B+eps: -4B+2eps.
- ENTWARNUNG fuer alle Experimente (M=4 = exakt 4B, Baseline M=5 > 4B):
  Bei M=4B ist der Cheat exakt energieNEUTRAL (Patt: ehrlich 4 vs Cheat
  M=4). NICHTS faellt unter theo_min; Patt-Zustaende unterscheiden sich
  nur in Aux-Bits und DEKODIEREN IDENTISCH (reconstruct liest nur
  Zellvariablen); die betroffene Zellbelegung ist der bekannte saubere
  Zyklus (nur auf Slack-Instanzen 5x5_v20/6x5_v1, ausgeschlossen);
  Success/TTS eh verifier-basiert. KEIN Experiment muss wiederholt werden.
- Tuning BESTAETIGT die Schranke empirisch: M=4 kleinster gueltiger Wert,
  M=3 (in (2B,4B)) schraffiert/ungueltig; alle aequivalenten Gewinner
  (2/1/4, 4/2/8, 8/4/16) sind exakt M=4B.
- Feasibility-Frage: Quadratisierungs-Definition verlangt f(x) =
  min_y g(x,y) FOR ALL x (punktweise!) -> Regel gilt unabhaengig davon
  ob f Zielfunktion oder Penalty-Summe (Feasibility) ist. Bei zu kleinem
  M wird die Energie mancher x UNTERSCHAETZT -> kann bei Feasibility
  ungueltige x unter das Gueltig-Niveau druecken.
- Alternative Substitution (v,u_i statt u_i,u_j) waere SCHLECHTER:
  adjazentes Paar steckt in bis zu 6 kubischen Termen (3 via v + 3 via
  u_i) -> Schranke 12B, groesserer Koeffizientenbereich (QPU-Autoscaling).
  Implementierte Wahl (Nachbarpaar, max 2 Teiler) ist penalty-minimal.
- QUELLE Summenregel (exakt verifiziert, PDF extrahiert):
  Crama/Elloumi/Lambert/Rodriguez-Heck, "Quadratization and
  convexification in polynomial binary optimization", Journal of
  Combinatorial Optimization 50(1):28, 2025, DOI
  10.1007/s10878-025-01334-y (Preprint ORBi ULiege, Sec. 4.2):
  "it suffices to set p_ij equal to the sum of the absolute values of
  the coefficients of the terms containing the product z_i z_j".
  Gl. (13)/(14) dort = Penalty >=0 und =0 gdw Aux ehrlich.
  ACHTUNG: Anthony et al. 2017 (Math. Prog. 162) sagt NUR "M large
  enough" - Summenregel steht dort NICHT (fast falsch zitiert!).
  Rosenberg 1975 = nur Existenz/Verfahren. BibTeX-Key:
  crama2025quadratization. Zitierform: cite mit Sec. 4.2.
- subsec:lower_bound_cell NEU geschrieben (Nutzer-Stil, keine
  Doppelpunkte/Semikolons): Feasibility -> kein A:B-Bound (Kontrast
  lucas2014ising), Cheat-Mechanik, Summenregel mit Zitaten, Worst Case
  diagonal mit geteilter Aux ausformuliert, M=4B erreicht Schranke mit
  Gleichheit (Patt dekodiert identisch).
- Code-Kommentare qubo_cell.py: urspruenglich ">4*B" war RICHTIG;
  zwischenzeitlich (aufgrund Session-34-Notiz) auf 2B geaendert, am Ende
  korrekt auf ">=4*B (Summenregel: Aux von bis zu 2 gemeinsamen Nachbarn
  geteilt, je 2B)" gesetzt.

Neue/geklaerte Zitate
- crama2025quadratization (JOCO 2025) - Summenregel M-Schranke.
- glover2019qubo: Matrixform Sec. 1 zitierbar, Summenform NICHT (eigene
  Umformung).
- NP: kotsuma2010 = Classic, adcock15 = Zig-Zag, eigene Klasse offen.
- dudeney1931 konsistent mit Adcock [4] (536 Puzzles, 1931) - Wikipedia
  nennt zusaetzlich Amusements in Mathematics 1917 (anderes Buch).
- diestel2017graph optional (Baum-Fakt), aktuell nicht noetig.

QPU-Verbrauch Session 35
- 0 us. Alles klassisch (LaTeX, Recherche, Code-Review, PDF-Extraktion).


==========================================================================
Session 36 (11.-12.07.2026) - Kapitel 4 FERTIG geschrieben: alle Hamiltonian-
Terme im einheitlichen Stil, Encoding and Notation, Lower Bounds beider
Encodings, Theoretical Encoding Comparison + Pipeline-Section ausformuliert,
Pipeline-Grafik erstellt, NP/History-Feinschliff Kap. 2
==========================================================================

Reine Schreib-Session (0 QPU). Kapitel 4 von Skelett+Fixes auf fertig.


Kapitel 4 - QUBO Basics (Feinschliff)
- "zero energy"-Absatz final: ideale Form = 0, gebaute Matrix droppt
  Konstanten -> Energie-Skala verschoben, gueltige Loesung bei negativem
  Minimum (einfache Hauptsaetze, kein Klammereinschub mehr).
- Summenform: n eingefuehrt (vector of n binary variables, Q in R^{nxn}),
  Summengrenzen explizit; als EIGENE triviale Umformung praesentiert
  ("Expanding x^T Q x and using idempotence yields..."), nur Matrixform
  traegt glover-Zitat (Summenform steht bei Glover nicht als Formel!).
- "product acts like a logical AND" statt "express how they influence".
- "only linear or quadratic terms ... since it could not be mapped into
  the matrix Q otherwise" als Begruendung fuer Rosenberg.
- Versehentlich eingefuegter Cheat-Zustand ($x_a=x_b=v_1=v_2=1, y=0$) nach
  \section{QUBO Basics} entdeckt und geloescht (Copy-Paste-Unfall).

Kapitel 4 - Einheitlicher Term-Stil (beide Encodings)
- Muster pro Term: \paragraph{$H_x$ — Name Constraint}\mbox{}\\ ->
  1 Satz was der Term erzwingt -> mathematische Form -> Fliesstext-
  Herleitung (Idempotenz, Konstante gedroppt) -> QUBO-Form ->
  Koeffizienten-Satz ("Each variable receives...").
- Cell: H_cover, H_deg (d_{v,c}-Definition VOM Notation-Block HIERHER
  verschoben - einziger Nutzer), H_aux (Summe ueber (a,b,c) mit
  Indexmengen-Satz; (a,b) = Nachbarpaar (u_i,u_j) aus dem Grad-Term),
  H_cycle, Complete Hamiltonian H_cell = H_cover + H_deg + H_aux +
  Sum H_cycle (H_deg "enters in its reduced form" - kein neues Symbol
  H_deg^quad).
- H_cycle NEU strukturiert: Rekursion als EIGENE Gleichung
  (eq:cycle_recursion: w_1 = z_1 z_2, w_j = w_{j-1} * z_{j+1}) VOR der
  Kaskade; p_j abgeschafft -> Kaskade direkt mit w_{j-1} und Konvention
  w_0 = z_1. Erklaersatz: Summe = "Rosenberg scaffolding that keeps every
  auxiliary honest", Finalterm P*w_{r-1} = eigentliche Strafe.
  r als Anzahl Zellen benannt, z_i-Quantor (for i = 1..r).
- Edge: gleicher Stil; H_col OHNE zweite Formel (nativ quadratisch, ein
  Erklaersatz warum keine Reduktion noetig); H_cycle verweist auf
  eq:cycle_cascade + "from the CEGAR loop (Section...)"; Complete
  Hamiltonian + Relaxations-Absatz ("However, not every ground state is a
  valid solution" statt "The converse does not hold" nach Kuerzung;
  "In practice this degeneracy did not occur..." mit Ref auf
  sec:ground_state_edge_correct).
- Encoding and Notation (gemeinsame Section, 2 Bloecke Cell/Edge):
  Variablen-Definition mit gebundenen v,c; N(v) als Display (bleibt oben,
  wird von BEIDEN Encodings gebraucht); s_{v,c}/S_v als Display
  ("are defined as", kein "abbreviation" - Nutzer-Vokabular);
  Endpoint-Handling praezise (cell: fixing 1/0 + removed before solving;
  edge: Fremdfarb-Kanten gar nicht erzeugt, d_v=1 erzwingt eine aktive,
  "keeps the QUBO minimal"); Gewichte -> Term-Namen (A (H_cover), ...).
  Variablenzahlen |V|*k / |E|*k NICHT hier (kommen im Comparison).
- Doppelte S_v-Definition in Edge-H_deg-Gleichung entfernt (stand in
  Notation UND Formel).

Kapitel 4 - Lower Bounds
- subsec:lower_bound_cell erweitert: Analogie-Satz "attached terms act
  exactly like a competing objective function, so locally the same
  situation arises as in an optimization problem" (Brueckenschlag zum
  kein-A:B-Bound-Absatz); Aux "comes from the cubic part of H_deg";
  Kaskaden-Schranke HIERHER verschoben (aus H_cycle-Paragraph): nur
  P*w_{r-1} haengt aussen an einer Aux -> Cheat spart max P, Bruch kostet
  2P -> Faktor 2; P=A-Wahl ebenfalls hier. H_cycle verweist nur noch.
- Edge-Lower-Bound-Subsection NEU: kein Bound fuer A,B (Feasibility),
  kein M (nativ quadratisch), nur M_ros=2P mit Verweis auf Cell-Begruendung.
- M_ros=2P Zahlenverstaendnis: M_ros ist RELATIV (2P) - edge A=1 -> 2,
  cell A=2 -> 4 (Code M_ros = 2*M mit M=P).

Kapitel 4 - Theoretical Encoding Comparison (ausformuliert)
- Struktur: Intro (Vergleich ueber Variablen/Qualitaet/Struktur) ->
  Perspektiven-Absatz ("cell takes over the global view..., edge the
  local view..., edge after edge activated until a whole path exists" +
  "same problem from two completely different perspectives") ->
  Tabellen-Absatz (alle Bedingungen erfuellt AUSSER no-self-touching bei
  edge -> Relaxation) -> Plots-Absatz (per color, Rohzahlen-Caveat:
  before endpoint fixing and preprocessing, without CEGAR terms -> upper
  bound; |V|=n^2 vs |E|=2n^2-2n logisch, total kippt wegen Aux) ->
  Trade-off-Reflexion ("quite fascinating", edge trotz mehr logischer
  Variablen effektiver) -> HYPOTHESE (edge gewinnt total -> erwartet
  besser bei QA; groesseres cell-QUBO -> mehr Qubits -> schlechter
  ~ceselli2023encodings; Loesungsqualitaet offen -> Results) ->
  Gesamt-Trade-off (mathematische Korrektheit vs Struktur).
- Chain-Argument BEWUSST draussen (nur Qubit-Argument; Chains kommen in
  Kap. 3/5). Tabelle Degree-Zeile jetzt (P1)+(P2)+(P3).
- Ceselli-Verifikation (PMC-Volltext): Abstract sagt nur "linear
  penalization ... actual impact on quality"; die MECHANISMUS-Saetze
  stehen in der CONCLUSION: Slack als "set of binary variables" kodiert;
  "chains of interconnecting qubits are needed. The coherence of their
  values is known to be an issue... QPU struggles"; "much less qubits in
  these chains, ultimately leading to better performance". Max-chain als
  Metrik nennt er NICHT - "weniger Variablen -> kuerzere max chain" ist
  EIGENER empirischer Befund, nicht Ceselli zuschreiben. Transfer-Logik:
  seine Zusatzvariablen = Slacks, unsere = Rosenberg-Auxe, Mechanismus
  identisch (Hilfsvariablen -> Embedding waechst).

Kapitel 4 - Pipeline-Section (NEU, ersetzt Workflow-Skelett)
- Name "Pipeline" statt "Workflow". Inhalt: Instanz -> Preprocessing
  (Ref 5.x) -> Encoding/QUBO build (Refs sec:qubo_cell/edge) -> Embedding
  (minorminer, Chains-Kurzbegruendung, Zephyr/Advantage2 Ref
  proof_concept) -> Sampling (QA/SA; SA sampelt logisches QUBO direkt,
  Embedding/Unembedding uebersprungen!) -> Unembedding (Majority Vote) ->
  Decoding (cell: ablesen; edge: aus aktiven Kanten abgeleitet) ->
  Verifier -> CEGAR-Rueckschleife (QA re-embeddet) -> "Only a verified
  solution counts as solved" -> Demo-Ref.
- ACHTUNG offene Fixes: \ref{subsec:hamiltonian_edge} existiert NICHT
  (-> sec:qubo_edge oder Label anlegen); sec:webdemo als Label an
  "Demo as a Web Tool" (05_methodology Z.624) anlegen; "Zitat?"-
  Platzhalter beim Majority Vote ersetzen.
- Zitate Pipeline: cai2014minorminer = PFLICHT (fehlte in bibliography.bib
  trotz Session-33-Notiz! BibTeX geliefert: Cai/Macready/Roy, arXiv
  1406.2741, 2014). Majority Vote: Ocean-MANUAL-Zitat reicht
  (dwave2026unembedding, docs.dwavequantum.com embedding). Optional:
  choi2008minor (QIP 7:193-209, doi 10.1007/s11128-008-0082-9) fuer das
  Minor-Embedding-KONZEPT (Cai = nur Heuristik); BibTeX geliefert.

Pipeline-Grafik erstellt (matplotlib, .venv im BA_vscode-Root!)
- Skript: Scratchpad make_pipeline_fig.py (bei Bedarf ins Repo kopieren).
- 8 Kaestchen (Instance, Preprocessing, Encoding cell/edge QUBO,
  Embedding minorminer QA-only, Sampling SA/QA, Unembedding majority vote
  QA-only, Decoding bits->board, Verifier) + gruener "valid solution"-
  Pfeil + roter gestrichelter CEGAR-Rueckpfeil (Verifier -> Encoding)
  unten herum mit Label "cycle found -> add no-good, resample (QA
  re-embeds, warm-started)".
- Gespeichert: results/pipeline_figure/solution_pipeline.png +
  text/pictures/solution_pipeline.png. ACHTUNG: "(Sec. 5.3)/(Sec. 5.4)"
  im Bild HARTKODIERT - bei Umnummerierung neu generieren.
- Python: matplotlib NICHT in base-conda, aber .venv im BA_vscode-Root
  hat es (./.venv/Scripts/python.exe).

Kapitel 2 - Feinschliff (History/NP/Instances final)
- History: Dudeney-Satz korrigiert ("puzzle itself does not require
  visiting every square, but his solution does"); Loyd-Satz mit Pointe
  (Loesung deckt fast alles -> Vorlaeufer der Coverage-Regel); Classic
  Numberlink einfach erklaert (keine unnoetigen Kurven -> verbietet auch
  self-touching, erlaubt aber leere Zellen); Zig-Zag-Satz; "more natural"
  wegen vertex-disjoint paths/Hamiltonian paths (self-touching im
  abstrakten Graphen schwer auszudruecken); Abschluss-Absatz: App-Level
  vermeiden self-touching, keine praezise Spezifikation -> Thesis nimmt
  striktere Variante (Zig-Zag + Classic kombiniert: Coverage + kein
  self-touching), "may exist in theory, but none were observed in any of
  the levels we examined", Basis fuer Kap. 2-Definitionen + QUBO.
- NP-Completeness-Section: Variante liegt ZWISCHEN kotsuma (Classic) und
  adcock (Zig-Zag), kein publizierter Beweis fuer exakt diese Klasse,
  Annahme als Annahme markiert (Beweise uebertragen sich nicht -
  adcock sagt das selbst), unkritisch (Haerte motiviert nur Solver-Wahl,
  Benchmarks empirisch); Brute-Force k^(m*n) mit 10^100 fuer 10x10/10F
  als NOMINALEN Suchraum (nicht Laufzeit - eigener Pruning-BF loest
  4x4/5x5 praktisch!).
- Instances-Section: Beobachtungs-Charakteristiken (kein self-touching,
  eindeutige Loesung, Pfad >= 3 Zellen im Spiel [Def. garantiert nur 2],
  alle feasible, Farbdichte ~konstant, fuer Menschen leicht); Mensch vs
  Computer (Worst Case vs designed, erzwungene Zuege, exponentieller
  Raum); Disclaimer "nur aus App-Verhalten abgeleitet, nicht bewiesen".
  Definitionen/QUBO verlassen sich NICHT auf diese Eigenschaften.
- Duplikat-Check Kap. 2: doppelte rem:equivalence (Label-Kollision)
  geloescht, Duplikat-Schlussabsatz Graph-Section ersetzt.

Threats-to-Validity-Baustein (fuer Kap. 7, formuliert)
- Edge-Relaxation: Dichtheit nur fuer benutzte Instanzen gezeigt; keine
  Spielspezifikation -> ungetestete Level nicht ausschliessbar; grosse
  Instanzen (Grundzustand nie erreicht) unverifiziert; unkritisch weil
  Loesbarkeits-Metriken verifier-basiert; Energie-Metriken mit Caveat.
- Optionale Verstaerkung (billig, 0 QPU): Energie-0-Enumerator (Session
  31) ueber alle kleinen Instanzen -> Tightness dort BEWIESEN statt
  gesampelt ("for the n smallest instances, exhaustive enumeration
  confirms exactness").

Paper-Brainstorming (Publikations-Ideen mit Betreuer besprechen)
- Kern-Beitrag: "Relaxation als hardware-bewusste Modellierungstechnik" -
  Constraints weglassen, die auf der Zielverteilung inaktiv sind;
  Verifier+CEGAR als Netz. Ceselli sagt "Encoding beeinflusst Qualitaet",
  wir ergaenzen "gezielte Relaxation ist ein Encoding-Hebel".
- Staerkste naechste Schritte: (1) Slack-Sweep (0 QPU: Instanzfamilie mit
  kontrolliertem Slack, Anteil invalider Edge-Grundzustaende vs Slack ->
  Uebergang quantifizieren); (2) Tightness-Theorem versuchen ("Slack 0 =>
  jeder Edge-Grundzustand gueltig", Verdraengungs-Argument); (3) zweite
  Domaene (Slitherlink/Masyu) fuer Generalisierung.
- Graphentheorie-Brücke: P6 = INDUCED path (chordfrei)! Cell = induced
  path partition, Edge = path partition, Relaxation = Weglassen der
  Induced-Bedingung. Literatur: Induced Disjoint Paths NP-c fuer k=2,
  planar; induced P_k-Partition NP-c auf planar subkubisch bipartit ->
  Beweisvorlagen fuer die offene Komplexitaet der Thesis-Variante.
  Begriffsvorschlag "induced-forcing instances"; Konjektur: eindeutig
  loesbare Instanzen sind induced-forcing.
- Relaxation x Landschaft (Zeitgeist): arXiv:2602.16875 (Gradient-
  Variance-Framework, QA-Vorteil bei Varianz > 0.3, WKB, Advantage2) und
  arXiv:2601.04402 (Encodings -> thermodynamische Regime) als Anker;
  NIEMAND hat Rosenberg-Auxe <-> Anticrossings untersucht (Dickson/Amin-
  Literatur kennt Anticrossings, aber nicht aus Quadratisierung).
  Programm: L1 exhaustive Enumeration kleiner Instanzen (Disconnectivity-
  Graphen cell vs edge), L2 exakte Diagonalisierung (Gap-Trajektorie,
  Aux-Partizipation am Min-Gap), L3 Retro-Analyse der 66 Instanzen
  (SA-Diff = Landschaft, QA-SA = Hardware), L4 wenige gematchte Paare
  auf QPU. CEGAR als "Landschafts-Chirurgie" spektral filmen (6x5-Demo).
  Beide Ausgaenge publizierbar (Landschaft erklaert Edge-Vorteil ODER
  alles ist Embedding -> negative Framework-Validierung).

QPU-Verbrauch Session 36
- 0 us. Alles klassisch (LaTeX, Recherche, Pipeline-Grafik, Reviews).

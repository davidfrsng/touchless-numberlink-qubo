"""cycle_static_local - CEGAR auf den Reads mit der niedrigsten Energie,
gepaart mit einer Kontrolle ohne Zyklus-Terme.

Spezifikation: experiments/cycle_static_local/README.md (verbindlich).
Einstiegspunkt: experiments/cycle_static_local/run.py.

Baut auf dem finalen Experiment auf: QUBO, Preprocessing, Embedding, Sampler,
Verifier und Auswertung eines SampleSets kommen unveraendert aus
final_experiment. Der Import setzt auch die flachen Modulpfade des Repos.
"""
import final_experiment  # noqa: F401  (setzt die Modulpfade)

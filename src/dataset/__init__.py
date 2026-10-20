"""dataset - gemeinsamer, vollstaendiger Datensatz aus final_experiment und
cycle_static_local (alle Laeufe, alle Reads, alle Parameter).

Spezifikation und Datenverzeichnis: experiments/dataset/README.md.
Einstiegspunkt: experiments/dataset/run.py.

Module:
  config    Quellen (Hauptlauf, Zyklus-Laeufe) und Ausgabeverzeichnisse
  schema    alle Tabellen mit Spalten, Typen und Beschreibungen
  records   Records der Experimente -> Zeilen (Flatten, Schluessel, Aggregate)
  reads     Rohdaten einer (Instanz, Arm) -> reads, reads_samples, sample_variables
  build     setzt alles zusammen und schreibt Parquet, CSV, meta/, README
"""
import final_experiment  # noqa: F401  (setzt die Modulpfade)

# Flow Free QUBO — Webapp

Lokale Flask-Webapp als grafische Bedienoberfläche für alle 7 Analyse-
Experimente und einen Instanz-Editor.

## Aufruf

```bash
cd webapp
pip install flask
python app.py
# → http://127.0.0.1:5000
```

## Features

### Analysen (7)

Pro Analyse: Form mit Parametern, Run-Button, Live-Output (Stdout/Stderr)
und automatische Anzeige aller generierten Bilder.

1. **Beweis: keine Mehrfach-Lösungen unter 4×4** — keine Parameter,
   lange Laufzeit.
2. **Energielandschafts-Analyse** — Heuristik QA vs. SA.
3. **QUBO-Builder** — Heatmap + Coupling-Graph.
4. **Verifier** — eigenständige Regelprüfung.
5. **SA-Solver** — Multi-Seed Best-of-K mit Verifikation.
6. **SAT-Solver** — Glucose3 + CEGAR (Baseline).
7. **QA-Solver** — Stub bis API-Token verfügbar.

### Instanz-Editor

Eigene Flow-Free-Instanzen visuell erstellen: Gitterdimension wählen,
Farbe aus Palette, Endpunkte per Klick setzen, speichern. Die erzeugte
Instanz wird als Python-Modul unter `data/instances/` abgelegt und
sofort in den Analysen verfügbar (Dropdown-Gruppe „Eigene").

## Datenablage

Aller von der Webapp erzeugte Inhalt landet in `webapp/data/`:

- `data/instances/` — User-Instanzen (.py-Module).
- `data/runs/<run_id>/` — pro Lauf: `log.txt` mit Stdout/Stderr und
  alle generierten Bilder.

## Architektur

- **Subprocess-Aufruf** der Skripte (saubere Isolation, keine Modul-
  Reload-Probleme).
- `MPLBACKEND=Agg` im Subprocess — matplotlib läuft headless,
  blockiert nicht.
- Bilder werden aus dem Stdout via Regex `Gespeichert: <pfad>`
  erkannt und in `data/runs/<run_id>/` kopiert.

## Architektur-Diagramm (Single Source of Truth)

```
Sampler-Code (src/sa, src/sat, ...)
       │                                       │
       └──── importiert von ────┐    ┌──── aufgerufen von ────┐
                                ▼    ▼                          ▼
              Analyse-Wrapper (experiments/analyses/*)   Webapp (Subprocess)
```

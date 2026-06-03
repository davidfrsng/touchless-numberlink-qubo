# QUBO-Builder mit Visualisierung

Baut die QUBO-Formulierung für eine Instanz und macht die mathematische
Struktur grafisch sichtbar.

## Was wird visualisiert

### (1) Q-Matrix-Heatmap

Vollständige `n × n`-Matrix mit divergierender Farbskala (rot positiv,
blau negativ). Eine gestrichelte Linie trennt:

- **oben/links:** Cell-Color-Variablen `x_{v,c}` (Block-Struktur durch
  H_cover und H_deg innerhalb gleicher Zelle / Farbe).
- **unten/rechts:** Aux-Variablen aus der Rosenberg-Quadratisierung
  (kubische → quadratische Terme).

Macht Sparsity, Magnituden und Block-Struktur auf einen Blick erkennbar.

### (2) Coupling-Graph

Knoten = Variablen, Kanten = quadratische Kopplungen `Q_ij`.

- **Cell-Color-Knoten** sitzen am Gitter, eine pro Farbe pro Zelle
  (kreisförmig um den Zellmittelpunkt angeordnet, in Instanzfarbe).
- **Aux-Knoten** liegen rechts daneben (graue Quadrate).
- **Kantenfarbe:** blau = anziehend (`Q_ij < 0`), rot = abstoßend
  (`Q_ij > 0`). Transparenz und Dicke skalieren mit `|Q_ij|`.

Zeigt die topologische Struktur, die der Sampler durchforstet — und
wie aufwendig das Coupling-Pattern für QA-Hardware (Embedding)
werden würde.

## Aufruf

```bash
python qubo_builder.py <instance_path> [A B M]
# Default: A=50  B=20  M=300
```

Output: `results/qubo_<instance>.png` plus Konsolen-
Statistiken (Variablenzahl, Aux-Anzahl, Dichte, |Q|-Range).

## Bedeutung

Diese Visualisierung dient zwei Zwecken in der Arbeit:

1. **Pädagogisch:** Macht die abstrakte QUBO-Form anschaulich.
2. **Diagnostisch:** Plötzliche Magnitude-Sprünge oder ungewöhnliche
   Dichte deuten auf falsch gewählte Penalty-Gewichte hin (zu großes
   `M` zerstört z.B. die Energielandschaft).

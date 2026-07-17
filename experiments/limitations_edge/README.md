# Limitations (Edge)

"Wo ist die Wand?" - Embeddbarkeits-Frontier + QA-Loesbarkeit fuer das
edge-Encoding mit getuntem Modell. Phase 1: alle Instanzen offline auf die
Advantage2/Zephyr-Topologie einbetten (0 QPU). Phase 2: QA auf allen
embeddbaren Instanzen (QPU, 10 Runs, volles Metrik-Set). Zusaetzlich eine
Offline-Topologie-Analyse (Chimera/Pegasus/Zephyr).

## Aufruf

```bash
python run.py [--KEY=VALUE ...]
```

Output: `results/limitations_edge/<timestamp>/` (summary.json, inkrementell).
Auswertung/Plots: `src/limitations_edge/`.

# Instance Creator

Oeffnet eine UI zum manuellen Erstellen neuer Flow-Free-Instanzen:
Gittergroesse + Farbanzahl waehlen, Endpunkte per Klick setzen, Speichern
legt die Instanz im data/-Standardformat ab
(`data/WxH/<kategorie>/<version>.py`). Beim Speichern prueft der SAT-Solver
optional die Loesbarkeit. Die UI-Logik liegt in `src/instance_creator/`.

## Aufruf

```bash
python run.py
```

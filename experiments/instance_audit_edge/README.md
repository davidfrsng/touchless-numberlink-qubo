# Instance Audit (Edge)

Encoding-spezifisches Haerte-Audit (edge) fuer hybrid-vs-qa: misst pro
Instanz das SA-Seed-Defizit (wie weit die getunte SA-Startloesung noch vom
Ziel weg ist). Duenner Wrapper um `src/hybrid_reverse_solver/audit_core.py`.
Alles 0 QPU; Penalties kommen aus dem neuesten penalty_tuning_edge-Lauf.

## Aufruf

```bash
python run.py [--no-filter] [--seeds=42,0,1] [--emb_timeout=20] [--zephyr_m=6] [--A=.. --B=.. --M=..]
```

Output: `results/instance_audit_edge/<timestamp>/` (audit.json/csv/table).

# Instance audit (cell)

Encoding-specific hardness per instance (no QPU), a thin wrapper around
`src/instance_audit/audit_core.py`. For every instance it measures the
**SA seed deficit** — how far the tuned SA solution (125 reads × 16000 sweeps,
CEGAR) remains from `E_min` — its violations, and the embedding cost
(max and mean chain length, physical qubits on an offline Zephyr graph).
Penalties come from the newest `penalty_tuning_cell` run.

```bash
python experiments/instance_audit_cell/run.py [--no-filter] [--seeds=42,0,1] [--emb_timeout=20] [--zephyr_m=6] [--A=.. --B=.. --M=..]
```

Output: `results/instance_audit_cell/<timestamp>/` (`audit.json`, `audit.csv`,
`audit_table.txt`; instances sorted by hardness).

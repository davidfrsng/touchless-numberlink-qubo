# data/ — Flow Free instances

Instances are grouped by grid size (`WIDTHxHEIGHT`, e.g. `6x8` = 6 columns,
8 rows), then by category, then by version (`v1.py`, `v2.py`, …).

| Category | Count | Contents |
|---|---|---|
| `normal/` | 111 | levels copied 1:1 from the Flow Free game, selected by hand from several packs, including the Classic, Bonus, Mania and Rectangle packs (pack and level numbers were not recorded), plus four self-created instances (see below) |
| `reserve/` | 6 | further valid game levels, kept out of the benchmark |
| `mehrere_loesungen/` | 6 | instances with more than one solution |
| `keine_loesung/` | 3 | infeasible instances |
| `with_cycle/` | 1 | self-created instance with a cycle |

The benchmark of the paper consists of **103** instances from `normal/` and is
frozen in [`benchmark_v1.json`](benchmark_v1.json) (features, SAT reference
solution and SHA-256 of every instance file). Not included are the four
self-created instances `4x4/normal/v1` (proof-of-concept instance),
`5x5/normal/v20` (relaxation counterexample), `6x5/normal/v1` (cycle
demonstration, used by `experiments/cycle_PoC`) and `6x6/normal/v1`
(infeasible on purpose), and the four duplicates `5x5/normal/v6`,
`6x7/normal/v5`, `7x7/normal/v3` and `8x8/normal/v2`. The exclusion list lives
in `src/final_experiment/config.py`; the benchmark construction is described in
[`experiments/final_experiment/METHODS.md`](../experiments/final_experiment/METHODS.md),
Section 4.

Five benchmark instances were also used for tuning: `5x5/normal/v1`, `v3`, `v5`
and `6x6/normal/v5`, `v6`.

Each instance is a small Python module defining

- `WIDTH`, `HEIGHT`, `NUM_COLORS`, colour names and hex codes,
- `ENDPOINTS` — the two terminal cells per colour,
- helper functions (`neighbors`, `is_endpoint`, `get_endpoint_color`, …).

Instance files are checked out with LF line endings on every platform
(`.gitattributes`), so their hashes match `benchmark_v1.json`. The header
comment `# Flow-Free Instanz (manuell erstellt)` is written by the instance
editor (`experiments/instance_creator`) and means "entered with the editor", not
"self-created".

Instances are referenced by path, e.g. `data/6x6/normal/v4.py`; the
single-instance experiments also accept the short form `6x6`.

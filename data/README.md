# data/ — Flow Free instances

Instances are grouped by grid size (`4x4/`, `5x5/`, … `10x10/`), then category
(`normal/`), then version (`v1.py`, `v2.py`, …). The same grid + colour count is
distinguished by version. Most instances are copied 1:1 from the Flow Free game;
a few are self-made (marked in the thesis).

Each instance is a small Python module defining:

- `WIDTH`, `HEIGHT`, `NUM_COLORS`, colour names / hex codes
- `ENDPOINTS` — the two terminal cells per colour
- helper functions (`neighbors`, `is_endpoint`, `get_endpoint_color`, …)

Instances are referenced by short form, e.g. `6x6`, or by path,
e.g. `data/6x6/normal/v4.py`. See any `experiments/*/run.py` for how they are
loaded and solved.

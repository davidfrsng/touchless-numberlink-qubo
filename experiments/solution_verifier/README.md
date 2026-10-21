# Solution verifier

Checks a given solution against the Flow Free rules:

1. **Coverage** — every cell has exactly one colour.
2. **Endpoints** — the terminals match the instance.
3. **Degree** — terminal cells have exactly one, path cells exactly two
   neighbours of the same colour.
4. **Connectivity** — per colour, the cells form one simple path between the
   two terminals (no cycles, no isolated components; BFS).

Every solver in this repository counts a run as solved only if the decoded
board passes this verifier with zero violations.

## Usage

```bash
python experiments/solution_verifier/solution_verifier.py <instance_path> <solution_json>
```

Solution format: `{"solution": {"0,0": 1, "1,0": 1, ...}}`,
`{"solution": [[1, 1, 0], [2, 0, 0], ...]}` or the same without the
`solution` wrapper. Exit code `0` = valid, `1` = violations.

```python
from solution_verifier import verify, load_instance
inst = load_instance("data/5x5/normal/v1.py")
violations = verify(inst, solution_dict)
```

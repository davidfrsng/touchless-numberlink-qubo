# Largest solved / embeddable instances and the wall beyond them (cell, QA 400 µs)

103 instances, 98 embeddable, 19 solved (at least one valid run out of 10).

| Metric | Record (instance, value) | Wall (instance, value) |
|---|---|---|
| Largest grid solved | 6x6_v13 (36 cells) | 5x8_v3 (40 cells) |
| Largest max chain solved | 5x5_v15 (5) | 5x5_v14 (6) |
| Most qubits solved | 6x6_v13 (287) | 5x5_v2 (289) |
| Largest hardness L solved | 5x5_v11 (4.25) | 5x8_v3 (4.67) |
| Largest embeddable (qubits) | 8x8_v9 (3643) | 8x8_v6 (None) |
| Largest embeddable (max chain) | 9x9_v2 (25) | 8x8_v6 (None) |

Wall = first never-solved instance beyond the record; for 'embeddable' the smallest instance (by BQM variables) that could not be embedded.

# Largest solved / embeddable instances and the wall beyond them (edge, QA 400 µs)

103 instances, 97 embeddable, 26 solved (at least one valid run out of 10).

| Metric | Record (instance, value) | Wall (instance, value) |
|---|---|---|
| Largest grid solved | 7x7_v1 (49 cells) | 6x9_v1 (54 cells) |
| Largest max chain solved | 5x6_v2 (4) | 5x6_v3 (5) |
| Most qubits solved | 7x7_v1 (197) | 6x6_v30 (202) |
| Largest hardness L solved | 7x7_v1 (5.00) | 8x8_v1 (5.11) |
| Largest embeddable (qubits) | 9x9_v2 (3194) | 8x8_v6 (None) |
| Largest embeddable (max chain) | 9x9_v2 (15) | 8x8_v6 (None) |

Wall = first never-solved instance beyond the record; for 'embeddable' the smallest instance (by BQM variables) that could not be embedded.

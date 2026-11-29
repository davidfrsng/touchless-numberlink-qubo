# Touchless Numberlink is NP-complete: the Lean 4 proof

This folder contains a Lean 4 proof that **Touchless Numberlink**, the problem defined in
Section 3 of the paper *Touchless Numberlink as a QUBO: Dynamic Cycle Elimination for Formal Correctness
and Solution Quality*, is NP-hard. The proof reduces **Zig-Zag Numberlink**, which is
NP-complete (Adcock et al. 2015), to Touchless Numberlink.

This README explains the whole proof. A reader who wants to check the result only has to read
[What a reader has to check](#what-a-reader-has-to-check). The sections after that explain the
construction and every proof step in prose, each with the Lean name of the corresponding result.

Contents:

1. [The two problems](#the-two-problems)
2. [Main theorem](#main-theorem)
3. [From the theorem to NP-completeness](#from-the-theorem-to-np-completeness)
4. [What a reader has to check](#what-a-reader-has-to-check)
5. [The reduction `f`](#the-reduction-f)
6. [The five lemmas](#the-five-lemmas)
7. [Forward direction: `I` solvable ⇒ `f(I)` solvable](#forward-direction-i-solvable--fi-solvable)
8. [Backward direction: `f(I)` solvable ⇒ `I` solvable](#backward-direction-fi-solvable--i-solvable)
9. [Lemma 4 in detail: the 96 SAT cases](#lemma-4-in-detail-the-96-sat-cases)
10. [Trust: what is checked by whom](#trust-what-is-checked-by-whom)
11. [Scope](#scope)
12. [Building](#building)
13. [Structure of the proof (files)](#structure-of-the-proof-files)
14. [Figures](#figures)
15. [Reference](#reference)

## The two problems

Both problems take an `m × n` grid and `k` terminal pairs `(T_i, T_i')` with `2k` distinct
terminal cells. A solution consists of one path per pair from `T_i` to `T_i'`.

| Condition | Zig-Zag Numberlink | Touchless Numberlink |
|---|---|---|
| paths are simple and pairwise disjoint (P1, P2, P4) | ✓ | ✓ |
| path `i` runs from `T_i` to `T_i'` (P3) | ✓ | ✓ |
| every cell lies on a path, *full coverage* (P5) | ✓ | ✓ |
| no path touches itself (P6): two adjacent cells of the same path are consecutive on it | – | ✓ |

Touchless Numberlink is therefore Zig-Zag Numberlink with the additional condition (P6). The
Flow Free levels used in the paper are instances of Touchless Numberlink.

The paper shows that the path form (P1)–(P6) is equivalent to a **graph form**: a total coloring
of the grid in which

- **(G1)** every cell has exactly its required degree of equally colored grid neighbors, 1 for a
  terminal and 2 for every other cell, and
- **(G2)** every color class is connected.

The Lean proof uses the graph form for Touchless Numberlink and the path form for Zig-Zag
Numberlink. In the Lean code, Zig-Zag Numberlink is called `ZZ`, for example `IsZZSolution` and
`ZZSolvable`, while Touchless Numberlink keeps its name, for example `IsTouchlessSolution` and
`TouchlessSolvable`.

## Main theorem

`TouchlessNP/Main.lean`:

```lean
theorem reduce_correct (I : Instance) (hI : I.WF) :
    I.ZZSolvable ↔ (reduce I).TouchlessSolvable
```

For every valid instance `I`, `I` has a Zig-Zag Numberlink solution if and only if the
constructed instance `f(I) = reduce I` has a Touchless Numberlink solution.

Two further facts about `f` (`TouchlessNP/Reduction.lean`):

```lean
theorem reduce_wf (I : Instance) (hI : I.WF) : (reduce I).WF

theorem reduce_size (I : Instance) :
    (reduce I).m = 13 * I.m ∧ (reduce I).n = 13 * I.n ∧
    (reduce I).pairs.length = I.pairs.length + 28 * (I.m * I.n)
```

`f(I)` is again a valid instance. It replaces every cell by a 13×13 tile with 16 filler pairs
and 12 wall pairs.

## From the theorem to NP-completeness

| Step | Status |
|---|---|
| Zig-Zag Numberlink is NP-hard | literature: Adcock et al. 2015, Theorem 1 (not formalized) |
| `I` solvable ⇔ `f(I)` solvable | **Lean**: `reduce_correct` |
| `f(I)` is a valid instance | **Lean**: `reduce_wf` |
| `f(I)` has polynomial size | **Lean**: `reduce_size` (`169·m·n` cells, `k + 28·m·n` pairs) |
| `f` runs in polynomial time | by inspection: `reduce` is a single pass over the `k` pairs and the `m·n` tiles (`Reduction.lean`, 5 lines), so it runs in time `O(k + m·n)` |
| Touchless Numberlink is in NP | a solution is a coloring of the `m·n` cells; (G1) and (G2) can be checked in polynomial time (solution verifier of the paper) |

Together: Touchless Numberlink is NP-complete.

## What a reader has to check

Lean checks every proof step. A reader only has to check three things: that the definitions say
what the paper says, that the main theorem states the right thing, and which axioms the proof
uses.

### 1. The definitions: `TouchlessNP/Defs.lean` (93 lines)

| Lean | Paper (Section 3) / thesis (Chapter 2) | Adcock et al. 2015 |
|---|---|---|
| `Adj` | Definition *Adjacency*: Manhattan distance 1 | Def. 3 (adjacent) |
| `Instance`, `InGrid`, `WF` | Definition *Instance*: grid `M`, terminal pairs, all `2k` terminals distinct | Def. 1, Def. 2 |
| `reqDeg` | Definition *Degree*: `d_v = 1` for terminals, `2` otherwise | – |
| `IsTouchlessSolution` | Definition *Graph-Based Solution*: total coloring with (G1) and (G2) | – |
| `IsZZSolution` | – | Def. 3 (path), Def. 4 (solution) |

`IsTouchlessSolution col` has four fields:

- `term`: the terminals of pair `i` have color `i` (the coloring extends the partial coloring),
- `range`: every grid cell has one of the `k` colors,
- `g1`: every grid cell has exactly `reqDeg v` equally colored grid neighbors (G1),
- `g2`: two cells of the same color are joined by a chain of adjacent cells of that color (G2).

`IsZZSolution P` has six fields:

- `len`, `ends`: one path per pair, path `i` runs from `T_i` to `T_i'` (Def. 4 (i)),
- `chain`: consecutive cells of a path are adjacent (Def. 3),
- `inGrid`: paths stay in the grid,
- `nodup`: no cell occurs twice in all paths together, so paths are simple and disjoint,
- `cover`: every grid cell lies on a path; with `nodup` this is Def. 4 (ii).

Harmless differences in notation:

- coordinates and colors start at 0 instead of 1,
- `|a − b| = 1` is written as `a + 1 = b ∨ b + 1 = a`, since `ℕ` has no negative numbers,
- the terminal pairs form a list of ordered pairs `(T_i, T_i')`, as in the paper; color `i` is
  the position of the pair in the list,
- the thesis states (G2) as "every component of color `i` contains both terminals"; with
  `term` this is equivalent to "color class `i` is connected".

### 2. The statement of the main theorem: `TouchlessNP/Main.lean` (18 lines)

See [Main theorem](#main-theorem).

### 3. The axioms

```
lake env lean Axioms.lean
```

prints the axioms the main theorem depends on:

- `propext`, `Classical.choice`, `Quot.sound`: the standard axioms of Lean and Mathlib,
- 96 axioms of the form `TouchlessNumberlink.exc_<f>_<ab>_unsat._native.bv_decide.ax_1_16` (for example
  `TouchlessNumberlink.exc_9_WN_unsat._native.bv_decide.ax_1_16`), one per SAT case of Lemma 4: filler
  `f` leaves its tile through the ports `a` and `b` (see
  [Lemma 4 in detail](#lemma-4-in-detail-the-96-sat-cases)).

There is no `sorry`. What the 96 axioms mean is explained in
[Trust](#trust-what-is-checked-by-whom).

## The reduction `f`

Code: `TouchlessNP/Reduction.lean`. The tile data was generated by a script that is not part of
this repository; it is written out in full in `Reduction.lean`, and Lean checks all of its
properties, so the generator does not have to be trusted.

### Tiles

Every cell `(a, b)` of the Zig-Zag instance `I` becomes a 13×13 **tile** with origin
`(13a, 13b)` in `f(I)`. All tiles have the same layout. Inside a tile, local coordinates run from
0 to 12, `x` to the right and `y` downwards.

![Layout of a tile](figures/tile.svg)

*A tile: walls (dark dominoes), the four ports `E`, `S`, `W`, `N` (framed), the centre `C`
(framed), the four quadrants `Q_N`, `Q_E`, `Q_S`, `Q_W` (shaded) and the 32 terminals of the 16
filler pairs (numbered 0–15 as in `fillPairs`; filler `j` has the role `a`, `b`, `c` or `d` of
the quadrant gadget for `j mod 4` = 0, 1, 2, 3, shown in blue, orange, green and purple).*

- **Centre** `C = (6, 6)` (`center`).
- **Ports** `E = (12, 6)`, `S = (6, 12)`, `W = (0, 6)`, `N = (6, 0)` (`Dir.port`), one in the
  middle of each side.
- **Strips**: behind every port, in clockwise order, lie 5 border cells that belong to the tile:
  `E`: `(12,7)…(12,11)`, `S`: `(5,12)…(1,12)`, `W`: `(0,5)…(0,1)`, `N`: `(7,0)…(11,0)`.
- **Region** `R` (`regionLocal`, `regionCells`): the 121 inner cells, the 4 ports and the 20
  strip cells, 145 cells in total.
- **Walls** (`wallPairs`, `wallCells`): the remaining 24 border cells form four segments of 6
  cells, `(0,0)…(5,0)`, `(12,0)…(12,5)`, `(12,12)…(7,12)` and `(0,12)…(0,7)`. Each segment is cut
  into 3 dominoes, and **each domino is a terminal pair of its own**. These are the 12 wall pairs
  of a tile. Their two terminals are adjacent.
- **Arms**: the `N` arm consists of the cells `(6,0)…(6,5)`, i.e. the port, four inner cells and
  the stem `(6,5)` next to `C`. The other arms are its rotations.
- **Quadrants**: `Q_N` consists of the `N` arm, the `N` strip and the field
  `{7,…,11} × {1,…,5}`, 36 cells in total. `Q_E`, `Q_S` and `Q_W` arise from the rotation
  `ρ(x, y) = (12 − y, x)` by 90°. The four quadrants and `C` partition the region
  (4 · 36 + 1 = 145).

### The quadrant gadget

`Q_N` contains four filler pairs:

| Filler | Terminals |
|---|---|
| `a` (0) | `(7,1)` – `(11,5)` |
| `b` (1) | `(8,1)` – `(10,1)` |
| `c` (2) | `(8,3)` – `(10,2)` |
| `d` (3) | `(9,3)` – `(10,5)` |

Their rotations by `ρ`, `ρ²`, `ρ³` give the filler pairs 4–7 (`Q_E`), 8–11 (`Q_S`) and 12–15
(`Q_W`), 16 filler pairs per tile (`fillPairs`).

The gadget has two states, and both fill the whole quadrant:

| Color | Path in the state *used* (a through path `X` occupies the arm) | Path in the state *unused* |
|---|---|---|
| `X` | `(6,0)(6,1)(6,2)(6,3)(6,4)(6,5)`, i.e. port to stem | – |
| `a` | `(7,1)(7,0)(8,0)(9,0)(10,0)(11,0)(11,1)(11,2)(11,3)(11,4)(11,5)` | `(7,1)(7,2)(7,3)(7,4)(8,4)(9,4)(10,4)(11,4)(11,5)` |
| `b` | `(8,1)(9,1)(10,1)` | `(8,1)(9,1)(10,1)` |
| `c` | `(8,3)(8,4)(9,4)(10,4)(10,3)(10,2)` | `(8,3)(8,2)(9,2)(10,2)` |
| `d` | `(9,3)(9,2)(8,2)(7,2)(7,3)(7,4)(7,5)(8,5)(9,5)(10,5)` | `(9,3)(10,3)(11,3)(11,2)(11,1)(11,0)(10,0)(9,0)(8,0)(7,0)(6,0)(6,1)(6,2)(6,3)(6,4)(6,5)(7,5)(8,5)(9,5)(10,5)` |

In the state *unused*, filler `d` covers the arm itself, including the port. An unused port
therefore always carries a filler color of its own tile.

### Free tiles and terminal tiles

- A cell of `I` without a terminal becomes a **free tile**: the 16 filler pairs and the 12 wall
  pairs.
- A cell of `I` that holds the terminal `T_i` or `T_i'` becomes a **terminal tile**: the same
  pairs, and in addition the centre `C` of the tile is a terminal of the original color `i`.

### The instance `f(I)`

- Grid: `13m × 13n` cells.
- Terminal pairs (`reduce`): first the `k` original pairs, moved to the centres of their tiles
  (`centerOf`), so color `i` of `f(I)` is color `i` of `I`; then, tile by tile in row order
  (`tiles`), the 16 filler pairs and the 12 wall pairs of the tile (`tilePairs`), in global
  coordinates (`shift`). Filler `j` of tile number `q = m·b + a` therefore has color
  `k + 28q + j`, and wall pair `j` has color `k + 28q + 16 + j`.
- In total `k + 28·m·n` pairs, and all `2k + 56·m·n` terminals are distinct (`reduce_wf`).

**Idea.** A Zig-Zag path becomes a thin path `X` through the centres of its tiles. Two centres
are at least 13 cells apart, so the self-touching that Zig-Zag Numberlink allows disappears.
The filler pairs fill the rest of each tile, and the walls separate neighboring tiles except for
one port edge per side. The lemmas below show that, conversely, every Touchless Numberlink
solution of `f(I)` has exactly this form.

## The five lemmas

Throughout this section, `col` is a solution of `f(I)`, `u` a tile and `R_u` its region. A port
`p` of `u` is **active** if `p` and the facing port `p'` of the neighboring tile have the same
color (`Active`). For a color `c`, the connected components of the cells of color `c` in `R_u`
are the **runs** of `c` in `u`.

### Lemma 1 (domino) — `domino` in `Lemmas.lean`

> If the two terminals `T`, `T'` of a pair are adjacent, then in every solution the color class
> of the pair consists of exactly `T` and `T'`.

*Proof.* By (G1), `T` has exactly one neighbor of its color, and `T'` is one, so it is the only
one; the same holds for `T'`. By (G2), every cell of the color is joined to `T` by a chain of
equally colored cells; starting from `T`, such a chain can only alternate between `T` and `T'`.
∎

*Consequence.* Every wall cell carries its own wall color, and no other cell carries a wall
color. In particular, two adjacent wall cells of different dominoes have different colors, and a
region cell never has the color of a neighboring wall cell.

### Lemma 2 (isolation) — `isolation` in `Lemmas.lean`

> Two adjacent non-wall cells of different tiles are a pair of facing ports: the `E` port of
> `(a, b)` and the `W` port of `(a+1, b)`, or the `S` port of `(a, b)` and the `N` port of
> `(a, b+1)`.

*Proof.* In column 12 of a tile, exactly the rows 6–11 are non-wall cells (`E` port and strip);
in column 0 of the right neighbor, exactly the rows 1–6 (`W` strip and port). The only common
row is 6, the pair of ports. Vertically, row 12 is free exactly in the columns 1–6 and row 0 of
the lower neighbor exactly in the columns 6–11; the only common column is 6. (`ports_EW`,
`ports_SN` check this by `decide`.) ∎

*Consequence.* The only edges between different tiles that can join two cells of the same color
are the four port edges of a tile. A color crosses a tile border only through an active port.

### Lemma 3 (parity) — `lemma3`, `lemma3_color` in `BackLemma3.lean`

> In every solution, a free tile has exactly 2 active ports and a terminal tile exactly 1.
> Moreover, for every color `c`, the number of `c`-terminals in `R_u` plus the number of active
> ports of color `c` is even.

*Proof.* **Local degree equation** (`local_deg`, `BackLocal.lean`): for a region cell `w`,

```
(equally colored neighbors of w inside R_u) + (1 if w is an active port, else 0) = reqDeg(w).
```

This holds because, by Lemma 1, no neighbor in a wall has the color of `w`, and by Lemma 2, the
only equally colored neighbor outside the tile can be the facing port. Ports are never
terminals, so `reqDeg = 2` for them.

*Per color.* Sum the equation over all cells of color `c` in `R_u`. The equally colored
neighbors inside `R_u` count every edge of color `c` inside `R_u` twice, so their sum is even.
By the equation, this sum equals `2·#cells − #c-terminals − #active ports of color c`. Hence
`#c-terminals + #active ports of color c` is even (`lemma3_color`).

*Total.* Color the cells like a checkerboard: `b(v) = +1` if `x + y` is even (black), `−1`
otherwise (white). Every equally colored edge inside `R_u` joins a black and a white cell, so the
sums of the in-region degrees over the black and over the white cells are equal
(`BackParity.lean`). Inserting the local degree equation gives

```
2·#black − #black terminals − #active black ports = 2·#white − #white terminals − #active white ports.
```

In a tile with even `a + b` (global and local parity agree):

- the 121 inner cells contain 61 black and 60 white cells,
- the 4 ports are black,
- each strip has one white cell more than black cells (−4 in total),

so `#black − #white = 1` in `R_u`. The 8 filler terminals of `Q_N` are
`+1 +1 −1 −1 −1 +1 +1 −1 = 0` in total, and `ρ` preserves the parity, so the 32 filler
terminals cancel. `C` is black. All ports are black, so

```
#active ports = 2·1 − 0 = 2            (free tile)
#active ports = 2·1 − 0 − 1 = 1        (terminal tile, C is a black terminal)
```

For odd `a + b`, all signs flip and the result is the same. ∎

### Lemma 4 (no excursion) — `no_excursion` in `BackExc.lean`, `fill_no_exit` in `BackPorts.lean`

> In every solution, the color class of every filler color lies entirely in its own tile.

*Proof.* Let `f` be a filler of tile `u` whose path leaves `R_u`. Both terminals of `f` lie in
`R_u`, so by the per-color part of Lemma 3 the number of active ports of color `f` is even and,
since the path leaves the tile, at least 2.

- In a **terminal tile**, this contradicts Lemma 3 (only 1 active port).
- In a **free tile**, Lemma 3 allows exactly these 2 active ports `a`, `b`, both of color `f`.
  Then no other color enters `R_u`: a color without a terminal in `R_u` and without an active
  port would form a closed set of runs, which contradicts (G2) (`BackClosure.lean`). So every
  region cell carries one of the 16 filler colors of `u`, the 15 other fillers are complete
  paths inside `R_u`, and `f` splits into two paths, each from one `f`-terminal to one of the
  ports `a`, `b`. Such a coloring of `R_u` is called an **excursion** `E(f, {a, b})`.

There are 16 fillers and 6 unordered port pairs, i.e. 96 possible excursions. Each of them is
shown to be impossible by a SAT check, see the next sections. ∎

### Lemma 5 (local solutions) — `lemma5_*` in `LocalSolutions.lean`, `checkConfig_sound` in `LocalSound.lean`

> For every pair of ports `{a, b}`, there is a coloring `L_ab` of the tile in which
> - the through color `X` is an induced path from port `a` via `C` to port `b`,
> - every filler is an induced path between its two terminals,
> - the two other ports carry filler colors,
> - every wall carries its own color.
>
> Likewise, for every port `a`, there is a coloring `L_a` of a terminal tile in which `X` runs
> from `C` to `a`.

*Proof.* `X` consists of arm `a`, `C` and arm `b`, a straight line or a right angle. A quadrant
gets the state *used* if its arm belongs to `X`, otherwise *unused* (rotated table above).
Inside a quadrant, the properties follow from the table; cells of different quadrants carry
different filler colors, and `X` cells of two arms meet only in `C`. For `L_a`, only one quadrant
is used.

In Lean, the 10 colorings (6 for free tiles, 4 for terminal tiles) are written out cell by cell
together with every color class as an ordered path, and `checkConfig` checks all conditions,
including (G1) inside the tile and that each color class is exactly the given path. Each check
runs in the kernel (`decide +kernel`). ∎

![Three of the ten local solutions](figures/local_solutions.svg)

*Three of the ten local solutions of Lemma 5, drawn from the data in `LocalSolutions.lean`: a
straight and a bent through path `X` (red) in a free tile, and a terminal tile in which `X`
starts at the terminal `C`.*

## Forward direction: `I` solvable ⇒ `f(I)` solvable

Lean: `zz_to_touchless` (`ForwardMain.lean`), built from `ForwardBasic`, `ForwardG1`, `ForwardDirs`,
`ForwardMain`, with the path facts in `ZZFacts` and `ZZDirs`.

Let `(P_1, …, P_k)` be a Zig-Zag solution of `I`. Every cell `u` of `I` lies on exactly one path
`P_i`.

- If `u` is an inner cell of `P_i` with its predecessor in direction `a` and its successor in
  direction `b` (`a ≠ b`, since the path is simple), color its tile with `L_ab` and set `X := i`.
- If `u` is an endpoint of `P_i` with its path neighbor in direction `a`, use `L_a` (the tile is
  a terminal tile, and its centre is the terminal of color `i`).
- Filler colors are renamed tile by tile to the global filler colors; wall cells keep their own
  color (`touchlessCol`).

This coloring is a solution of `f(I)`:

- **Terminals and colors** (`forward_term`, `forward_range`): by construction.
- **(G1) inside a tile**: Lemma 5; a neighbor outside the region is a wall of another color.
- **(G1) at a port edge between `u` and `v`**: if `u` and `v` are consecutive on `P_i`, both
  ports carry `X = i` and are consecutive on the path of color `i`. Otherwise both ports carry
  filler colors of their own tiles, which differ. (`forward_g1`, with the direction-wise counts
  of `ForwardDirs`.)
- **(G2)** (`forward_g2`): color `i` passes through the tiles of `P_i` in order and is therefore
  connected; fillers and walls are connected by Lemma 5 and Lemma 1.

The self-touching that Zig-Zag Numberlink allows does no harm: two tiles of the same path that
are adjacent in `I` but not consecutive on the path meet only at an unused pair of ports, and
these carry filler colors.

## Backward direction: `f(I)` solvable ⇒ `I` solvable

Lean: `zz_of_touchless` (`BackPath.lean`), using `BackBasic` … `BackPorts`.

Let `col` be a solution of `f(I)`.

1. By Lemma 1 and Lemma 4, wall and filler colors stay inside their tiles. Every color on an
   active port edge is therefore an original color `i < k` (`active_lt`).
2. In a free tile, the endpoints of runs are the 32 filler terminals and the 2 active ports
   (Lemma 3). Every filler forms a complete run between its terminals, so the two ports are the
   ends of exactly one further run, whose color is an original color. Both active ports of a tile
   have the same color (`active_same_col`).
3. In the terminal tile of `T_i` (or `T_i'`), the run endpoints are the filler terminals, the
   centre `C` and one active port. The run of `C` therefore ends at this port and has color `i`
   (`active_term_col`).
4. Follow the color `i` from the tile of `T_i` to the tile of `T_i'` (`color_path`). It changes
   tiles only over active port edges between neighboring tiles, and it visits each tile at most
   once, because every tile has exactly one run of an original color. The sequence of visited
   cells of `I` is a Zig-Zag path `Q_i` from `T_i` to `T_i'`.
5. Every tile has exactly one original run, so the paths `Q_1, …, Q_k` are disjoint and cover all
   cells of `I`.

Hence `(Q_1, …, Q_k)` is a Zig-Zag solution of `I`.

## Lemma 4 in detail: the 96 SAT cases

Lemma 4 is the only finite case analysis that is too large to do by hand. It is discharged in
three layers.

### 1. From an excursion to a formula (`BackExc.lean`, kernel-checked)

An excursion of filler `f` through the ports `a`, `b` of a free tile (`ExcSit`) yields an
assignment `cv` that gives every one of the 145 region cells a 4-bit code (the index `0…15` of
its filler color) and satisfies `excFormula` (`ExcDefs.lean`):

1. **Fixed codes**: the 32 filler terminals carry their code, and the ports `a` and `b` carry the
   code `f` (34 fixed cells per case).
2. **Degrees**: every region cell has exactly its required number of equally coded region
   neighbors: 1 for the filler terminals and for `a`, `b`, 2 for every other cell. This is the
   local degree equation of Lemma 3, since only `a` and `b` are active.
3. **No monochromatic 2×2 block** (120 blocks): in a solution, the four cells of a one-colored
   2×2 block would each already have two neighbors of their color inside the block, so by (G1)
   the block would be a closed cycle without terminals, contradicting (G2) (`no_block`,
   `BackBlock.lean`).
4. **Cuts**: certain sets `K` of region cells are not entirely colored `f`.

Without connectivity, the constraints 1–3 are a relaxation of an excursion, and the SAT solver
can return spurious solutions that contain cycles. Such solutions are excluded by cuts, which
were found by a cut loop and are stored with the case. A cut `K` is only allowed if
(`cutOK`, `ExcCheck.lean`):

- every cell of `K` has exactly its required degree inside `K`, and
- either both ports `a`, `b` lie outside `K`, or both lie inside `K` and the first terminal of
  `f` lies outside `K`.

Every real excursion satisfies every such cut (`exc_cut`): if all cells of `K` had color `f`,
then `K` would be closed under equally colored neighbors. In the first case, `K` would be a
complete `f`-component inside the tile, but the facing port of `a` in the neighboring tile also
has color `f`, contradicting (G2). In the second case, the `f`-component of `K` could leave the
tile only through `a` and `b`, so it would not contain the first terminal of `f`, again
contradicting (G2).

44 of the 96 cases need no cut, the other 52 need two cuts each (cuts of 3 to 13 cells).

### 2. The case data describes the tile (`ExcCheck.lean`, kernel-checked)

The data of the 96 cases (`ExcData.lean`, `excCases`) was generated by a Python script, so Lean
checks it against the geometry of the tile, all by `decide +kernel`:

- `regionCells_spec`: the 145 indexed cells are exactly the region,
- `blocks_ok`: every listed block is a 2×2 block of region cells,
- `cases_ok`: for every case, the fixed codes are the filler terminals and the two ports, the
  neighbor lists and required degrees are those of the tile, and every cut satisfies `cutOK`,
- `cases_cover`: every filler and every pair of distinct ports has a case.

### 3. The 96 formulas are unsatisfiable (`ExcCases0`–`7`, `ExcAll`, `bv_decide`)

For each case `C`, the theorem

```lean
theorem exc_<f>_<ab>_unsat (cv : ℕ → BitVec 4) :
    excFormula regionBlocks exc_<f>_<ab> cv = false
```

states that no code assignment satisfies the formula. It is proven by `simp` (unfolding the
formula into a Boolean formula over bit vectors) followed by `bv_decide`. `excCases_unsat`
(`ExcAll.lean`) collects all 96 cases. Together with layers 1 and 2, `no_excursion` follows.

## Trust: what is checked by whom

| Part | Checked by |
|---|---|
| definitions, reduction, Lemmas 1–3 and 5, both directions, layers 1 and 2 of Lemma 4 | the Lean kernel |
| layer 3 of Lemma 4 (96 SAT cases) | `bv_decide`, see below |
| NP-hardness of Zig-Zag Numberlink | literature (Adcock et al. 2015) |

**How `bv_decide` works.** `bv_decide` turns the goal into a SAT problem (bit-blasting) and
calls the SAT solver CaDiCaL. If CaDiCaL reports *unsatisfiable*, it also produces an **LRAT
certificate**, a step-by-step refutation. Lean then checks this certificate with an LRAT checker
that is itself formally verified in Lean. CaDiCaL therefore does not have to be trusted: a wrong
answer would be rejected by the checker.

**What is trusted additionally.** For speed, the verified checker is not run inside the kernel
but as **compiled code**. Lean records each such step as an auxiliary axiom, which is what the 96
axioms `…_unsat._native.bv_decide.ax_1_16` printed by `Axioms.lean` are. Accepting them means
trusting that the Lean compiler and runtime execute the verified checker correctly. All other
parts of the proof are checked by the kernel alone, and the generated data (`ExcData`,
`LocalSolutions`) is checked by the kernel as well, so the Python scripts that produced it need
not be trusted.

## Scope

- **Adjacent terminals.** The wall pairs of `f(I)` have adjacent terminals. The definition in the
  paper allows this, but Flow Free game levels do not contain such pairs. The result says nothing
  about instances without adjacent terminals.
- **Uniqueness.** Game levels have a unique solution. The theorem concerns the general decision
  problem, not the variant with a promise of a unique solution.

## Building

Requirements: [elan](https://github.com/leanprover/elan). The toolchain (Lean 4.35.0) and
Mathlib (v4.35.0) are pinned in `lean-toolchain` and `lake-manifest.json`.

```
cd lean
lake exe cache get   # download precompiled Mathlib
lake build           # check the whole proof
lake env lean Axioms.lean
```

A successful `lake build` means that Lean has accepted every proof. After the Mathlib download,
the build took about 7 minutes on our machine.

## Structure of the proof (files)

| Part | Files | Main result |
|---|---|---|
| Definitions | `Defs` | `IsTouchlessSolution`, `IsZZSolution` |
| Reduction `f` | `Reduction` | `reduce`, `reduce_wf`, `reduce_size` |
| Lemma 1 (domino), Lemma 2 (isolation) | `Lemmas` | `domino`, `isolation` |
| Lemma 5 (local solutions) | `Lemma5Defs`, `LocalSolutions`, `LocalSound` | `lemma5_*`, `checkConfig_sound` |
| Forward direction: `I` solvable ⇒ `f(I)` solvable | `ZZFacts`, `ZZDirs`, `ForwardBasic`, `ForwardG1`, `ForwardDirs`, `ForwardMain` | `zz_to_touchless` |
| Lemma 3 (parity) | `BackBasic`, `BackDeg`, `BackLocal`, `BackParity`, `BackLemma3` | `lemma3`, `lemma3_color` |
| Lemma 4 (no excursion) | `ExcDefs`, `ExcData`, `ExcCases0`–`7`, `ExcAll`, `ExcCheck`, `BackClosure`, `BackBlock`, `BackExc` | `no_excursion` |
| Backward direction: `f(I)` solvable ⇒ `I` solvable | `BackPorts`, `BackPath` | `zz_of_touchless` |
| Main theorem | `Main` | `reduce_correct` |

`ExcData`, `ExcCases0`–`7`, `ExcAll` and `LocalSolutions` were generated by Python scripts.
Lean checks all generated data (`ExcCheck`, `LocalSound`), so the scripts need not be trusted.

## Figures

The two figures of this README are drawn directly from the Lean data (`Reduction.lean`,
`LocalSolutions.lean`) by `figures/draw_tiles.py`, which needs only Python 3:

```
cd lean
python figures/draw_tiles.py
```

The three tile figures of the paper (free tile straight and around a corner, terminal tile) are
drawn the same way by `figures/draw_paper_tiles.py`. It writes SVGs to `figures/paper/`, and with
PyMuPDF installed also the PDFs used in the paper:

```
cd lean
python figures/draw_paper_tiles.py
```

## Reference

A. Adcock, E. D. Demaine, M. L. Demaine, M. P. O'Brien, F. Reidl, F. Sánchez Villaamil,
B. D. Sullivan: *Zig-Zag Numberlink is NP-Complete*. Journal of Information Processing 23(3),
pp. 239–245, 2015. [arXiv:1410.5845](https://arxiv.org/abs/1410.5845)

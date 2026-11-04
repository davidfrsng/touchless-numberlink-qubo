# FlowFreeNP: Lean proof of NP-completeness

A Lean 4 proof that the Flow Free variant of the paper
*Formulation of the Flow Free problem as a Quadratic Unconstrained Binary Optimization problem*
is NP-hard. The proof reduces Zig-Zag Numberlink, which is NP-complete
(Adcock et al. 2015), to Flow Free.

The Flow Free variant requires both:

- **full coverage**: every cell of the grid lies on a path, and
- **no self-touching**: two adjacent cells of the same colour are consecutive on their path.

Zig-Zag Numberlink requires full coverage but allows self-touching.

## Main theorem

`FlowFreeNP/Main.lean`:

```lean
theorem reduce_correct (I : Instance) (hI : I.WF) :
    I.ZZSolvable ↔ (reduce I).FFSolvable
```

For every valid instance `I`, `I` has a Zig-Zag Numberlink solution if and only if the
constructed instance `f(I) = reduce I` has a Flow Free solution.

Two further facts about `f` (`FlowFreeNP/Reduction.lean`):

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
| `f(I)` has polynomial size | **Lean**: `reduce_size` |
| `f` runs in polynomial time | by inspection: `reduce` is a single pass over the `k` pairs and the `m·n` tiles (`Reduction.lean`, 5 lines) |
| Flow Free is in NP | (G1) and (G2) can be checked in polynomial time (solution verifier of the paper) |

Together: Flow Free in the variant of the paper is NP-complete.

## What a reader has to check

Lean checks every proof step. A reader only has to check three things.

### 1. The definitions: `FlowFreeNP/Defs.lean` (93 lines)

| Lean | Paper (Section 3) / thesis (Chapter 2) | Adcock et al. 2015 |
|---|---|---|
| `Adj` | Definition *Adjacency*: Manhattan distance 1 | Def. 3 (adjacent) |
| `Instance`, `InGrid`, `WF` | Definition *Flow Free Instance*: grid `M`, terminal pairs, all `2k` terminals distinct | Def. 1, Def. 2 |
| `reqDeg` | Definition *Degree*: `d_v = 1` for terminals, `2` otherwise | – |
| `IsFFSolution` | Definition *Graph-Based Solution*: total colouring with (G1) and (G2) | – |
| `IsZZSolution` | – | Def. 3 (path), Def. 4 (solution) |

`IsFFSolution col` has four fields:

- `term`: the terminals of pair `i` have colour `i` (the colouring extends the partial colouring),
- `range`: every grid cell has one of the `k` colours,
- `g1`: every grid cell has exactly `reqDeg v` equally coloured grid neighbours (G1),
- `g2`: two cells of the same colour are joined by a chain of adjacent cells of that colour (G2).

`IsZZSolution P` has six fields:

- `len`, `ends`: one path per pair, path `i` runs from `T_i` to `T_i'` (Def. 4 (i)),
- `chain`: consecutive cells of a path are adjacent (Def. 3),
- `inGrid`: paths stay in the grid,
- `nodup`: no cell occurs twice in all paths together, so paths are simple and disjoint,
- `cover`: every grid cell lies on a path; with `nodup` this is Def. 4 (ii).

Harmless differences in notation:

- coordinates and colours start at 0 instead of 1,
- `|a − b| = 1` is written as `a + 1 = b ∨ b + 1 = a`, since `ℕ` has no negative numbers,
- the terminal pairs form a list instead of a set; colour `i` is the position in the list,
- the thesis states (G2) as "every component of colour `i` contains both terminals"; with
  `term` this is equivalent to "colour class `i` is connected".

### 2. The statement of the main theorem: `FlowFreeNP/Main.lean` (18 lines)

### 3. The axioms

```
lake env lean Axioms.lean
```

prints the axioms the main theorem depends on:

- `propext`, `Classical.choice`, `Quot.sound`: the standard axioms of Lean and Mathlib,
- 96 axioms of the form `FlowFree.exc_<f>_<ab>_unsat._native.bv_decide.ax_1_16` (for example
  `FlowFree.exc_9_WN_unsat._native.bv_decide.ax_1_16`), one per SAT case of Lemma 4: filler
  colour `f` and port pair `ab` (see below).

There is no `sorry`.

## Trust in `bv_decide` (Lemma 4)

Lemma 4 consists of 96 finite colouring problems (16 filler colours × 6 port pairs). Each one
is proven unsatisfiable with the `bv_decide` tactic. The SAT solver CaDiCaL produces an LRAT
certificate, and a verified checker checks it. This checker runs as compiled code, not in the
Lean kernel. This is what the 96 `_native` axioms record. They add trust in the Lean compiler.
All other parts of the proof are checked by the kernel.

## Scope

- **Adjacent terminals.** The wall pairs of `f(I)` have adjacent terminals. The definition
  allows this, but Flow Free game levels do not contain such pairs. The result says nothing
  about instances without adjacent terminals.
- **Uniqueness.** Game levels have a unique solution. The theorem concerns the general
  decision problem, not the variant with a promise of uniqueness.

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

## Structure of the proof

| Part | Files | Main result |
|---|---|---|
| Definitions | `Defs` | `IsFFSolution`, `IsZZSolution` |
| Reduction `f` | `Reduction` | `reduce`, `reduce_wf`, `reduce_size` |
| Lemma 1 (domino), Lemma 2 (isolation) | `Lemmas` | `domino`, `isolation` |
| Lemma 5 (local solutions) | `Lemma5Defs`, `LocalSolutions`, `LocalSound` | `lemma5_*`, `checkConfig_sound` |
| Forward direction: `I` solvable ⇒ `f(I)` solvable | `ZZFacts`, `ZZDirs`, `ForwardBasic`, `ForwardG1`, `ForwardDirs`, `ForwardMain` | `zz_to_ff` |
| Lemma 3 (parity) | `BackBasic`, `BackDeg`, `BackLocal`, `BackParity`, `BackLemma3` | `lemma3` |
| Lemma 4 (no excursion) | `ExcDefs`, `ExcData`, `ExcCases0`–`7`, `ExcAll`, `ExcCheck`, `BackClosure`, `BackBlock`, `BackExc` | `no_excursion` |
| Backward direction: `f(I)` solvable ⇒ `I` solvable | `BackPorts`, `BackPath` | `zz_of_ff` |
| Main theorem | `Main` | `reduce_correct` |

`ExcData`, `ExcCases0`–`7`, `ExcAll` and `LocalSolutions` were generated by Python scripts.
Lean checks all generated data (`ExcCheck`, `LocalSound`), so the scripts need not be trusted.

## Reference

A. Adcock, E. D. Demaine, M. L. Demaine, M. P. O'Brien, F. Reidl, F. Sánchez Villaamil,
B. D. Sullivan: *Zig-Zag Numberlink is NP-Complete*. Journal of Information Processing 23(3),
pp. 239–245, 2015. [arXiv:1410.5845](https://arxiv.org/abs/1410.5845)

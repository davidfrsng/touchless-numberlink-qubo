import Mathlib.Logic.Relation
import Mathlib.Data.List.Basic
import Mathlib.Data.List.Chain
import Mathlib.Data.List.Nodup
import Mathlib.Tactic.Set
import Mathlib.Tactic.Linarith

/-!
# Touchless Numberlink and Zig-Zag Numberlink

Definitions follow Section 3 (Problem Definition) of the paper and Chapter 2 of the thesis.
A cell is a pair `(x, y)` of natural numbers, an instance has width `m`, height `n` and a list
of terminal pairs. The colour of a pair is its index in that list.
-/

namespace TouchlessNumberlink

/-- A cell `(x, y)` of the grid. -/
abbrev Cell := ℕ × ℕ

/-- Definition *Adjacency*: the cells have Manhattan distance 1. -/
def Adj (u v : Cell) : Prop :=
  (u.1 = v.1 ∧ (u.2 + 1 = v.2 ∨ v.2 + 1 = u.2)) ∨
  (u.2 = v.2 ∧ (u.1 + 1 = v.1 ∨ v.1 + 1 = u.1))

instance : DecidableRel Adj := fun u v => by unfold Adj; infer_instance

/-- A Touchless Numberlink (or Zig-Zag Numberlink) instance (Definition *Instance*). -/
structure Instance where
  /-- grid width -/
  m : ℕ
  /-- grid height -/
  n : ℕ
  /-- terminal pairs `(T_i, T_i')`; colour `i` is the index of the pair -/
  pairs : List (Cell × Cell)

namespace Instance

variable (I : Instance)

/-- The cell lies in the grid `M`. -/
def InGrid (v : Cell) : Prop := v.1 < I.m ∧ v.2 < I.n

instance : DecidablePred I.InGrid := fun v => by unfold InGrid; infer_instance

/-- All terminal cells `M_T`. -/
def terminals : List Cell := I.pairs.flatMap fun p => [p.1, p.2]

/-- Definition *Instance*: all terminals lie in the grid and the `2k` terminals are
pairwise distinct. -/
def WF : Prop := (∀ v ∈ I.terminals, I.InGrid v) ∧ I.terminals.Nodup

/-- The grid neighbours of `v` that lie in the grid. -/
def nbrs (v : Cell) : List Cell :=
  ([(v.1 + 1, v.2), (v.1, v.2 + 1)] ++
    (if 0 < v.1 then [(v.1 - 1, v.2)] else []) ++
    (if 0 < v.2 then [(v.1, v.2 - 1)] else [])).filter (fun u => decide (I.InGrid u))

/-- Definition *Degree*: required degree `d_v`, 1 for terminals, 2 for free cells. -/
def reqDeg (v : Cell) : ℕ := if v ∈ I.terminals then 1 else 2

/-- Definition *Graph-Based Solution*: a total colouring `col` that extends the partial
colouring of the terminals, with (G1) every cell has exactly its required number of
equally coloured neighbours, and (G2) every colour class is connected. -/
structure IsTouchlessSolution (col : Cell → ℕ) : Prop where
  term : ∀ i : Fin I.pairs.length, col (I.pairs.get i).1 = i ∧ col (I.pairs.get i).2 = i
  range : ∀ v, I.InGrid v → col v < I.pairs.length
  g1 : ∀ v, I.InGrid v → ((I.nbrs v).filter (fun u => decide (col u = col v))).length = I.reqDeg v
  g2 : ∀ u v, I.InGrid u → I.InGrid v → col u = col v →
    Relation.ReflTransGen
      (fun a b => I.InGrid a ∧ I.InGrid b ∧ Adj a b ∧ col a = col u ∧ col b = col u) u v

/-- Zig-Zag Numberlink solution (Adcock et al. 2015, Def. 1-4): one simple grid path per
terminal pair from `T_i` to `T_i'`, every cell on exactly one path; paths may touch themselves. -/
structure IsZZSolution (P : List (List Cell)) : Prop where
  len : P.length = I.pairs.length
  ends : ∀ (i : ℕ) (h₁ : i < P.length) (h₂ : i < I.pairs.length),
    P[i].head? = some (I.pairs[i]).1 ∧ P[i].getLast? = some (I.pairs[i]).2
  chain : ∀ p ∈ P, p.IsChain Adj
  inGrid : ∀ p ∈ P, ∀ v ∈ p, I.InGrid v
  /-- each path is simple and the paths are pairwise disjoint -/
  nodup : P.flatten.Nodup
  /-- the paths cover the whole grid -/
  cover : ∀ v, I.InGrid v → v ∈ P.flatten

/-- The instance has a Touchless Numberlink solution. -/
def TouchlessSolvable : Prop := ∃ col, I.IsTouchlessSolution col

/-- The instance has a Zig-Zag Numberlink solution. -/
def ZZSolvable : Prop := ∃ P, I.IsZZSolution P

end Instance

end TouchlessNumberlink

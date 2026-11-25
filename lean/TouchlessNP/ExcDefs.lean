import TouchlessNP.Lemma5Defs
import Std.Tactic.BVDecide

/-!
# Lemma 4 (no excursion): the SAT encoding

A free tile in which filler `f` leaves through the ports `a` and `b` would give a colouring of
the 145 region cells with the 16 filler colours (4-bit codes) such that
* filler terminals and the ports `a`, `b` carry their codes,
* every region cell has its required number of equally coloured region neighbours
  (1 for terminals and `a`, `b`, 2 otherwise),
* no 2x2 block is monochromatic,
* the `f`-components found by the cut loop of `flowfree_np/verify.py` are not entirely `f`.
`excFormula` evaluates these constraints; `bv_decide` shows that it is never true.
-/

namespace TouchlessNumberlink

/-- Data of one excursion case. Cells are region indices `0..144`. -/
structure ExcCase where
  /-- the filler that leaves the tile -/
  f : ℕ
  /-- the two ports it uses -/
  a : Dir
  b : Dir
  /-- cells with a fixed code -/
  fixed : List (ℕ × ℕ)
  /-- (cell, required degree, region neighbours) -/
  deg : List (ℕ × ℕ × List ℕ)
  /-- cut sets that are not entirely `f` -/
  cuts : List (List ℕ)

/-- Exactly `r` of the Booleans are true. -/
def exactlyB : ℕ → List Bool → Bool
  | 0, [] => true
  | _ + 1, [] => false
  | 0, b :: bs => !b && exactlyB 0 bs
  | r + 1, b :: bs => (b && exactlyB r bs) || (!b && exactlyB (r + 1) bs)

/-- Constraint of a 2x2 block `[i, j, k, l]`: not monochromatic. -/
def blockOK (cv : ℕ → BitVec 4) : List ℕ → Bool
  | [i, j, k, l] => !(cv j == cv i && cv k == cv i && cv l == cv i)
  | _ => true

/-- All constraints of an excursion case for the codes `cv`. -/
def excFormula (blocks : List (List ℕ)) (C : ExcCase) (cv : ℕ → BitVec 4) : Bool :=
  C.fixed.all (fun p => cv p.1 == BitVec.ofNat 4 p.2) &&
  C.deg.all (fun t => exactlyB t.2.1 (t.2.2.map fun j => cv j == cv t.1)) &&
  blocks.all (blockOK cv) &&
  C.cuts.all (fun l => !(l.all fun j => cv j == BitVec.ofNat 4 C.f))

end TouchlessNumberlink

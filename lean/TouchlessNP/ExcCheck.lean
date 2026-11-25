import TouchlessNP.ExcData
import TouchlessNP.BackClosure

/-!
# Lemma 4: the case data describes the tile

Kernel-checked facts that connect the generated data of the 96 excursion cases with the tile
geometry: neighbour lists, required degrees, fixed codes, 2x2 blocks and the side conditions of
the cuts.
-/

set_option maxRecDepth 100000

namespace TouchlessNumberlink

/-- The region cell with index `i`. -/
def cellAt (i : ℕ) : Cell := regionCells.getD i (0, 0)

/-- Index of a region cell. -/
def idxR (w : Cell) : ℕ := regionCells.idxOf w

/-- Required local degree in an excursion case. -/
def reqF (C : ExcCase) (w : Cell) : ℕ :=
  if localTerms.contains w || w == C.a.port || w == C.b.port then 1 else 2

/-- Region neighbours of a cell, in direction order. -/
def regNbrs (w : Cell) : List Cell :=
  (allDirs.filterMap fun d => nbDir d w).filter fun u => regionLocal.contains u

/-- A fixed code is the code of a filler terminal or of a used port. -/
def fixedOK (C : ExcCase) (p : ℕ × ℕ) : Bool :=
  p.1 < 145 && (
    (match fillPairs[p.2]? with
      | some q => cellAt p.1 == q.1 || cellAt p.1 == q.2
      | none => false) ||
    ((cellAt p.1 == C.a.port || cellAt p.1 == C.b.port) && p.2 == C.f))

/-- Side conditions of a cut: inside the region, each cell has its required degree inside the
cut, and either both used ports are outside the cut, or both ports are inside and the first
terminal of `f` is outside. -/
def cutOK (C : ExcCase) (l : List ℕ) : Bool :=
  let K := l.map cellAt
  !l.isEmpty && l.all (· < 145) &&
  K.all (fun w => ((regNbrs w).filter fun u => K.contains u).length == reqF C w) &&
  ((!K.contains C.a.port && !K.contains C.b.port) ||
    (K.contains C.a.port && K.contains C.b.port && match fillPairs[C.f]? with
      | some q => !K.contains q.1
      | none => false))

/-- All side conditions of one case. -/
def caseOK (C : ExcCase) : Bool :=
  C.f < 16 && C.a != C.b && C.fixed.all (fixedOK C) &&
  C.deg == (List.range 145).map (fun i => (i, reqF C (cellAt i), (regNbrs (cellAt i)).map idxR)) &&
  C.cuts.all (cutOK C)

theorem regionCells_spec : regionCells.Nodup ∧ regionCells.length = 145 ∧
    ∀ w, w ∈ regionCells ↔ w ∈ regionLocal := by
  refine ⟨by decide +kernel, by decide +kernel, ?_⟩
  intro w
  constructor
  · intro h
    have : regionCells.all (fun w => regionLocal.contains w) = true := by decide +kernel
    simpa using List.all_eq_true.1 this w h
  · intro h
    have : regionLocal.all (fun w => regionCells.contains w) = true := by decide +kernel
    simpa using List.all_eq_true.1 this w h

/-- A block `[i, j, k, l]` is a 2x2 block of region cells. -/
def blockShapeOK : List ℕ → Bool
  | [i, j, k, l] =>
    let v := cellAt i
    i < 145 && j < 145 && k < 145 && l < 145 &&
    cellAt j == (v.1 + 1, v.2) && cellAt k == (v.1, v.2 + 1) && cellAt l == (v.1 + 1, v.2 + 1)
  | _ => false

theorem blocks_ok : regionBlocks.all blockShapeOK = true := by decide +kernel

theorem cases_ok : excCases.all caseOK = true := by decide +kernel

/-- Every filler and every pair of distinct ports has a case. -/
theorem cases_cover : (List.range 16).all (fun j => allDirs.all fun a => allDirs.all fun b =>
    a == b || excCases.any (fun C => C.f == j &&
      ((C.a == a && C.b == b) || (C.a == b && C.b == a)))) = true := by
  decide +kernel

end TouchlessNumberlink

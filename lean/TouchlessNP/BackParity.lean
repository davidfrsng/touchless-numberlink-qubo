import TouchlessNP.BackLocal
import Mathlib.Algebra.BigOperators.Group.Finset.Basic
import Mathlib.Algebra.BigOperators.Group.Finset.Sigma
import Mathlib.Algebra.BigOperators.Group.Finset.Piecewise

/-!
# Backward direction, part 4: double counting of equally coloured edges

Every equally coloured edge inside a region joins a cell of even and a cell of odd checkerboard
parity, so the degree sums over even and over odd cells agree.
-/

set_option linter.constructorNameAsVariable false
set_option maxRecDepth 20000

namespace TouchlessNumberlink

open Relation

variable {I : Instance} {col : Cell → ℕ}

/-- Checkerboard parity of a local cell. -/
def evenC (w : Cell) : Bool := (w.1 + w.2) % 2 == 0

/-- Odd checkerboard parity. -/
def oddC (w : Cell) : Bool := !evenC w

lemma nbDir_adj {d : Dir} {w w' : Cell} (h : nbDir d w = some w') : Adj w w' := by
  rcases w with ⟨x, y⟩
  cases d <;> simp only [nbDir, Option.some.injEq] at h
  · subst h; simp [Adj]
  · subst h; simp [Adj]
  · split at h
    · simp only [Option.some.injEq] at h; subst h; unfold Adj; dsimp only; omega
    · simp at h
  · split at h
    · simp only [Option.some.injEq] at h; subst h; unfold Adj; dsimp only; omega
    · simp at h

lemma nbDir_opp {d : Dir} {w w' : Cell} (h : nbDir d w = some w') : nbDir d.opp w' = some w := by
  rcases w with ⟨x, y⟩
  cases d
  · simp only [nbDir, Option.some.injEq] at h; subst h; simp [nbDir, Dir.opp]
  · simp only [nbDir, Option.some.injEq] at h; subst h; simp [nbDir, Dir.opp]
  · by_cases hx : 0 < x
    · simp only [nbDir, hx, if_true, Option.some.injEq] at h; subst h
      show some (x - 1 + 1, y) = some (x, y)
      rw [Nat.sub_add_cancel hx]
    · simp [nbDir, hx] at h
  · by_cases hy : 0 < y
    · simp only [nbDir, hy, if_true, Option.some.injEq] at h; subst h
      show some (x, y - 1 + 1) = some (x, y)
      rw [Nat.sub_add_cancel hy]
    · simp [nbDir, hy] at h

lemma evenC_of_adj {w w' : Cell} (h : Adj w w') : evenC w' = !evenC w := by
  rcases w with ⟨x, y⟩
  rcases w' with ⟨x', y'⟩
  simp only [Adj] at h
  simp only [evenC]
  rcases Nat.mod_two_eq_zero_or_one (x + y) with h1 | h1 <;>
    rcases Nat.mod_two_eq_zero_or_one (x' + y') with h2 | h2 <;> simp [h1, h2] <;> omega

/-- The partner of a directed edge `(w, d)`: the other end with the opposite direction. -/
def partner (e : Cell × Dir) : Cell × Dir := ((nbDir e.2 e.1).getD e.1, e.2.opp)

lemma Dir.opp_opp (d : Dir) : d.opp.opp = d := by cases d <;> rfl

open Classical in
/-- Directed equally coloured edges inside the region of tile `t`, starting in `Q`. -/
noncomputable def edgesQ (col : Cell → ℕ) (t : Cell) (Q : Cell → Bool) : Finset (Cell × Dir) :=
  (regionLocal.toFinset ×ˢ allDirs.toFinset).filter (fun e => Q e.1 = true ∧ LPt col t e.1 e.2)

lemma mem_allDirs (d : Dir) : d ∈ allDirs := by cases d <;> simp [allDirs]

lemma allDirs_nodup : allDirs.Nodup := by decide

/-- Partners of edges are edges, partnering is an involution and flips the parity. -/
lemma partner_spec {t : Cell} {Q : Cell → Bool}
    (hQ : ∀ w w', Q w = true → col (shift t.1 t.2 w') = col (shift t.1 t.2 w) → Q w' = true)
    {e : Cell × Dir} (he : e ∈ edgesQ col t Q) :
    partner e ∈ edgesQ col t Q ∧ partner (partner e) = e ∧ evenC (partner e).1 = !evenC e.1 := by
  classical
  rcases e with ⟨w, d⟩
  simp only [edgesQ, Finset.mem_filter, Finset.mem_product, List.mem_toFinset] at he
  obtain ⟨⟨hw, -⟩, hQw, w', hw', hR, hc⟩ := he
  have hp : partner (w, d) = (w', d.opp) := by simp [partner, hw']
  rw [hp]
  refine ⟨?_, ?_, evenC_of_adj (nbDir_adj hw')⟩
  · simp only [edgesQ, Finset.mem_filter, Finset.mem_product, List.mem_toFinset]
    exact ⟨⟨hR, mem_allDirs _⟩, hQ w w' hQw hc, w, nbDir_opp hw', hw, hc.symm⟩
  · simp [partner, nbDir_opp hw', Dir.opp_opp]

open Classical in
/-- **Double counting**: as many edges start in even cells as in odd cells. -/
lemma card_even_odd {t : Cell} {Q : Cell → Bool}
    (hQ : ∀ w w', Q w = true → col (shift t.1 t.2 w') = col (shift t.1 t.2 w) → Q w' = true) :
    ((edgesQ col t Q).filter (fun e => evenC e.1 = true)).card =
      ((edgesQ col t Q).filter (fun e => oddC e.1 = true)).card := by
  refine Finset.card_bij' (fun e _ => partner e) (fun e _ => partner e) ?_ ?_ ?_ ?_
  · intro e he
    obtain ⟨he1, he2⟩ := Finset.mem_filter.1 he
    have := partner_spec hQ he1
    refine Finset.mem_filter.2 ⟨this.1, ?_⟩
    rw [oddC, this.2.2, he2]; rfl
  · intro e he
    obtain ⟨he1, he2⟩ := Finset.mem_filter.1 he
    have := partner_spec hQ he1
    refine Finset.mem_filter.2 ⟨this.1, ?_⟩
    rw [this.2.2]; exact he2
  · intro e he
    exact (partner_spec hQ (Finset.mem_filter.1 he).1).2.1
  · intro e he
    exact (partner_spec hQ (Finset.mem_filter.1 he).1).2.1

open Classical in
lemma degL_eq_card (t w : Cell) :
    degL col t w = (allDirs.toFinset.filter (fun d => LPt col t w d)).card := by
  unfold degL
  rw [← List.toFinset_card_of_nodup (allDirs_nodup.filter _), List.toFinset_filter]
  simp

open Classical in
/-- Edges starting in cells with property `P` are counted by the degrees of these cells. -/
lemma card_edges_filter (t : Cell) (Q P : Cell → Bool) :
    ((edgesQ col t Q).filter (fun e => P e.1 = true)).card =
      ∑ w ∈ regionLocal.toFinset.filter (fun w => Q w = true ∧ P w = true), degL col t w := by
  have : (edgesQ col t Q).filter (fun e => P e.1 = true) =
      ((regionLocal.toFinset.filter (fun w => Q w = true ∧ P w = true)) ×ˢ allDirs.toFinset).filter
        (fun e => LPt col t e.1 e.2) := by
    ext e
    simp only [edgesQ, Finset.mem_filter, Finset.mem_product]
    tauto
  rw [this, Finset.card_filter, Finset.sum_product]
  refine Finset.sum_congr rfl fun w _ => ?_
  rw [degL_eq_card, Finset.card_filter]

end TouchlessNumberlink

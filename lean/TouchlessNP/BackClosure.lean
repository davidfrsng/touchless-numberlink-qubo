import TouchlessNP.BackLemma3

/-!
# Backward direction, part 6: closure, crossing and 2x2 blocks
-/

set_option linter.constructorNameAsVariable false

namespace TouchlessNumberlink

open Relation

variable {I : Instance} {col : Cell → ℕ}

/-- The global neighbour of a cell in direction `d` is the shifted local neighbour, if that
local neighbour lies in the tile. -/
lemma nbDir_shift {z w' : Cell} {d : Dir} (h : nbDir d (loc z) = some w')
    (hw : w'.1 < 13 ∧ w'.2 < 13) :
    nbDir d z = some (shift (tileOf z).1 (tileOf z).2 w') := by
  obtain ⟨hl1, hl2⟩ := loc_lt' z
  rcases w' with ⟨x', y'⟩
  cases d
  · simp only [nbDir, Option.some.injEq, Prod.mk.injEq] at h ⊢
    simp only [shift, tileOf, loc, K, Prod.mk.injEq] at h hw ⊢; omega
  · simp only [nbDir, Option.some.injEq, Prod.mk.injEq] at h ⊢
    simp only [shift, tileOf, loc, K, Prod.mk.injEq] at h hw ⊢; omega
  · simp only [nbDir] at h ⊢
    split at h
    · rename_i hx
      have hz : 0 < z.1 := by simp only [loc, K] at hx; omega
      rw [if_pos hz]
      simp only [Option.some.injEq, Prod.mk.injEq] at h ⊢
      simp only [shift, tileOf, loc, K, Prod.mk.injEq] at h hw hx ⊢; omega
    · simp at h
  · simp only [nbDir] at h ⊢
    split at h
    · rename_i hy
      have hz : 0 < z.2 := by simp only [loc, K] at hy; omega
      rw [if_pos hz]
      simp only [Option.some.injEq, Prod.mk.injEq] at h ⊢
      simp only [shift, tileOf, loc, K, Prod.mk.injEq] at h hw hy ⊢; omega
    · simp at h

lemma exists_dir {z z' : Cell} (h : Adj z z') : ∃ d, nbDir d z = some z' :=
  ⟨dirOf z z', nbDir_dirOf h⟩

section
variable (hwf : I.WF) (hs : (reduce I).IsTouchlessSolution col)
include hwf hs

omit hwf in
/-- **Closure.** A set that contains a cell of colour `c` and is closed under equally coloured
neighbours contains all cells of colour `c` (by (G2)). -/
lemma closure_of_closed {c : ℕ} {C : Cell → Prop} {x : Cell} (hx : C x)
    (hxg : (reduce I).InGrid x) (hcx : col x = c)
    (hclosed : ∀ z z', C z → (reduce I).InGrid z → (reduce I).InGrid z' → Adj z z' →
      col z = c → col z' = c → C z')
    {y : Cell} (hyg : (reduce I).InGrid y) (hcy : col y = c) : C y := by
  have h := hs.g2 x y hxg hyg (hcx.trans hcy.symm)
  clear hyg hcy
  induction h with
  | refl => exact hx
  | tail _ hab ih =>
    obtain ⟨ha, hb, hadj, hca, hcb⟩ := hab
    exact hclosed _ _ ih ha hb hadj (hca.trans hcx) (hcb.trans hcx)

/-- A same-coloured neighbour of a region cell lies in the same tile, or the cell is an active
port of its tile with this colour. -/
lemma same_nbr_cases {z z' : Cell} (hz : (reduce I).InGrid z) (hzR : loc z ∉ wallCells)
    (hz' : (reduce I).InGrid z') (hadj : Adj z z') (hc : col z' = col z) :
    tileOf z' = tileOf z ∨
      ∃ d, loc z = d.port ∧ Active I col (tileOf z) d := by
  obtain ⟨d, hd⟩ := exists_dir hadj
  have hG : GPb I col d z := ⟨z', hd, hz', hc⟩
  have key : GPb I col d z ↔ LPt col (tileOf z) (loc z) d ∨ CPt I col (tileOf z) (loc z) d := by
    cases d
    exacts [dirB_E hwf hs hz hzR, dirB_S hwf hs hz hzR, dirB_W hwf hs hz hzR,
      dirB_N hwf hs hz hzR]
  rcases key.1 hG with ⟨w', hw', hR, -⟩ | ⟨hp, hA⟩
  · left
    have hwl := mem_allLocal.1 (mem_regionLocal.1 hR).1
    rw [nbDir_shift hw' hwl, Option.some.injEq] at hd
    rw [← hd, tileOf_shift hwl]
  · exact Or.inr ⟨d, hp, hA⟩

/-- **Crossing.** If a colour occurs in the region of tile `s` and outside tile `s`, then some
active port of `s` has this colour. -/
lemma cross_port {s x y : Cell} (hxg : (reduce I).InGrid x) (hxs : tileOf x = s)
    (hxR : loc x ∉ wallCells) (hyg : (reduce I).InGrid y) (hys : tileOf y ≠ s)
    (hcy : col y = col x) :
    ∃ d, Active I col s d ∧ col (shift s.1 s.2 d.port) = col x := by
  by_contra hno
  push_neg at hno
  have hC := closure_of_closed hs (C := fun z => tileOf z = s ∧ loc z ∉ wallCells)
    ⟨hxs, hxR⟩ hxg rfl ?_ hyg hcy
  · exact hys hC.1
  · intro z z' ⟨hzs, hzR⟩ hz hz' hadj hcz hcz'
    have hz'R := region_of_same hwf hs hz' hz hzR (hcz'.trans hcz.symm)
    rcases same_nbr_cases hwf hs hz hzR hz' hadj (hcz'.trans hcz.symm) with h | ⟨d, hp, hA⟩
    · exact ⟨h.trans hzs, hz'R⟩
    · exfalso
      rw [hzs] at hA
      have : shift s.1 s.2 d.port = z := by
        rw [← hp, ← hzs]; exact shift_tileOf_loc z
      exact hno d hA (by rw [this, hcz])

end

end TouchlessNumberlink

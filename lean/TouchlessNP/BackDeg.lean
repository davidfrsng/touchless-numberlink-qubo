import TouchlessNP.BackBasic

/-!
# Backward direction, part 2: active ports and the local degree of region cells
-/

namespace TouchlessNumberlink

open Relation

variable {I : Instance} {col : Cell → ℕ}

/-- Port `d` of tile `t` is *active*: the facing port of the neighbouring tile has its colour. -/
def Active (I : Instance) (col : Cell → ℕ) (t : Cell) (d : Dir) : Prop :=
  ∃ t', nbDir d t = some t' ∧ I.InGrid t' ∧
    col (shift t.1 t.2 d.port) = col (shift t'.1 t'.2 d.opp.port)

/-- Global equally coloured neighbour in direction `d`. -/
def GPb (I : Instance) (col : Cell → ℕ) (d : Dir) (v : Cell) : Prop :=
  ∃ u, nbDir d v = some u ∧ (reduce I).InGrid u ∧ col u = col v

/-- Equally coloured region neighbour of the local cell `w` of tile `t` in direction `d`. -/
def LPt (col : Cell → ℕ) (t : Cell) (w : Cell) (d : Dir) : Prop :=
  ∃ w', nbDir d w = some w' ∧ w' ∈ regionLocal ∧ col (shift t.1 t.2 w') = col (shift t.1 t.2 w)

/-- Crossing through the active port of side `d`. -/
def CPt (I : Instance) (col : Cell → ℕ) (t : Cell) (w : Cell) (d : Dir) : Prop :=
  w = d.port ∧ Active I col t d

section
variable (hwf : I.WF) (hs : (reduce I).IsTouchlessSolution col)
include hwf hs

lemma dirB_E {v : Cell} (hv : (reduce I).InGrid v) (hvR : loc v ∉ wallCells) :
    GPb I col .E v ↔ LPt col (tileOf v) (loc v) .E ∨ CPt I col (tileOf v) (loc v) .E := by
  obtain ⟨hl1, hl2⟩ := loc_lt' v
  have hv' : v = shift (tileOf v).1 (tileOf v).2 (loc v) := (shift_tileOf_loc v).symm
  simp only [GPb, LPt, CPt, nbDir, Option.some.injEq, exists_eq_left']
  by_cases hw : (loc v).1 < 12
  · have htile : tileOf (v.1 + 1, v.2) = tileOf v := by
      simp only [tileOf, loc, K, Prod.mk.injEq, and_true, true_and] at hw ⊢; omega
    have hloc : loc (v.1 + 1, v.2) = ((loc v).1 + 1, (loc v).2) := by
      simp only [loc, K, Prod.mk.injEq, and_true, true_and] at hw ⊢; omega
    have hu : (reduce I).InGrid (v.1 + 1, v.2) := reduce_inGrid.2 (htile ▸ reduce_inGrid.1 hv)
    have hsu : shift (tileOf v).1 (tileOf v).2 ((loc v).1 + 1, (loc v).2) = (v.1 + 1, v.2) := by
      rw [← hloc, ← htile]; exact shift_tileOf_loc _
    rw [hsu, ← hv']
    have hnC : ¬ loc v = Dir.E.port := fun h => by rw [h] at hw; simp [Dir.port] at hw
    constructor
    · rintro ⟨-, h⟩
      left
      refine ⟨mem_regionLocal.2 ⟨mem_allLocal.2 ⟨by omega, by omega⟩, ?_⟩, h⟩
      have := region_of_same hwf hs hu hv hvR h
      rwa [hloc] at this
    · rintro (⟨-, h⟩ | ⟨h, -⟩)
      · exact ⟨hu, h⟩
      · exact absurd h hnC
  · have hw12 : (loc v).1 = 12 := by omega
    have htile : tileOf (v.1 + 1, v.2) = ((tileOf v).1 + 1, (tileOf v).2) := by
      simp only [tileOf, loc, K, Prod.mk.injEq, and_true, true_and] at hw12 ⊢; omega
    have hloc : loc (v.1 + 1, v.2) = (0, (loc v).2) := by
      simp only [loc, K, Prod.mk.injEq, and_true, true_and] at hw12 ⊢; omega
    have hne : tileOf (v.1 + 1, v.2) ≠ tileOf v := by
      rw [htile]; intro h; have := congrArg Prod.fst h; simp only at this; omega
    have hnL : ¬ ((loc v).1 + 1, (loc v).2) ∈ regionLocal := by
      intro h; have := (mem_allLocal.1 (mem_regionLocal.1 h).1).1; simp only at this; omega
    have hadj : Adj v (v.1 + 1, v.2) := by simp [Adj]
    have e2 : shift ((tileOf v).1 + 1) (tileOf v).2 (0, (loc v).2) = (v.1 + 1, v.2) := by
      have := shift_tileOf_loc (v.1 + 1, v.2); rw [htile, hloc] at this; exact this
    constructor
    · rintro ⟨hu, h⟩
      right
      have huR := region_of_same hwf hs hu hv hvR h
      rcases isolation hadj hne.symm hvR huR with ⟨h1, -⟩ | ⟨h1, -⟩ | ⟨h1, -⟩ | ⟨h1, -⟩
      · have h6 : (loc v).2 = 6 := by rw [h1]
        have e1 : shift (tileOf v).1 (tileOf v).2 Dir.E.port = v := by
          rw [show Dir.E.port = loc v from h1.symm]; exact shift_tileOf_loc v
        refine ⟨h1, _, rfl, ?_, ?_⟩
        · rw [← htile]; exact reduce_inGrid.1 hu
        · dsimp only
          simp only [Dir.opp, Dir.port]
          rw [h6] at e2
          simp only [Dir.port] at e1
          rw [e1, e2]
          exact h.symm
      all_goals (rw [h1] at hw12; simp at hw12)
    · rintro (⟨h, -⟩ | ⟨hport, t', ht', hgt', hc⟩)
      · exact absurd h hnL
      · simp only [nbDir, Option.some.injEq] at ht'
        subst ht'
        have hu : (reduce I).InGrid (v.1 + 1, v.2) := reduce_inGrid.2 (by rw [htile]; exact hgt')
        refine ⟨hu, ?_⟩
        have h6 : (loc v).2 = 6 := by rw [hport]; rfl
        have e1 : shift (tileOf v).1 (tileOf v).2 Dir.E.port = v := by
          rw [← hport]; exact shift_tileOf_loc v
        rw [h6] at e2
        dsimp only at hc
        simp only [Dir.opp, Dir.port] at hc e1
        rw [e1, e2] at hc
        exact hc.symm

lemma dirB_S {v : Cell} (hv : (reduce I).InGrid v) (hvR : loc v ∉ wallCells) :
    GPb I col .S v ↔ LPt col (tileOf v) (loc v) .S ∨ CPt I col (tileOf v) (loc v) .S := by
  obtain ⟨hl1, hl2⟩ := loc_lt' v
  have hv' : v = shift (tileOf v).1 (tileOf v).2 (loc v) := (shift_tileOf_loc v).symm
  simp only [GPb, LPt, CPt, nbDir, Option.some.injEq, exists_eq_left']
  by_cases hw : (loc v).2 < 12
  · have htile : tileOf (v.1, v.2 + 1) = tileOf v := by
      simp only [tileOf, loc, K, Prod.mk.injEq, and_true, true_and] at hw ⊢; omega
    have hloc : loc (v.1, v.2 + 1) = ((loc v).1, (loc v).2 + 1) := by
      simp only [loc, K, Prod.mk.injEq, and_true, true_and] at hw ⊢; omega
    have hu : (reduce I).InGrid (v.1, v.2 + 1) := reduce_inGrid.2 (htile ▸ reduce_inGrid.1 hv)
    have hsu : shift (tileOf v).1 (tileOf v).2 ((loc v).1, (loc v).2 + 1) = (v.1, v.2 + 1) := by
      rw [← hloc, ← htile]; exact shift_tileOf_loc _
    rw [hsu, ← hv']
    have hnC : ¬ loc v = Dir.S.port := fun h => by rw [h] at hw; simp [Dir.port] at hw
    constructor
    · rintro ⟨-, h⟩
      left
      refine ⟨mem_regionLocal.2 ⟨mem_allLocal.2 ⟨by omega, by omega⟩, ?_⟩, h⟩
      have := region_of_same hwf hs hu hv hvR h
      rwa [hloc] at this
    · rintro (⟨-, h⟩ | ⟨h, -⟩)
      · exact ⟨hu, h⟩
      · exact absurd h hnC
  · have hw12 : (loc v).2 = 12 := by omega
    have htile : tileOf (v.1, v.2 + 1) = ((tileOf v).1, (tileOf v).2 + 1) := by
      simp only [tileOf, loc, K, Prod.mk.injEq, and_true, true_and] at hw12 ⊢; omega
    have hloc : loc (v.1, v.2 + 1) = ((loc v).1, 0) := by
      simp only [loc, K, Prod.mk.injEq, and_true, true_and] at hw12 ⊢; omega
    have hne : tileOf (v.1, v.2 + 1) ≠ tileOf v := by
      rw [htile]; intro h; have := congrArg Prod.snd h; simp only at this; omega
    have hnL : ¬ ((loc v).1, (loc v).2 + 1) ∈ regionLocal := by
      intro h; have := (mem_allLocal.1 (mem_regionLocal.1 h).1).2; simp only at this; omega
    have hadj : Adj v (v.1, v.2 + 1) := by simp [Adj]
    have e2 : shift (tileOf v).1 ((tileOf v).2 + 1) ((loc v).1, 0) = (v.1, v.2 + 1) := by
      have := shift_tileOf_loc (v.1, v.2 + 1); rw [htile, hloc] at this; exact this
    constructor
    · rintro ⟨hu, h⟩
      right
      have huR := region_of_same hwf hs hu hv hvR h
      have hport : loc v = Dir.S.port := by
        rcases isolation hadj hne.symm hvR huR with ⟨h1, -⟩ | ⟨h1, -⟩ | ⟨h1, -⟩ | ⟨h1, -⟩ <;>
          rw [h1] at hw12 ⊢ <;> first | rfl | (simp at hw12)
      have h6 : (loc v).1 = 6 := by rw [hport]; rfl
      have e1 : shift (tileOf v).1 (tileOf v).2 Dir.S.port = v := by
        rw [← hport]; exact shift_tileOf_loc v
      refine ⟨hport, _, rfl, ?_, ?_⟩
      · rw [← htile]; exact reduce_inGrid.1 hu
      · dsimp only
        simp only [Dir.opp, Dir.port] at e1 ⊢
        rw [h6] at e2
        rw [e1, e2]
        exact h.symm
    · rintro (⟨h, -⟩ | ⟨hport, t', ht', hgt', hc⟩)
      · exact absurd h hnL
      · simp only [nbDir, Option.some.injEq] at ht'
        subst ht'
        have hu : (reduce I).InGrid (v.1, v.2 + 1) := reduce_inGrid.2 (by rw [htile]; exact hgt')
        refine ⟨hu, ?_⟩
        have h6 : (loc v).1 = 6 := by rw [hport]; rfl
        have e1 : shift (tileOf v).1 (tileOf v).2 Dir.S.port = v := by
          rw [← hport]; exact shift_tileOf_loc v
        rw [h6] at e2
        dsimp only at hc
        simp only [Dir.opp, Dir.port] at hc e1
        rw [e1, e2] at hc
        exact hc.symm

lemma dirB_W {v : Cell} (hv : (reduce I).InGrid v) (hvR : loc v ∉ wallCells) :
    GPb I col .W v ↔ LPt col (tileOf v) (loc v) .W ∨ CPt I col (tileOf v) (loc v) .W := by
  obtain ⟨hl1, hl2⟩ := loc_lt' v
  have hv' : v = shift (tileOf v).1 (tileOf v).2 (loc v) := (shift_tileOf_loc v).symm
  by_cases hw : 0 < (loc v).1
  · have hv1 : 0 < v.1 := by simp only [loc, K] at hw; omega
    simp only [GPb, LPt, CPt, nbDir, hv1, hw, if_true, Option.some.injEq, exists_eq_left']
    have htile : tileOf (v.1 - 1, v.2) = tileOf v := by
      simp only [tileOf, loc, K, Prod.mk.injEq, and_true, true_and] at hw ⊢; omega
    have hloc : loc (v.1 - 1, v.2) = ((loc v).1 - 1, (loc v).2) := by
      simp only [loc, K, Prod.mk.injEq, and_true, true_and] at hw ⊢; omega
    have hu : (reduce I).InGrid (v.1 - 1, v.2) := reduce_inGrid.2 (htile ▸ reduce_inGrid.1 hv)
    have hsu : shift (tileOf v).1 (tileOf v).2 ((loc v).1 - 1, (loc v).2) = (v.1 - 1, v.2) := by
      rw [← hloc, ← htile]; exact shift_tileOf_loc _
    rw [hsu, ← hv']
    have hnC : ¬ loc v = Dir.W.port := fun h => by rw [h] at hw; simp [Dir.port] at hw
    constructor
    · rintro ⟨-, h⟩
      left
      refine ⟨mem_regionLocal.2 ⟨mem_allLocal.2 ⟨by omega, by omega⟩, ?_⟩, h⟩
      have := region_of_same hwf hs hu hv hvR h
      rwa [hloc] at this
    · rintro (⟨-, h⟩ | ⟨h, -⟩)
      · exact ⟨hu, h⟩
      · exact absurd h hnC
  · have hw0 : (loc v).1 = 0 := by omega
    have hLP : ¬ ∃ w', nbDir .W (loc v) = some w' ∧ w' ∈ regionLocal ∧
        col (shift (tileOf v).1 (tileOf v).2 w') = col (shift (tileOf v).1 (tileOf v).2 (loc v)) := by
      simp [nbDir, hw0]
    by_cases hv1 : 0 < v.1
    · have ht1 : 0 < (tileOf v).1 := by simp only [tileOf, loc, K] at hw0 ⊢; omega
      simp only [GPb, CPt, nbDir, hv1, if_true, Option.some.injEq, exists_eq_left']
      simp only [LPt]
      have htile : tileOf (v.1 - 1, v.2) = ((tileOf v).1 - 1, (tileOf v).2) := by
        simp only [tileOf, loc, K, Prod.mk.injEq, and_true, true_and] at hw0 ⊢; omega
      have hloc : loc (v.1 - 1, v.2) = (12, (loc v).2) := by
        simp only [loc, K, Prod.mk.injEq, and_true, true_and] at hw0 ⊢; omega
      have hne : tileOf (v.1 - 1, v.2) ≠ tileOf v := by
        rw [htile]; intro h; have := congrArg Prod.fst h; simp only at this; omega
      have hadj : Adj v (v.1 - 1, v.2) := by unfold Adj; dsimp only; omega
      have e2 : shift ((tileOf v).1 - 1) (tileOf v).2 (12, (loc v).2) = (v.1 - 1, v.2) := by
        have := shift_tileOf_loc (v.1 - 1, v.2); rw [htile, hloc] at this; exact this
      have hnb : nbDir .W (tileOf v) = some ((tileOf v).1 - 1, (tileOf v).2) := by
        simp [nbDir, ht1]
      constructor
      · rintro ⟨hu, h⟩
        right
        have huR := region_of_same hwf hs hu hv hvR h
        have hport : loc v = Dir.W.port := by
          rcases isolation hadj hne.symm hvR huR with ⟨h1, -⟩ | ⟨h1, -⟩ | ⟨h1, -⟩ | ⟨h1, -⟩ <;>
            rw [h1] at hw0 ⊢ <;> first | rfl | (simp at hw0)
        have h6 : (loc v).2 = 6 := by rw [hport]; rfl
        have e1 : shift (tileOf v).1 (tileOf v).2 Dir.W.port = v := by
          rw [← hport]; exact shift_tileOf_loc v
        refine ⟨hport, _, hnb, ?_, ?_⟩
        · rw [← htile]; exact reduce_inGrid.1 hu
        · dsimp only
          simp only [Dir.opp, Dir.port] at e1 ⊢
          rw [h6] at e2
          rw [e1, e2]
          exact h.symm
      · rintro (h | ⟨hport, t', ht', hgt', hc⟩)
        · exact absurd h hLP
        · rw [hnb, Option.some.injEq] at ht'
          subst ht'
          have hu : (reduce I).InGrid (v.1 - 1, v.2) :=
            reduce_inGrid.2 (by rw [htile]; exact hgt')
          refine ⟨hu, ?_⟩
          have h6 : (loc v).2 = 6 := by rw [hport]; rfl
          have e1 : shift (tileOf v).1 (tileOf v).2 Dir.W.port = v := by
            rw [← hport]; exact shift_tileOf_loc v
          rw [h6] at e2
          dsimp only at hc
          simp only [Dir.opp, Dir.port] at hc e1
          rw [e1, e2] at hc
          exact hc.symm
    · have ht0 : (tileOf v).1 = 0 := by simp only [tileOf, K]; omega
      simp only [GPb, CPt, nbDir, hv1, if_false, reduceCtorEq, false_and, exists_false, false_iff,
        not_or]
      refine ⟨hLP, ?_⟩
      rintro ⟨-, t', ht', -⟩
      simp [nbDir, ht0] at ht'

lemma dirB_N {v : Cell} (hv : (reduce I).InGrid v) (hvR : loc v ∉ wallCells) :
    GPb I col .N v ↔ LPt col (tileOf v) (loc v) .N ∨ CPt I col (tileOf v) (loc v) .N := by
  obtain ⟨hl1, hl2⟩ := loc_lt' v
  have hv' : v = shift (tileOf v).1 (tileOf v).2 (loc v) := (shift_tileOf_loc v).symm
  by_cases hw : 0 < (loc v).2
  · have hv1 : 0 < v.2 := by simp only [loc, K] at hw; omega
    simp only [GPb, LPt, CPt, nbDir, hv1, hw, if_true, Option.some.injEq, exists_eq_left']
    have htile : tileOf (v.1, v.2 - 1) = tileOf v := by
      simp only [tileOf, loc, K, Prod.mk.injEq, and_true, true_and] at hw ⊢; omega
    have hloc : loc (v.1, v.2 - 1) = ((loc v).1, (loc v).2 - 1) := by
      simp only [loc, K, Prod.mk.injEq, and_true, true_and] at hw ⊢; omega
    have hu : (reduce I).InGrid (v.1, v.2 - 1) := reduce_inGrid.2 (htile ▸ reduce_inGrid.1 hv)
    have hsu : shift (tileOf v).1 (tileOf v).2 ((loc v).1, (loc v).2 - 1) = (v.1, v.2 - 1) := by
      rw [← hloc, ← htile]; exact shift_tileOf_loc _
    rw [hsu, ← hv']
    have hnC : ¬ loc v = Dir.N.port := fun h => by rw [h] at hw; simp [Dir.port] at hw
    constructor
    · rintro ⟨-, h⟩
      left
      refine ⟨mem_regionLocal.2 ⟨mem_allLocal.2 ⟨by omega, by omega⟩, ?_⟩, h⟩
      have := region_of_same hwf hs hu hv hvR h
      rwa [hloc] at this
    · rintro (⟨-, h⟩ | ⟨h, -⟩)
      · exact ⟨hu, h⟩
      · exact absurd h hnC
  · have hw0 : (loc v).2 = 0 := by omega
    have hLP : ¬ ∃ w', nbDir .N (loc v) = some w' ∧ w' ∈ regionLocal ∧
        col (shift (tileOf v).1 (tileOf v).2 w') = col (shift (tileOf v).1 (tileOf v).2 (loc v)) := by
      simp [nbDir, hw0]
    by_cases hv1 : 0 < v.2
    · have ht1 : 0 < (tileOf v).2 := by simp only [tileOf, loc, K] at hw0 ⊢; omega
      simp only [GPb, CPt, nbDir, hv1, if_true, Option.some.injEq, exists_eq_left']
      simp only [LPt]
      have htile : tileOf (v.1, v.2 - 1) = ((tileOf v).1, (tileOf v).2 - 1) := by
        simp only [tileOf, loc, K, Prod.mk.injEq, and_true, true_and] at hw0 ⊢; omega
      have hloc : loc (v.1, v.2 - 1) = ((loc v).1, 12) := by
        simp only [loc, K, Prod.mk.injEq, and_true, true_and] at hw0 ⊢; omega
      have hne : tileOf (v.1, v.2 - 1) ≠ tileOf v := by
        rw [htile]; intro h; have := congrArg Prod.snd h; simp only at this; omega
      have hadj : Adj v (v.1, v.2 - 1) := by unfold Adj; dsimp only; omega
      have e2 : shift (tileOf v).1 ((tileOf v).2 - 1) ((loc v).1, 12) = (v.1, v.2 - 1) := by
        have := shift_tileOf_loc (v.1, v.2 - 1); rw [htile, hloc] at this; exact this
      have hnb : nbDir .N (tileOf v) = some ((tileOf v).1, (tileOf v).2 - 1) := by
        simp [nbDir, ht1]
      constructor
      · rintro ⟨hu, h⟩
        right
        have huR := region_of_same hwf hs hu hv hvR h
        have hport : loc v = Dir.N.port := by
          rcases isolation hadj hne.symm hvR huR with ⟨h1, -⟩ | ⟨h1, -⟩ | ⟨h1, -⟩ | ⟨h1, -⟩ <;>
            rw [h1] at hw0 ⊢ <;> first | rfl | (simp at hw0)
        have h6 : (loc v).1 = 6 := by rw [hport]; rfl
        have e1 : shift (tileOf v).1 (tileOf v).2 Dir.N.port = v := by
          rw [← hport]; exact shift_tileOf_loc v
        refine ⟨hport, _, hnb, ?_, ?_⟩
        · rw [← htile]; exact reduce_inGrid.1 hu
        · dsimp only
          simp only [Dir.opp, Dir.port] at e1 ⊢
          rw [h6] at e2
          rw [e1, e2]
          exact h.symm
      · rintro (h | ⟨hport, t', ht', hgt', hc⟩)
        · exact absurd h hLP
        · rw [hnb, Option.some.injEq] at ht'
          subst ht'
          have hu : (reduce I).InGrid (v.1, v.2 - 1) :=
            reduce_inGrid.2 (by rw [htile]; exact hgt')
          refine ⟨hu, ?_⟩
          have h6 : (loc v).1 = 6 := by rw [hport]; rfl
          have e1 : shift (tileOf v).1 (tileOf v).2 Dir.N.port = v := by
            rw [← hport]; exact shift_tileOf_loc v
          rw [h6] at e2
          dsimp only at hc
          simp only [Dir.opp, Dir.port] at hc e1
          rw [e1, e2] at hc
          exact hc.symm
    · have ht0 : (tileOf v).2 = 0 := by simp only [tileOf, K]; omega
      simp only [GPb, CPt, nbDir, hv1, if_false, reduceCtorEq, false_and, exists_false, false_iff,
        not_or]
      refine ⟨hLP, ?_⟩
      rintro ⟨-, t', ht', -⟩
      simp [nbDir, ht0] at ht'

end

end TouchlessNumberlink

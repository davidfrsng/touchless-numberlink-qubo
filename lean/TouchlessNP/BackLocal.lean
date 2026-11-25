import TouchlessNP.BackDeg

/-!
# Backward direction, part 3: the local degree equation

For a region cell `w` of tile `t`: (equally coloured region neighbours) + (crossing through an
active port) = required degree.
-/

namespace TouchlessNumberlink

open Relation

variable {I : Instance} {col : Cell → ℕ}

open Classical in
/-- Number of equally coloured region neighbours of `w` in tile `t`. -/
noncomputable def degL (col : Cell → ℕ) (t w : Cell) : ℕ :=
  (allDirs.filter fun d => decide (LPt col t w d)).length

open Classical in
/-- `1` if `w` is an active port of tile `t`, else `0`. -/
noncomputable def actL (I : Instance) (col : Cell → ℕ) (t w : Cell) : ℕ :=
  (allDirs.filter fun d => decide (CPt I col t w d)).length

open Classical in
/-- Number of active ports of tile `t`. -/
noncomputable def nActive (I : Instance) (col : Cell → ℕ) (t : Cell) : ℕ :=
  (allDirs.filter fun d => decide (Active I col t d)).length

lemma lp_cp_disjointB {t w : Cell} (d : Dir) : ¬ (LPt col t w d ∧ CPt I col t w d) := by
  rintro ⟨⟨w', hw', hR, -⟩, h2, -⟩
  rw [h2] at hw'
  have hl := mem_allLocal.1 (mem_regionLocal.1 hR).1
  cases d <;> simp [nbDir, Dir.port] at hw' <;> (try subst hw') <;> simp at hl

section
variable (hwf : I.WF) (hs : (reduce I).IsTouchlessSolution col)
include hwf hs

open Classical in
/-- **Local degree equation.** -/
theorem local_deg {t w : Cell} (ht : I.InGrid t) (hw : w ∈ regionLocal) :
    degL col t w + actL I col t w = (reduce I).reqDeg (shift t.1 t.2 w) := by
  have hwl := mem_allLocal.1 (mem_regionLocal.1 hw).1
  set v := shift t.1 t.2 w with hvdef
  have hvt : tileOf v = t := by rw [hvdef, tileOf_shift hwl]
  have hvl : loc v = w := by rw [hvdef, loc_shift hwl]
  have hv : (reduce I).InGrid v := reduce_inGrid.2 (by rw [hvt]; exact ht)
  have hvR : loc v ∉ wallCells := by rw [hvl]; exact (mem_regionLocal.1 hw).2
  rw [← hs.g1 v hv, nbrs_eq, List.filter_filter, count_filterMap]
  rw [List.filter_congr (q := fun d => decide (LPt col t w d) || decide (CPt I col t w d))]
  · rw [count_or]
    · rfl
    · intro d _ h
      simp only [decide_eq_true_eq] at h
      exact lp_cp_disjointB d h
  · intro d _
    have key : GPb I col d v ↔ LPt col t w d ∨ CPt I col t w d := by
      have : GPb I col d v ↔ LPt col (tileOf v) (loc v) d ∨ CPt I col (tileOf v) (loc v) d := by
        cases d
        exacts [dirB_E hwf hs hv hvR, dirB_S hwf hs hv hvR, dirB_W hwf hs hv hvR,
          dirB_N hwf hs hv hvR]
      rwa [hvt, hvl] at this
    rw [Bool.eq_iff_iff, Bool.or_eq_true, decide_eq_true_eq, decide_eq_true_eq, ← key]
    cases h : nbDir d v with
    | none => simp [GPb, h]
    | some u =>
      simp only [GPb, h, Option.any_some, Bool.and_eq_true, decide_eq_true_eq, Option.some.injEq,
        exists_eq_left']
      exact ⟨fun ⟨a, b⟩ => ⟨b, a⟩, fun ⟨a, b⟩ => ⟨b, a⟩⟩

end

end TouchlessNumberlink

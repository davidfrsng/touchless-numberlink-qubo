import TouchlessNP.ZZDirs

/-!
# Forward direction, part 1: coordinates, colour codes and the colouring of `f(I)`
-/

namespace TouchlessNumberlink

open Relation

/-! ## Coordinates -/

lemma mem_allLocal {w : Cell} : w ∈ allLocal ↔ w.1 < 13 ∧ w.2 < 13 := by
  rcases w with ⟨x, y⟩
  simp only [allLocal, List.mem_flatMap, List.mem_range, List.mem_map, Prod.mk.injEq]
  constructor
  · rintro ⟨b, hb, a, ha, rfl, rfl⟩; exact ⟨ha, hb⟩
  · rintro ⟨hx, hy⟩; exact ⟨y, hy, x, hx, rfl, rfl⟩

lemma loc_mem (v : Cell) : loc v ∈ allLocal := by
  rw [mem_allLocal]; simp only [loc, K]; omega

lemma tileOf_shift {a b : ℕ} {w : Cell} (hw : w.1 < 13 ∧ w.2 < 13) :
    tileOf (shift a b w) = (a, b) := by
  simp only [tileOf, shift, K, Prod.mk.injEq]; omega

lemma loc_shift {a b : ℕ} {w : Cell} (hw : w.1 < 13 ∧ w.2 < 13) : loc (shift a b w) = w := by
  rcases w with ⟨x, y⟩
  simp only [loc, shift, K, Prod.mk.injEq] at hw ⊢; omega

lemma shift_tileOf_loc (v : Cell) : shift (tileOf v).1 (tileOf v).2 (loc v) = v := by
  rcases v with ⟨x, y⟩
  simp only [shift, tileOf, loc, K, Prod.mk.injEq]; omega

variable {I : Instance} {P : List (List Cell)}

lemma reduce_inGrid {v : Cell} : (reduce I).InGrid v ↔ I.InGrid (tileOf v) := by
  simp only [Instance.InGrid, reduce, tileOf, K]; omega

lemma mem_terminals_reduce {v : Cell} :
    v ∈ (reduce I).terminals ↔
      (loc v ∈ localTerms ∧ tileOf v ∈ tiles I.m I.n) ∨
      (loc v = center ∧ tileOf v ∈ I.terminals) := by
  rw [terminals_reduce, List.mem_append, List.mem_map, List.mem_flatMap]
  constructor
  · rintro (⟨T, hT, rfl⟩ | ⟨t, ht, hv⟩)
    · right
      have hc : center.1 < 13 ∧ center.2 < 13 := by decide
      refine ⟨loc_shift hc, ?_⟩
      simp only [centerOf]
      rw [tileOf_shift hc]
      exact hT
    · left
      obtain ⟨w, hw, rfl⟩ := List.mem_map.1 hv
      have hwl := localTerms_lt w hw
      simp only [K] at hwl
      rw [loc_shift hwl, tileOf_shift hwl]
      exact ⟨hw, ht⟩
  · rintro (⟨hw, ht⟩ | ⟨hc, hT⟩)
    · right
      exact ⟨tileOf v, ht, List.mem_map.2 ⟨loc v, hw, shift_tileOf_loc v⟩⟩
    · left
      refine ⟨tileOf v, hT, ?_⟩
      simp only [centerOf]
      rw [← hc]
      exact shift_tileOf_loc v

/-! ## Colour codes -/

/-- Position of tile `t` in the list `tiles`. -/
def tileIdx (I : Instance) (t : Cell) : ℕ := I.m * t.2 + t.1

/-- Global colour of the local code `q ≠ 16` in tile `t`: filler `j` is pair
`k + 28 idx + j`, wall pair `j` (code `17 + j`) is pair `k + 28 idx + 16 + j`. -/
def codeColor (I : Instance) (t : Cell) (q : ℕ) : ℕ :=
  I.pairs.length + 28 * tileIdx I t + (if q < 16 then q else q - 1)

lemma tileIdx_inj {t t' : Cell} (ht : t.1 < I.m) (ht' : t'.1 < I.m)
    (h : tileIdx I t = tileIdx I t') : t = t' := by
  unfold tileIdx at h
  have hm : 0 < I.m := by omega
  have h1 := congrArg (· % I.m) h
  have h2 := congrArg (· / I.m) h
  simp only [Nat.mul_add_mod, Nat.mod_eq_of_lt ht, Nat.mod_eq_of_lt ht'] at h1
  simp only [Nat.mul_add_div hm, Nat.div_eq_of_lt ht, Nat.div_eq_of_lt ht', Nat.add_zero] at h2
  exact Prod.ext h1 h2

lemma codeColor_inj {t t' : Cell} {q q' : ℕ} (ht : t.1 < I.m) (ht' : t'.1 < I.m)
    (hq : q ≤ 28) (hq16 : q ≠ 16) (hq' : q' ≤ 28) (hq'16 : q' ≠ 16)
    (h : codeColor I t q = codeColor I t' q') : t = t' ∧ q = q' := by
  unfold codeColor at h
  have : tileIdx I t = tileIdx I t' ∧ q = q' := by split_ifs at h <;> omega
  exact ⟨tileIdx_inj ht ht' this.1, this.2⟩

/-! ## Local colourings -/

lemma lookup_mem {s : List (Cell × ℕ)} {w : Cell} {q : ℕ} (h : s.lookup w = some q) :
    (w, q) ∈ s := by
  induction s with
  | nil => simp [List.lookup] at h
  | cons e s ih =>
    rcases e with ⟨k, b⟩
    simp only [List.lookup] at h
    split at h
    · rename_i hk
      simp only [Option.some.injEq] at h
      subst h
      have : w = k := by simpa using hk
      subst this
      exact List.mem_cons_self
    · exact List.mem_cons_of_mem _ (ih h)

lemma wallCode_local : ∀ w ∈ allLocal, wallCode w = 100 ∨ (17 ≤ wallCode w ∧ wallCode w ≤ 28) := by
  decide +kernel

lemma wallCode_wall : ∀ w ∈ allLocal, (wallCode w ≠ 100 ↔ w ∈ wallCells) := by
  decide +kernel

lemma lcol_wall {s : List (Cell × ℕ)} {ps : List (List Cell)} {dirs : List Dir} {term : Bool}
    (hok : LocalOK s ps dirs term) {w : Cell} (hw : w ∈ wallCells) : lcol s w = wallCode w := by
  unfold lcol
  cases h : s.lookup w with
  | none => rfl
  | some q => exact absurd hw (hok.table _ (lookup_mem h)).2.1

lemma lcol_range {s : List (Cell × ℕ)} {ps : List (List Cell)} {dirs : List Dir} {term : Bool}
    (hok : LocalOK s ps dirs term) {w : Cell} (hw : w ∈ allLocal) :
    lcol s w ≤ 28 ∧ (lcol s w ≤ 16 ↔ w ∉ wallCells) := by
  have hcol := hok.colored w hw
  unfold lcol at hcol ⊢
  cases h : s.lookup w with
  | none =>
    rw [h] at hcol
    dsimp only at hcol ⊢
    have h1 := wallCode_local w hw
    have h2 := (wallCode_wall w hw).1 hcol
    exact ⟨by omega, fun h => by omega, fun h => absurd h2 h⟩
  | some q =>
    have he := hok.table _ (lookup_mem h)
    simp only
    exact ⟨by omega, fun _ => he.2.1, fun _ => he.2.2⟩

end TouchlessNumberlink

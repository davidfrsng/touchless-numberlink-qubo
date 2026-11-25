import TouchlessNP.ForwardBasic

/-!
# Forward direction, part 2: the colouring of `f(I)` and condition (G1)
-/

namespace TouchlessNumberlink

open Relation

variable {I : Instance} {P : List (List Cell)}

/-- Local solution table of tile `t`. -/
noncomputable def cfgAt (P : List (List Cell)) (t : Cell) : List (Cell × ℕ) := cfgCol (tileDirs P t)

/-- Local colour code of a global cell. -/
noncomputable def code (P : List (List Cell)) (v : Cell) : ℕ := lcol (cfgAt P (tileOf v)) (loc v)

/-- The Touchless Numberlink colouring of `f(I)` built from a Zig-Zag solution `P`. -/
noncomputable def touchlessCol (I : Instance) (P : List (List Cell)) (v : Cell) : ℕ :=
  if code P v = 16 then pathColor P (tileOf v) else codeColor I (tileOf v) (code P v)

/-- The four directions. -/
def allDirs : List Dir := [.E, .S, .W, .N]

section
variable (hwf : I.WF) (hP : I.IsZZSolution P)
include hwf hP

lemma localOK_at {t : Cell} (ht : I.InGrid t) :
    LocalOK (cfgAt P t) (cfgPaths (tileDirs P t)) (tileDirs P t)
      (decide ((tileDirs P t).length = 1)) :=
  cfg_ok (tileDirs_valid hwf hP ht).1

lemma code_le {v : Cell} (hv : (reduce I).InGrid v) : code P v ≤ 28 :=
  (lcol_range (localOK_at hwf hP (reduce_inGrid.1 hv)) (loc_mem v)).1

lemma touchlessCol_eq_iff {u v : Cell} (hu : (reduce I).InGrid u) (hv : (reduce I).InGrid v) :
    touchlessCol I P u = touchlessCol I P v ↔
      (tileOf u = tileOf v ∧ code P u = code P v ∧ code P u ≠ 16) ∨
      (code P u = 16 ∧ code P v = 16 ∧ pathColor P (tileOf u) = pathColor P (tileOf v)) := by
  have hu' := reduce_inGrid.1 hu
  have hv' := reduce_inGrid.1 hv
  have hcu := code_le hwf hP hu
  have hcv := code_le hwf hP hv
  have hpu := pathColor_lt hP hu'
  have hpv := pathColor_lt hP hv'
  have hk : ∀ t q, I.pairs.length ≤ codeColor I t q := fun t q => by unfold codeColor; omega
  unfold touchlessCol
  split_ifs with h1 h2 h2
  · simp [h1, h2]
  · have := hk (tileOf v) (code P v)
    constructor
    · intro h; omega
    · rintro (⟨-, h, h'⟩ | ⟨-, h, -⟩) <;> simp_all
  · have := hk (tileOf u) (code P u)
    constructor
    · intro h; omega
    · rintro (⟨-, h, -⟩ | ⟨h, -, -⟩) <;> simp_all
  · constructor
    · intro h
      obtain ⟨e1, e2⟩ := codeColor_inj hu'.1 hv'.1 hcu h1 hcv h2 h
      exact Or.inl ⟨e1, e2, h1⟩
    · rintro (⟨e1, e2, -⟩ | ⟨h, -, -⟩)
      · rw [e1, e2]
      · exact absurd h h1

lemma touchlessCol_same_tile {u v : Cell} (hu : (reduce I).InGrid u) (hv : (reduce I).InGrid v)
    (h : tileOf u = tileOf v) : touchlessCol I P u = touchlessCol I P v ↔ code P u = code P v := by
  rw [touchlessCol_eq_iff hwf hP hu hv]
  constructor
  · rintro (⟨-, e, -⟩ | ⟨e1, e2, -⟩)
    · exact e
    · rw [e1, e2]
  · intro e
    by_cases h16 : code P u = 16
    · exact Or.inr ⟨h16, e ▸ h16, by rw [h]⟩
    · exact Or.inl ⟨h, e, h16⟩

lemma touchlessCol_cross {u v : Cell} (hu : (reduce I).InGrid u) (hv : (reduce I).InGrid v)
    (h : tileOf u ≠ tileOf v) :
    touchlessCol I P u = touchlessCol I P v ↔
      code P u = 16 ∧ code P v = 16 ∧ pathColor P (tileOf u) = pathColor P (tileOf v) := by
  rw [touchlessCol_eq_iff hwf hP hu hv]
  constructor
  · rintro (⟨e, -, -⟩ | h')
    · exact absurd e h
    · exact h'
  · exact Or.inr

lemma port_code {v : Cell} (hv : (reduce I).InGrid v) {d : Dir} (h : loc v = d.port) :
    code P v = 16 ↔ d ∈ tileDirs P (tileOf v) := by
  unfold code cfgAt
  rw [h]
  exact (localOK_at hwf hP (reduce_inGrid.1 hv)).ports d

lemma border_code {v : Cell} (hv : (reduce I).InGrid v)
    (hb : (loc v).1 = 0 ∨ (loc v).1 = 12 ∨ (loc v).2 = 0 ∨ (loc v).2 = 12) (hc : code P v = 16) :
    loc v ∈ [(12, 6), (6, 12), (0, 6), (6, 0)] :=
  (localOK_at hwf hP (reduce_inGrid.1 hv)).border _ (loc_mem v) hb hc

end

/-! ## Counting neighbours direction by direction -/

lemma count_filterMap {α β : Type*} (L : List α) (f : α → Option β) (p : β → Bool) :
    ((L.filterMap f).filter p).length = (L.filter fun a => (f a).any p).length := by
  induction L with
  | nil => rfl
  | cons a L ih =>
    simp only [List.filterMap_cons, List.filter_cons]
    cases h : f a with
    | none => simp [ih]
    | some b => by_cases hb : p b <;> simp [hb, ih]

lemma count_or {α : Type*} (L : List α) (a b : α → Bool) (h : ∀ x ∈ L, ¬ (a x = true ∧ b x = true)) :
    (L.filter fun x => a x || b x).length = (L.filter a).length + (L.filter b).length := by
  induction L with
  | nil => rfl
  | cons x L ih =>
    have hx := h x List.mem_cons_self
    have ih' := ih (fun y hy => h y (List.mem_cons_of_mem _ hy))
    simp only [List.filter_cons]
    cases ha : a x <;> cases hb : b x <;> simp_all <;> omega

lemma nbrs_eq (J : Instance) (v : Cell) :
    J.nbrs v = (allDirs.filterMap fun d => nbDir d v).filter fun u => decide (J.InGrid u) := by
  unfold Instance.nbrs allDirs
  by_cases h1 : 0 < v.1 <;> by_cases h2 : 0 < v.2 <;> simp [nbDir, h1, h2]

lemma localNbrs_eq (w : Cell) :
    localNbrs w = (allDirs.filterMap fun d => nbDir d w).filter fun u => u.1 < 13 && u.2 < 13 := by
  unfold localNbrs allDirs
  by_cases h1 : 0 < w.1 <;> by_cases h2 : 0 < w.2 <;> simp [nbDir, h1, h2]

end TouchlessNumberlink

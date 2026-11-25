import TouchlessNP.LocalSound

/-!
# Facts about a Zig-Zag solution

Position of a cell on its path, successor and predecessor on the path, path colour, and the
directions in which a cell continues its path.
-/

namespace TouchlessNumberlink

open Relation

/-- `t` is the `j`-th cell of path `i`. -/
def At (P : List (List Cell)) (i j : ℕ) (t : Cell) : Prop :=
  ∃ (hi : i < P.length) (hj : j < P[i].length), P[i][j] = t

/-- `t'` directly follows `t` on a path. -/
def Succ (P : List (List Cell)) (t t' : Cell) : Prop := ∃ i j, At P i j t ∧ At P i (j + 1) t'

/-- The four directions and their neighbours. -/
def nbDir : Dir → Cell → Option Cell
  | .E, t => some (t.1 + 1, t.2)
  | .S, t => some (t.1, t.2 + 1)
  | .W, t => if 0 < t.1 then some (t.1 - 1, t.2) else none
  | .N, t => if 0 < t.2 then some (t.1, t.2 - 1) else none

/-- Direction from `t` to an adjacent cell `t'`. -/
def dirOf (t t' : Cell) : Dir :=
  if t'.1 = t.1 + 1 then .E else if t'.2 = t.2 + 1 then .S else if t'.1 + 1 = t.1 then .W else .N

/-- Opposite direction. -/
def Dir.opp : Dir → Dir
  | .E => .W
  | .S => .N
  | .W => .E
  | .N => .S

/-- Fixed order of the directions. -/
def Dir.rank : Dir → ℕ
  | .E => 0
  | .S => 1
  | .W => 2
  | .N => 3

/-- Sorts a list of two directions. -/
def normDirs : List Dir → List Dir
  | [a, b] => if a.rank ≤ b.rank then [a, b] else [b, a]
  | l => l

lemma mem_normDirs {d : Dir} {l : List Dir} : d ∈ normDirs l ↔ d ∈ l := by
  unfold normDirs
  split
  · split <;> simp [or_comm]
  · rfl

lemma nbDir_dirOf {t t' : Cell} (h : Adj t t') : nbDir (dirOf t t') t = some t' := by
  rcases t with ⟨x, y⟩; rcases t' with ⟨x', y'⟩
  simp only [Adj] at h
  unfold dirOf
  dsimp only
  split_ifs with h1 h2 h3
  · simp only [nbDir, Option.some.injEq, Prod.mk.injEq]; omega
  · simp only [nbDir, Option.some.injEq, Prod.mk.injEq]; omega
  · simp only [nbDir]; rw [if_pos (by omega)]; simp only [Option.some.injEq, Prod.mk.injEq]; omega
  · simp only [nbDir]; rw [if_pos (by omega)]; simp only [Option.some.injEq, Prod.mk.injEq]; omega

lemma dirOf_inj {t a b : Cell} (ha : Adj t a) (hb : Adj t b) (h : dirOf t a = dirOf t b) :
    a = b := by
  have h1 := nbDir_dirOf ha
  have h2 := nbDir_dirOf hb
  rw [h] at h1
  rw [h1] at h2
  exact Option.some.inj h2

lemma dirOf_symm {t t' : Cell} (h : Adj t t') : dirOf t' t = (dirOf t t').opp := by
  rcases t with ⟨x, y⟩; rcases t' with ⟨x', y'⟩
  simp only [Adj] at h
  unfold dirOf
  split_ifs <;> simp only [Dir.opp] <;> omega

variable {I : Instance} {P : List (List Cell)}

section
variable (hP : I.IsZZSolution P)
include hP

lemma at_unique {i j i' j' : ℕ} {t : Cell} (h : At P i j t) (h' : At P i' j' t) :
    i = i' ∧ j = j' := by
  obtain ⟨hi, hj, rfl⟩ := h
  obtain ⟨hi', hj', he⟩ := h'
  have hnd := List.nodup_flatten.1 hP.nodup
  by_cases hii : i = i'
  · subst hii
    exact ⟨rfl, ((hnd.1 _ (List.getElem_mem hi)).getElem_inj_iff).1 he.symm⟩
  · exfalso
    rcases Nat.lt_or_gt_of_ne hii with hlt | hlt
    · exact List.pairwise_iff_getElem.1 hnd.2 i i' hi hi' hlt (List.getElem_mem hj)
        (he ▸ List.getElem_mem hj')
    · exact List.pairwise_iff_getElem.1 hnd.2 i' i hi' hi hlt (he ▸ List.getElem_mem hj')
        (List.getElem_mem hj)

lemma at_exists {t : Cell} (ht : I.InGrid t) : ∃ i j, At P i j t := by
  obtain ⟨l, hl, htl⟩ := List.mem_flatten.1 (hP.cover t ht)
  obtain ⟨i, hi, rfl⟩ := List.mem_iff_getElem.1 hl
  obtain ⟨j, hj, rfl⟩ := List.mem_iff_getElem.1 htl
  exact ⟨i, j, hi, hj, rfl⟩

lemma at_inGrid {i j : ℕ} {t : Cell} (h : At P i j t) : I.InGrid t := by
  obtain ⟨hi, hj, rfl⟩ := h
  exact hP.inGrid _ (List.getElem_mem hi) _ (List.getElem_mem hj)

lemma succ_adj {t t' : Cell} (h : Succ P t t') : Adj t t' := by
  obtain ⟨i, j, ⟨hi, hj, rfl⟩, ⟨hi', hj', rfl⟩⟩ := h
  exact (hP.chain _ (List.getElem_mem hi)).getElem j hj'

lemma succ_func {t a b : Cell} (ha : Succ P t a) (hb : Succ P t b) : a = b := by
  obtain ⟨i, j, h1, ⟨_, _, rfl⟩⟩ := ha
  obtain ⟨i', j', h1', ⟨_, _, rfl⟩⟩ := hb
  obtain ⟨rfl, rfl⟩ := at_unique hP h1 h1'
  rfl

lemma succ_inj {t a b : Cell} (ha : Succ P a t) (hb : Succ P b t) : a = b := by
  obtain ⟨i, j, ⟨_, _, rfl⟩, h1⟩ := ha
  obtain ⟨i', j', ⟨_, _, rfl⟩, h1'⟩ := hb
  obtain ⟨rfl, h⟩ := at_unique hP h1 h1'
  obtain rfl : j = j' := by omega
  rfl

lemma succ_pred_ne {t a b : Cell} (ha : Succ P t a) (hb : Succ P b t) : a ≠ b := by
  intro hab
  subst hab
  obtain ⟨i, j, h1, h2⟩ := ha
  obtain ⟨i', j', h3, h4⟩ := hb
  have e1 := at_unique hP h1 h4
  have e2 := at_unique hP h2 h3
  omega

end

/-- Successor on the path (if any). -/
noncomputable def succOf (P : List (List Cell)) (t : Cell) : Option Cell :=
  open Classical in if h : ∃ a, Succ P t a then some (Classical.choose h) else none

/-- Predecessor on the path (if any). -/
noncomputable def predOf (P : List (List Cell)) (t : Cell) : Option Cell :=
  open Classical in if h : ∃ a, Succ P a t then some (Classical.choose h) else none

/-- Index of the path through `t`. -/
noncomputable def pathColor (P : List (List Cell)) (t : Cell) : ℕ :=
  open Classical in if h : ∃ i j, At P i j t then Classical.choose h else 0

section
variable (hP : I.IsZZSolution P)
include hP

lemma succOf_eq_some {t a : Cell} : succOf P t = some a ↔ Succ P t a := by
  unfold succOf
  split
  · rename_i h
    constructor
    · rintro ⟨⟩; exact Classical.choose_spec h
    · intro ha; rw [succ_func hP (Classical.choose_spec h) ha]
  · rename_i h
    simp only [reduceCtorEq, false_iff]
    exact fun ha => h ⟨a, ha⟩

lemma predOf_eq_some {t a : Cell} : predOf P t = some a ↔ Succ P a t := by
  unfold predOf
  split
  · rename_i h
    constructor
    · rintro ⟨⟩; exact Classical.choose_spec h
    · intro ha; rw [succ_inj hP (Classical.choose_spec h) ha]
  · rename_i h
    simp only [reduceCtorEq, false_iff]
    exact fun ha => h ⟨a, ha⟩

omit hP in
lemma succOf_eq_none {t : Cell} : succOf P t = none ↔ ¬ ∃ a, Succ P t a := by
  unfold succOf; split <;> simp_all

omit hP in
lemma predOf_eq_none {t : Cell} : predOf P t = none ↔ ¬ ∃ a, Succ P a t := by
  unfold predOf; split <;> simp_all

lemma pathColor_eq {i j : ℕ} {t : Cell} (h : At P i j t) : pathColor P t = i := by
  have hex : ∃ i j, At P i j t := ⟨i, j, h⟩
  unfold pathColor
  rw [dif_pos hex]
  obtain ⟨j', hj'⟩ := Classical.choose_spec hex
  exact (at_unique hP hj' h).1

lemma succ_color {t a : Cell} (h : Succ P t a) : pathColor P a = pathColor P t := by
  obtain ⟨i, j, h1, h2⟩ := h
  rw [pathColor_eq hP h1, pathColor_eq hP h2]

lemma pathColor_lt {t : Cell} (ht : I.InGrid t) : pathColor P t < I.pairs.length := by
  obtain ⟨i, j, h⟩ := at_exists hP ht
  rw [pathColor_eq hP h, ← hP.len]
  exact h.1

/-- The first cell of path `i` is `T_i`. -/
lemma head_at {i : ℕ} (hi : i < I.pairs.length) : At P i 0 (I.pairs[i]).1 := by
  have hi' : i < P.length := hP.len ▸ hi
  have := (hP.ends i hi' hi).1
  rw [List.head?_eq_getElem?, List.getElem?_eq_some_iff] at this
  obtain ⟨h0, he⟩ := this
  exact ⟨hi', h0, he⟩

/-- The last cell of path `i` is `T_i'`. -/
lemma last_at {i : ℕ} (hi : i < I.pairs.length) :
    ∃ j, At P i j (I.pairs[i]).2 ∧ ∀ (hi' : i < P.length), j + 1 = P[i].length := by
  have hi' : i < P.length := hP.len ▸ hi
  have := (hP.ends i hi' hi).2
  rw [List.getLast?_eq_getElem?, List.getElem?_eq_some_iff] at this
  obtain ⟨h0, he⟩ := this
  exact ⟨P[i].length - 1, ⟨hi', h0, he⟩, fun _ => by omega⟩

/-- Every cell of path `i` is reached from `T_i` by successor steps. -/
lemma reach_head {i j : ℕ} {t : Cell} (hi : i < I.pairs.length) (h : At P i j t) :
    ReflTransGen (Succ P) (I.pairs[i]).1 t := by
  induction j generalizing t with
  | zero =>
    obtain ⟨hi', hj, rfl⟩ := h
    obtain ⟨hi'', hj', he⟩ := head_at hP hi
    rw [← he]
  | succ j ih =>
    obtain ⟨hi', hj, rfl⟩ := h
    have hprev : At P i j P[i][j] := ⟨hi', by omega, rfl⟩
    exact (ih hprev).tail ⟨i, j, hprev, hi', hj, rfl⟩

end

end TouchlessNumberlink

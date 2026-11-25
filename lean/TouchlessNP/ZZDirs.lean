import TouchlessNP.ZZFacts
import TouchlessNP.LocalSolutions

/-!
# Directions of a cell on its Zig-Zag path and the tile configuration they select
-/

namespace TouchlessNumberlink

open Relation

variable {I : Instance} {P : List (List Cell)}

lemma pair_ne (hwf : I.WF) {i : ℕ} (hi : i < I.pairs.length) : (I.pairs[i]).1 ≠ (I.pairs[i]).2 := by
  have h := (List.nodup_flatMap.1 hwf.2).1 _ (List.getElem_mem hi)
  simpa using h

section
variable (hwf : I.WF) (hP : I.IsZZSolution P)
include hwf hP

/-- A cell has a predecessor or a successor (every path has at least two cells). -/
lemma pred_or_succ {i j : ℕ} {t : Cell} (h : At P i j t) : 0 < j ∨ ∃ (hi : i < P.length), j + 1 < P[i].length := by
  rcases Nat.eq_zero_or_pos j with rfl | hj
  · right
    obtain ⟨hi, hj0, rfl⟩ := h
    refine ⟨hi, ?_⟩
    by_contra hlen
    have hi2 : i < I.pairs.length := hP.len ▸ hi
    obtain ⟨k, hk, hklen⟩ := last_at hP hi2
    have hk0 : k = 0 := by have := hklen hi; omega
    subst hk0
    obtain ⟨_, _, he1⟩ := head_at hP hi2
    obtain ⟨_, _, he2⟩ := hk
    exact pair_ne hwf hi2 (he1.symm.trans he2)
  · exact Or.inl hj

lemma succ_of_lt {i j : ℕ} {t : Cell} (h : At P i j t) (hi : i < P.length) (hj : j + 1 < P[i].length) :
    Succ P t P[i][j + 1] := ⟨i, j, h, hi, hj, rfl⟩

lemma pred_of_pos {i j : ℕ} {t : Cell} (h : At P i j t) (hj : 0 < j) :
    ∃ a, Succ P a t := by
  obtain ⟨hi, hjl, rfl⟩ := h
  refine ⟨P[i][j - 1], i, j - 1, ⟨hi, by omega, rfl⟩, hi, ?_, ?_⟩
  · omega
  · congr 1; omega

lemma no_pred_of_zero {i : ℕ} {t : Cell} (h : At P i 0 t) : ¬ ∃ a, Succ P a t := by
  rintro ⟨a, i', j', -, h'⟩
  have := at_unique hP h h'
  omega

lemma no_succ_of_last {i j : ℕ} {t : Cell} (h : At P i j t) (hlast : ∀ hi : i < P.length, j + 1 = P[i].length) :
    ¬ ∃ a, Succ P t a := by
  rintro ⟨a, i', j', h1, hi', hj', -⟩
  obtain ⟨rfl, rfl⟩ := at_unique hP h h1
  have := hlast hi'
  omega

/-- Terminals are exactly the cells with no predecessor or no successor. -/
lemma mem_terminals_iff {t : Cell} (ht : I.InGrid t) :
    t ∈ I.terminals ↔ predOf P t = none ∨ succOf P t = none := by
  rw [predOf_eq_none, succOf_eq_none]
  constructor
  · intro hT
    obtain ⟨p, hp, htp⟩ := List.mem_flatMap.1 hT
    obtain ⟨i, hi, rfl⟩ := List.mem_iff_getElem.1 hp
    simp only [List.mem_cons, List.not_mem_nil, or_false] at htp
    rcases htp with rfl | rfl
    · exact Or.inl (no_pred_of_zero hwf hP (head_at hP hi))
    · obtain ⟨j, hj, hlast⟩ := last_at hP hi
      exact Or.inr (no_succ_of_last hwf hP hj hlast)
  · intro h
    obtain ⟨i, j, hij⟩ := at_exists hP ht
    have hi2 : i < I.pairs.length := hP.len ▸ hij.1
    rcases h with h | h
    · have hj : j = 0 := by
        by_contra hj
        exact h (pred_of_pos hwf hP hij (Nat.pos_of_ne_zero hj))
      subst hj
      obtain ⟨hi, hj0, rfl⟩ := hij
      obtain ⟨_, _, he⟩ := head_at hP hi2
      rw [he]
      exact List.mem_flatMap.2 ⟨_, List.getElem_mem hi2, by simp⟩
    · obtain ⟨k, hk, hklen⟩ := last_at hP hi2
      obtain ⟨hi, hjl, rfl⟩ := hij
      have hjk : j + 1 = P[i].length := by
        by_contra hne
        exact h ⟨_, succ_of_lt hwf hP ⟨hi, hjl, rfl⟩ hi (by omega)⟩
      have hkj : k = j := by have := hklen hi; omega
      subst hkj
      obtain ⟨_, _, he⟩ := hk
      rw [he]
      exact List.mem_flatMap.2 ⟨_, List.getElem_mem hi2, by simp⟩

lemma pred_or_succ_some {t : Cell} (ht : I.InGrid t) : (∃ a, Succ P a t) ∨ ∃ b, Succ P t b := by
  obtain ⟨i, j, hij⟩ := at_exists hP ht
  rcases pred_or_succ hwf hP hij with hj | ⟨hi, hj⟩
  · exact Or.inl (pred_of_pos hwf hP hij hj)
  · exact Or.inr ⟨_, succ_of_lt hwf hP hij hi hj⟩

end

/-- Directions in which a cell continues its path (sorted). -/
noncomputable def tileDirs (P : List (List Cell)) (t : Cell) : List Dir :=
  normDirs (((predOf P t).map (dirOf t)).toList ++ ((succOf P t).map (dirOf t)).toList)

lemma mem_tileDirs {d : Dir} {t : Cell} : d ∈ tileDirs P t ↔
    (∃ a, predOf P t = some a ∧ dirOf t a = d) ∨ (∃ b, succOf P t = some b ∧ dirOf t b = d) := by
  unfold tileDirs
  rw [mem_normDirs, List.mem_append]
  cases predOf P t <;> cases succOf P t <;> simp [eq_comm]

/-- The ten admissible direction lists: six through tiles, four terminal tiles. -/
def validDirs : List (List Dir) :=
  [[.E, .S], [.E, .W], [.E, .N], [.S, .W], [.S, .N], [.W, .N], [.E], [.S], [.W], [.N]]

/-- Local solution table of a configuration. -/
def cfgCol : List Dir → List (Cell × ℕ)
  | [.E, .S] => cfg_through_ES_col
  | [.E, .W] => cfg_through_EW_col
  | [.E, .N] => cfg_through_EN_col
  | [.S, .W] => cfg_through_SW_col
  | [.S, .N] => cfg_through_SN_col
  | [.W, .N] => cfg_through_WN_col
  | [.E] => cfg_term_E_col
  | [.S] => cfg_term_S_col
  | [.W] => cfg_term_W_col
  | [.N] => cfg_term_N_col
  | _ => []

/-- Colour-class certificates of a configuration. -/
def cfgPaths : List Dir → List (List Cell)
  | [.E, .S] => cfg_through_ES_paths
  | [.E, .W] => cfg_through_EW_paths
  | [.E, .N] => cfg_through_EN_paths
  | [.S, .W] => cfg_through_SW_paths
  | [.S, .N] => cfg_through_SN_paths
  | [.W, .N] => cfg_through_WN_paths
  | [.E] => cfg_term_E_paths
  | [.S] => cfg_term_S_paths
  | [.W] => cfg_term_W_paths
  | [.N] => cfg_term_N_paths
  | _ => []

/-- **Lemma 5** for all ten configurations. -/
theorem cfg_ok {l : List Dir} (hl : l ∈ validDirs) :
    LocalOK (cfgCol l) (cfgPaths l) l (decide (l.length = 1)) := by
  simp only [validDirs, List.mem_cons, List.not_mem_nil, or_false] at hl
  rcases hl with rfl | rfl | rfl | rfl | rfl | rfl | rfl | rfl | rfl | rfl
  · exact checkConfig_sound lemma5_through_ES
  · exact checkConfig_sound lemma5_through_EW
  · exact checkConfig_sound lemma5_through_EN
  · exact checkConfig_sound lemma5_through_SW
  · exact checkConfig_sound lemma5_through_SN
  · exact checkConfig_sound lemma5_through_WN
  · exact checkConfig_sound lemma5_term_E
  · exact checkConfig_sound lemma5_term_S
  · exact checkConfig_sound lemma5_term_W
  · exact checkConfig_sound lemma5_term_N

section
variable (hwf : I.WF) (hP : I.IsZZSolution P)
include hwf hP

lemma tileDirs_valid {t : Cell} (ht : I.InGrid t) :
    tileDirs P t ∈ validDirs ∧ ((tileDirs P t).length = 1 ↔ t ∈ I.terminals) := by
  rw [mem_terminals_iff hwf hP ht]
  unfold tileDirs
  cases hp : predOf P t with
  | none =>
    cases hs : succOf P t with
    | none =>
      exfalso
      rcases pred_or_succ_some hwf hP ht with ⟨a, ha⟩ | ⟨b, hb⟩
      · exact absurd ((predOf_eq_some hP).2 ha) (by simp [hp])
      · exact absurd ((succOf_eq_some hP).2 hb) (by simp [hs])
    | some b =>
      simp only [Option.map_none, Option.toList_none, Option.map_some, Option.toList_some,
        List.nil_append, normDirs, List.length_singleton, true_iff, reduceCtorEq, or_false, true_or]
      cases dirOf t b <;> simp [validDirs]
  | some a =>
    cases hs : succOf P t with
    | none =>
      simp only [Option.map_none, Option.toList_none, Option.map_some, Option.toList_some,
        List.append_nil, normDirs, List.length_singleton, true_iff, reduceCtorEq, or_true]
      cases dirOf t a <;> simp [validDirs]
    | some b =>
      have ha := (predOf_eq_some hP).1 hp
      have hb := (succOf_eq_some hP).1 hs
      have hne : dirOf t a ≠ dirOf t b := fun h =>
        succ_pred_ne hP hb ha (dirOf_inj (adj_symm (succ_adj hP ha)) (succ_adj hP hb) h).symm
      simp only [Option.map_some, Option.toList_some, List.cons_append, List.nil_append,
        reduceCtorEq, or_self, iff_false]
      revert hne
      cases dirOf t a <;> cases dirOf t b <;> simp [normDirs, Dir.rank, validDirs]

/-- If a tile continues its path in direction `d`, the neighbouring tile exists, lies on the
same path and continues it in the opposite direction. -/
lemma dir_link {t : Cell} {d : Dir} (hd : d ∈ tileDirs P t) :
    ∃ t', nbDir d t = some t' ∧ I.InGrid t' ∧ d.opp ∈ tileDirs P t' ∧
      pathColor P t' = pathColor P t := by
  rcases mem_tileDirs.1 hd with ⟨a, ha, rfl⟩ | ⟨b, hb, rfl⟩
  · have hs := (predOf_eq_some hP).1 ha
    have hadj := succ_adj hP hs
    obtain ⟨i, j, h1, -⟩ := id hs
    refine ⟨a, nbDir_dirOf (adj_symm hadj), at_inGrid hP h1, ?_, (succ_color hP hs).symm⟩
    rw [mem_tileDirs]
    right
    exact ⟨t, (succOf_eq_some hP).2 hs, by rw [dirOf_symm (adj_symm hadj)]⟩
  · have hs := (succOf_eq_some hP).1 hb
    have hadj := succ_adj hP hs
    obtain ⟨i, j, -, h2⟩ := id hs
    refine ⟨b, nbDir_dirOf hadj, at_inGrid hP h2, ?_, succ_color hP hs⟩
    rw [mem_tileDirs]
    left
    exact ⟨t, (predOf_eq_some hP).2 hs, by rw [dirOf_symm hadj]⟩

end

end TouchlessNumberlink

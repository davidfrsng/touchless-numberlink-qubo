import TouchlessNP.ForwardG1

/-!
# Forward direction, part 3: equally coloured neighbours, direction by direction

`GP d v`: the global neighbour of `v` in direction `d` exists and has the colour of `v`.
`LP d v`: the neighbour inside the tile exists and has the same local code.
`CP d v`: `v` is the port of side `d` and the tile continues its path through `d`.
-/

namespace TouchlessNumberlink

open Relation

variable {I : Instance} {P : List (List Cell)}

/-- Global equally coloured neighbour in direction `d`. -/
def GP (I : Instance) (P : List (List Cell)) (d : Dir) (v : Cell) : Prop :=
  ∃ u, nbDir d v = some u ∧ (reduce I).InGrid u ∧ touchlessCol I P u = touchlessCol I P v

/-- Local equally coloured neighbour in direction `d`. -/
def LP (P : List (List Cell)) (d : Dir) (v : Cell) : Prop :=
  ∃ u, nbDir d (loc v) = some u ∧ u.1 < 13 ∧ u.2 < 13 ∧
    lcol (cfgAt P (tileOf v)) u = lcol (cfgAt P (tileOf v)) (loc v)

/-- Crossing to the next tile through the port of side `d`. -/
def CP (P : List (List Cell)) (d : Dir) (v : Cell) : Prop :=
  loc v = d.port ∧ d ∈ tileDirs P (tileOf v)

lemma loc_lt' (v : Cell) : (loc v).1 < 13 ∧ (loc v).2 < 13 := mem_allLocal.1 (loc_mem v)

section
variable (hwf : I.WF) (hP : I.IsZZSolution P)
include hwf hP

lemma dir_E {v : Cell} (hv : (reduce I).InGrid v) : GP I P .E v ↔ LP P .E v ∨ CP P .E v := by
  obtain ⟨hl1, hl2⟩ := loc_lt' v
  simp only [GP, LP, CP, nbDir, Option.some.injEq, exists_eq_left']
  by_cases hw : (loc v).1 < 12
  · have htile : tileOf (v.1 + 1, v.2) = tileOf v := by
      simp only [tileOf, loc, K, Prod.mk.injEq, and_true, true_and] at hw ⊢; omega
    have hloc : loc (v.1 + 1, v.2) = ((loc v).1 + 1, (loc v).2) := by
      simp only [loc, K, Prod.mk.injEq, and_true, true_and] at hw ⊢; omega
    have hu : (reduce I).InGrid (v.1 + 1, v.2) := reduce_inGrid.2 (htile ▸ reduce_inGrid.1 hv)
    rw [touchlessCol_same_tile hwf hP hu hv htile]
    unfold code
    rw [htile, hloc]
    have hnC : ¬ loc v = Dir.E.port := fun h => by rw [h] at hw; simp [Dir.port] at hw
    constructor
    · rintro ⟨-, h⟩; exact Or.inl ⟨by omega, by omega, h⟩
    · rintro (⟨-, -, h⟩ | ⟨h, -⟩)
      · exact ⟨hu, h⟩
      · exact absurd h hnC
  · have hw12 : (loc v).1 = 12 := by omega
    have htile : tileOf (v.1 + 1, v.2) = ((tileOf v).1 + 1, (tileOf v).2) := by
      simp only [tileOf, loc, K, Prod.mk.injEq, and_true, true_and] at hw12 ⊢; omega
    have hloc : loc (v.1 + 1, v.2) = (0, (loc v).2) := by
      simp only [loc, K, Prod.mk.injEq, and_true, true_and] at hw12 ⊢; omega
    have hne : tileOf (v.1 + 1, v.2) ≠ tileOf v := by
      rw [htile]; intro h; have := congrArg Prod.fst h; simp only at this; omega
    constructor
    · rintro ⟨hu, h⟩
      obtain ⟨-, hc, -⟩ := (touchlessCol_cross hwf hP hu hv hne).1 h
      have hb := border_code hwf hP hv (Or.inr (Or.inl hw12)) hc
      have hport : loc v = Dir.E.port := by
        simp only [List.mem_cons, List.not_mem_nil, or_false] at hb
        rcases hb with h | h | h | h <;> rw [h] at hw12 ⊢ <;> simp_all [Dir.port]
      exact Or.inr ⟨hport, (port_code hwf hP hv hport).1 hc⟩
    · rintro (⟨h, -⟩ | ⟨hport, hd⟩)
      · omega
      · obtain ⟨t', ht', hgt', hopp, hpc⟩ := dir_link hwf hP hd
        simp only [nbDir, Option.some.injEq] at ht'
        have hu : (reduce I).InGrid (v.1 + 1, v.2) := reduce_inGrid.2 (by rw [htile, ht']; exact hgt')
        refine ⟨hu, (touchlessCol_cross hwf hP hu hv hne).2 ⟨?_, (port_code hwf hP hv hport).2 hd, ?_⟩⟩
        · have hlu : loc (v.1 + 1, v.2) = Dir.W.port := by
            rw [hloc]; simp only [Dir.port] at hport ⊢; rw [hport]
          rw [port_code hwf hP hu hlu, htile, ht']
          exact hopp
        · rw [htile, ht']; exact hpc

lemma dir_S {v : Cell} (hv : (reduce I).InGrid v) : GP I P .S v ↔ LP P .S v ∨ CP P .S v := by
  obtain ⟨hl1, hl2⟩ := loc_lt' v
  simp only [GP, LP, CP, nbDir, Option.some.injEq, exists_eq_left']
  by_cases hw : (loc v).2 < 12
  · have htile : tileOf (v.1, v.2 + 1) = tileOf v := by
      simp only [tileOf, loc, K, Prod.mk.injEq, and_true, true_and] at hw ⊢; omega
    have hloc : loc (v.1, v.2 + 1) = ((loc v).1, (loc v).2 + 1) := by
      simp only [loc, K, Prod.mk.injEq, and_true, true_and] at hw ⊢; omega
    have hu : (reduce I).InGrid (v.1, v.2 + 1) := reduce_inGrid.2 (htile ▸ reduce_inGrid.1 hv)
    rw [touchlessCol_same_tile hwf hP hu hv htile]
    unfold code
    rw [htile, hloc]
    have hnC : ¬ loc v = Dir.S.port := fun h => by rw [h] at hw; simp [Dir.port] at hw
    constructor
    · rintro ⟨-, h⟩; exact Or.inl ⟨by omega, by omega, h⟩
    · rintro (⟨-, -, h⟩ | ⟨h, -⟩)
      · exact ⟨hu, h⟩
      · exact absurd h hnC
  · have hw12 : (loc v).2 = 12 := by omega
    have htile : tileOf (v.1, v.2 + 1) = ((tileOf v).1, (tileOf v).2 + 1) := by
      simp only [tileOf, loc, K, Prod.mk.injEq, and_true, true_and] at hw12 ⊢; omega
    have hloc : loc (v.1, v.2 + 1) = ((loc v).1, 0) := by
      simp only [loc, K, Prod.mk.injEq, and_true, true_and] at hw12 ⊢; omega
    have hne : tileOf (v.1, v.2 + 1) ≠ tileOf v := by
      rw [htile]; intro h; have := congrArg Prod.snd h; simp only at this; omega
    constructor
    · rintro ⟨hu, h⟩
      obtain ⟨-, hc, -⟩ := (touchlessCol_cross hwf hP hu hv hne).1 h
      have hb := border_code hwf hP hv (Or.inr (Or.inr (Or.inr hw12))) hc
      have hport : loc v = Dir.S.port := by
        simp only [List.mem_cons, List.not_mem_nil, or_false] at hb
        rcases hb with h | h | h | h <;> rw [h] at hw12 ⊢ <;> simp_all [Dir.port]
      exact Or.inr ⟨hport, (port_code hwf hP hv hport).1 hc⟩
    · rintro (⟨-, h, -⟩ | ⟨hport, hd⟩)
      · omega
      · obtain ⟨t', ht', hgt', hopp, hpc⟩ := dir_link hwf hP hd
        simp only [nbDir, Option.some.injEq] at ht'
        have hu : (reduce I).InGrid (v.1, v.2 + 1) := reduce_inGrid.2 (by rw [htile, ht']; exact hgt')
        refine ⟨hu, (touchlessCol_cross hwf hP hu hv hne).2 ⟨?_, (port_code hwf hP hv hport).2 hd, ?_⟩⟩
        · have hlu : loc (v.1, v.2 + 1) = Dir.N.port := by
            rw [hloc]; simp only [Dir.port] at hport ⊢; rw [hport]
          rw [port_code hwf hP hu hlu, htile, ht']
          exact hopp
        · rw [htile, ht']; exact hpc

lemma dir_W {v : Cell} (hv : (reduce I).InGrid v) : GP I P .W v ↔ LP P .W v ∨ CP P .W v := by
  obtain ⟨hl1, hl2⟩ := loc_lt' v
  by_cases hw : 0 < (loc v).1
  · have hv1 : 0 < v.1 := by simp only [loc, K] at hw; omega
    simp only [GP, LP, CP, nbDir, hv1, hw, if_true, Option.some.injEq, exists_eq_left']
    have htile : tileOf (v.1 - 1, v.2) = tileOf v := by
      simp only [tileOf, loc, K, Prod.mk.injEq, and_true, true_and] at hw ⊢; omega
    have hloc : loc (v.1 - 1, v.2) = ((loc v).1 - 1, (loc v).2) := by
      simp only [loc, K, Prod.mk.injEq, and_true, true_and] at hw ⊢; omega
    have hu : (reduce I).InGrid (v.1 - 1, v.2) := reduce_inGrid.2 (htile ▸ reduce_inGrid.1 hv)
    rw [touchlessCol_same_tile hwf hP hu hv htile]
    unfold code
    rw [htile, hloc]
    have hnC : ¬ loc v = Dir.W.port := fun h => by rw [h] at hw; simp [Dir.port] at hw
    constructor
    · rintro ⟨-, h⟩; exact Or.inl ⟨by omega, by omega, h⟩
    · rintro (⟨-, -, h⟩ | ⟨h, -⟩)
      · exact ⟨hu, h⟩
      · exact absurd h hnC
  · have hw0 : (loc v).1 = 0 := by omega
    have hLP : ¬ LP P .W v := by simp [LP, nbDir, hw0]
    by_cases hv1 : 0 < v.1
    · simp only [GP, CP, nbDir, hv1, if_true, Option.some.injEq, exists_eq_left']
      have htile : tileOf (v.1 - 1, v.2) = ((tileOf v).1 - 1, (tileOf v).2) := by
        simp only [tileOf, loc, K, Prod.mk.injEq, and_true, true_and] at hw0 ⊢; omega
      have hloc : loc (v.1 - 1, v.2) = (12, (loc v).2) := by
        simp only [loc, K, Prod.mk.injEq, and_true, true_and] at hw0 ⊢; omega
      have hne : tileOf (v.1 - 1, v.2) ≠ tileOf v := by
        rw [htile]; intro h; have := congrArg Prod.fst h; simp only [tileOf, loc, K] at this hw0
        omega
      constructor
      · rintro ⟨hu, h⟩
        obtain ⟨-, hc, -⟩ := (touchlessCol_cross hwf hP hu hv hne).1 h
        have hb := border_code hwf hP hv (Or.inl hw0) hc
        have hport : loc v = Dir.W.port := by
          simp only [List.mem_cons, List.not_mem_nil, or_false] at hb
          rcases hb with h | h | h | h <;> rw [h] at hw0 ⊢ <;> simp_all [Dir.port]
        exact Or.inr ⟨hport, (port_code hwf hP hv hport).1 hc⟩
      · rintro (h | ⟨hport, hd⟩)
        · exact absurd h hLP
        · obtain ⟨t', ht', hgt', hopp, hpc⟩ := dir_link hwf hP hd
          simp only [nbDir] at ht'
          split at ht'
          · simp only [Option.some.injEq] at ht'
            have hu : (reduce I).InGrid (v.1 - 1, v.2) :=
              reduce_inGrid.2 (by rw [htile, ht']; exact hgt')
            refine ⟨hu, (touchlessCol_cross hwf hP hu hv hne).2 ⟨?_, (port_code hwf hP hv hport).2 hd, ?_⟩⟩
            · have hlu : loc (v.1 - 1, v.2) = Dir.E.port := by
                rw [hloc]; simp only [Dir.port] at hport ⊢; rw [hport]
              rw [port_code hwf hP hu hlu, htile, ht']
              exact hopp
            · rw [htile, ht']; exact hpc
          · exact absurd ht' (by simp)
    · have hv0 : v.1 = 0 := by omega
      simp only [GP, CP, nbDir, hv1, if_false, reduceCtorEq, false_and, exists_false, false_iff,
        not_or]
      refine ⟨hLP, ?_⟩
      rintro ⟨-, hd⟩
      obtain ⟨t', ht', -⟩ := dir_link hwf hP hd
      simp only [nbDir, tileOf, hv0, Nat.zero_div, lt_self_iff_false, if_false, reduceCtorEq] at ht'

lemma dir_N {v : Cell} (hv : (reduce I).InGrid v) : GP I P .N v ↔ LP P .N v ∨ CP P .N v := by
  obtain ⟨hl1, hl2⟩ := loc_lt' v
  by_cases hw : 0 < (loc v).2
  · have hv1 : 0 < v.2 := by simp only [loc, K] at hw; omega
    simp only [GP, LP, CP, nbDir, hv1, hw, if_true, Option.some.injEq, exists_eq_left']
    have htile : tileOf (v.1, v.2 - 1) = tileOf v := by
      simp only [tileOf, loc, K, Prod.mk.injEq, and_true, true_and] at hw ⊢; omega
    have hloc : loc (v.1, v.2 - 1) = ((loc v).1, (loc v).2 - 1) := by
      simp only [loc, K, Prod.mk.injEq, and_true, true_and] at hw ⊢; omega
    have hu : (reduce I).InGrid (v.1, v.2 - 1) := reduce_inGrid.2 (htile ▸ reduce_inGrid.1 hv)
    rw [touchlessCol_same_tile hwf hP hu hv htile]
    unfold code
    rw [htile, hloc]
    have hnC : ¬ loc v = Dir.N.port := fun h => by rw [h] at hw; simp [Dir.port] at hw
    constructor
    · rintro ⟨-, h⟩; exact Or.inl ⟨by omega, by omega, h⟩
    · rintro (⟨-, -, h⟩ | ⟨h, -⟩)
      · exact ⟨hu, h⟩
      · exact absurd h hnC
  · have hw0 : (loc v).2 = 0 := by omega
    have hLP : ¬ LP P .N v := by simp [LP, nbDir, hw0]
    by_cases hv1 : 0 < v.2
    · simp only [GP, CP, nbDir, hv1, if_true, Option.some.injEq, exists_eq_left']
      have htile : tileOf (v.1, v.2 - 1) = ((tileOf v).1, (tileOf v).2 - 1) := by
        simp only [tileOf, loc, K, Prod.mk.injEq, and_true, true_and] at hw0 ⊢; omega
      have hloc : loc (v.1, v.2 - 1) = ((loc v).1, 12) := by
        simp only [loc, K, Prod.mk.injEq, and_true, true_and] at hw0 ⊢; omega
      have hne : tileOf (v.1, v.2 - 1) ≠ tileOf v := by
        rw [htile]; intro h; have := congrArg Prod.snd h; simp only [tileOf, loc, K] at this hw0
        omega
      constructor
      · rintro ⟨hu, h⟩
        obtain ⟨-, hc, -⟩ := (touchlessCol_cross hwf hP hu hv hne).1 h
        have hb := border_code hwf hP hv (Or.inr (Or.inr (Or.inl hw0))) hc
        have hport : loc v = Dir.N.port := by
          simp only [List.mem_cons, List.not_mem_nil, or_false] at hb
          rcases hb with h | h | h | h <;> rw [h] at hw0 ⊢ <;> simp_all [Dir.port]
        exact Or.inr ⟨hport, (port_code hwf hP hv hport).1 hc⟩
      · rintro (h | ⟨hport, hd⟩)
        · exact absurd h hLP
        · obtain ⟨t', ht', hgt', hopp, hpc⟩ := dir_link hwf hP hd
          simp only [nbDir] at ht'
          split at ht'
          · simp only [Option.some.injEq] at ht'
            have hu : (reduce I).InGrid (v.1, v.2 - 1) :=
              reduce_inGrid.2 (by rw [htile, ht']; exact hgt')
            refine ⟨hu, (touchlessCol_cross hwf hP hu hv hne).2 ⟨?_, (port_code hwf hP hv hport).2 hd, ?_⟩⟩
            · have hlu : loc (v.1, v.2 - 1) = Dir.S.port := by
                rw [hloc]; simp only [Dir.port] at hport ⊢; rw [hport]
              rw [port_code hwf hP hu hlu, htile, ht']
              exact hopp
            · rw [htile, ht']; exact hpc
          · exact absurd ht' (by simp)
    · have hv0 : v.2 = 0 := by omega
      simp only [GP, CP, nbDir, hv1, if_false, reduceCtorEq, false_and, exists_false, false_iff,
        not_or]
      refine ⟨hLP, ?_⟩
      rintro ⟨-, hd⟩
      obtain ⟨t', ht', -⟩ := dir_link hwf hP hd
      simp only [nbDir, tileOf, hv0, Nat.zero_div, lt_self_iff_false, if_false, reduceCtorEq] at ht'

omit hwf hP in
lemma ports_not_localTerms (d : Dir) : d.port ∉ localTerms := by cases d <;> decide

omit hwf hP in
lemma center_not_port (d : Dir) : d.port ≠ center := by cases d <;> decide

omit hwf hP in
lemma port_inj (d d' : Dir) (h : d.port = d'.port) : d = d' := by
  cases d <;> cases d' <;> simp_all [Dir.port]

omit hwf hP in
lemma lp_cp_disjoint {v : Cell} (d : Dir) : ¬ (LP P d v ∧ CP P d v) := by
  rintro ⟨⟨u, hu, hu1, hu2, -⟩, h2, -⟩
  rw [h2] at hu
  cases d <;> simp [nbDir, Dir.port, Prod.ext_iff] at hu <;> omega

open Classical in
/-- **(G1)** for the colouring of `f(I)`. -/
theorem forward_g1 {v : Cell} (hv : (reduce I).InGrid v) :
    (((reduce I).nbrs v).filter fun u => decide (touchlessCol I P u = touchlessCol I P v)).length =
      (reduce I).reqDeg v := by
  have ht := reduce_inGrid.1 hv
  have hok := localOK_at hwf hP ht
  have hG : (((reduce I).nbrs v).filter fun u => decide (touchlessCol I P u = touchlessCol I P v)).length =
      (allDirs.filter fun d => decide (GP I P d v)).length := by
    rw [nbrs_eq, List.filter_filter, count_filterMap]
    congr 1
    apply List.filter_congr
    intro d _
    cases h : nbDir d v
    · simp [GP, h]
    · apply Bool.eq_iff_iff.2; simp [GP, h, and_comm]
  have hL : (allDirs.filter fun d => decide (LP P d v)).length =
      reqLocal (cfgAt P (tileOf v)) (tileDirs P (tileOf v))
        (decide ((tileDirs P (tileOf v)).length = 1)) (loc v) := by
    rw [← hok.deg _ (loc_mem v), localNbrs_eq, List.filter_filter, count_filterMap]
    congr 1
    apply List.filter_congr
    intro d _
    cases h : nbDir d (loc v)
    · simp [LP, h]
    · apply Bool.eq_iff_iff.2
      simp [LP, h]
      constructor <;> rintro ⟨h1, h2, h3⟩ <;>
        exact ⟨by assumption, by assumption, by assumption⟩
  have hsplit : (allDirs.filter fun d => decide (GP I P d v)).length =
      (allDirs.filter fun d => decide (LP P d v)).length +
        (allDirs.filter fun d => decide (CP P d v)).length := by
    rw [← count_or]
    · congr 1
      apply List.filter_congr
      intro d _
      have : GP I P d v ↔ LP P d v ∨ CP P d v := by
        cases d
        exacts [dir_E hwf hP hv, dir_S hwf hP hv, dir_W hwf hP hv, dir_N hwf hP hv]
      simp [this]
    · intro d _ h
      simp only [decide_eq_true_eq] at h
      exact lp_cp_disjoint d h
  rw [hG, hsplit, hL]
  have hterm : (tileDirs P (tileOf v)).length = 1 ↔ tileOf v ∈ I.terminals :=
    (tileDirs_valid hwf hP ht).2
  have hmem : v ∈ (reduce I).terminals ↔
      loc v ∈ localTerms ∨ (loc v = center ∧ tileOf v ∈ I.terminals) := by
    rw [mem_terminals_reduce]; simp [mem_tiles.2 ht]
  unfold reqLocal
  by_cases hA : loc v ∈ localTerms
  · have hnp : ∀ d : Dir, ¬ loc v = d.port := fun d h => ports_not_localTerms d (h ▸ hA)
    have hc : (allDirs.filter fun d => decide (CP P d v)).length = 0 := by
      simp [allDirs, CP, hnp]
    rw [Instance.reqDeg, if_pos (hmem.2 (Or.inl hA)), hc]
    simp [hA, List.contains_iff_mem]
  · by_cases hB : loc v = center
    · have hnp : ∀ d : Dir, ¬ loc v = d.port := fun d h => center_not_port d (h.symm.trans hB)
      have hc : (allDirs.filter fun d => decide (CP P d v)).length = 0 := by
        simp [allDirs, CP, hnp]
      have h16 : lcol (cfgAt P (tileOf v)) (loc v) = 16 := by rw [hB]; exact hok.center
      have hnm : ¬ loc v ∈ (tileDirs P (tileOf v)).map Dir.port := by
        rw [List.mem_map]; rintro ⟨d, -, h⟩; exact hnp d h.symm
      rw [hc]
      by_cases hT : tileOf v ∈ I.terminals
      · rw [Instance.reqDeg, if_pos (hmem.2 (Or.inr ⟨hB, hT⟩)), hB]
        simp [List.contains_iff_mem, center_not_mem_localTerms, hok.center, hterm.2 hT]
      · have hnt : ¬ (tileDirs P (tileOf v)).length = 1 := fun h => hT (hterm.1 h)
        have hnmem : v ∉ (reduce I).terminals := by
          rw [hmem]; rintro (h | ⟨-, h⟩); exacts [hA h, hT h]
        rw [Instance.reqDeg, if_neg hnmem]
        rw [hB] at hnm ⊢
        simp [List.contains_iff_mem, center_not_mem_localTerms, hok.center, hnt, hnm]
    · have hnmem : v ∉ (reduce I).terminals := by
        rw [hmem]; rintro (h | ⟨h, -⟩); exacts [hA h, hB h]
      rw [Instance.reqDeg, if_neg hnmem]
      by_cases hC : ∃ d : Dir, loc v = d.port
      · obtain ⟨d, hd⟩ := hC
        have hc : (allDirs.filter fun d' => decide (CP P d' v)).length =
            if d ∈ tileDirs P (tileOf v) then 1 else 0 := by
          simp only [CP, hd]
          by_cases hdd : d ∈ tileDirs P (tileOf v) <;> cases d <;>
            simp [allDirs, Dir.port, hdd]
        have hport := hok.ports d
        rw [← hd] at hport
        have hcontains : (loc v ∈ (tileDirs P (tileOf v)).map Dir.port) ↔
            d ∈ tileDirs P (tileOf v) := by
          rw [List.mem_map]
          constructor
          · rintro ⟨d', hd', he⟩
            rw [hd] at he
            exact port_inj _ _ he ▸ hd'
          · intro h; exact ⟨d, h, hd.symm⟩
        rw [hc]
        by_cases hdd : d ∈ tileDirs P (tileOf v)
        · simp [hA, hB, hdd, hport.2 hdd, List.contains_iff_mem, hcontains]
        · have h16 : ¬ lcol (cfgAt P (tileOf v)) (loc v) = 16 := fun h => hdd (hport.1 h)
          simp [hA, hB, hdd, h16]
      · have hnp : ∀ d : Dir, ¬ loc v = d.port := fun d h => hC ⟨d, h⟩
        have hc : (allDirs.filter fun d => decide (CP P d v)).length = 0 := by
          simp [allDirs, CP, hnp]
        have hnm : ¬ loc v ∈ (tileDirs P (tileOf v)).map Dir.port := by
          rw [List.mem_map]; rintro ⟨d, -, h⟩; exact hnp d h.symm
        rw [hc]
        simp [hA, hB, List.contains_iff_mem, hnm]

end

end TouchlessNumberlink

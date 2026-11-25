import TouchlessNP.BackExc

/-!
# Backward direction, part 9: colours of the active ports

With Lemma 3 and Lemma 4, every active port carries a colour of the original instance, all
active ports of a tile carry the same colour, and the active port of a terminal tile carries
the colour of its terminal.
-/

set_option linter.constructorNameAsVariable false
set_option linter.unusedSectionVars false
set_option maxRecDepth 20000

namespace TouchlessNumberlink

open Relation

variable {I : Instance} {col : Cell → ℕ}

/-! ## Data of a tile -/

lemma fill_bool : (List.range 16).all (fun j => match fillPairs[j]? with
    | some q => regionLocal.contains q.1 && regionLocal.contains q.2 &&
        localTerms.contains q.1 && localTerms.contains q.2 && q.1 != q.2
    | none => false) = true := by decide +kernel

lemma fill_props {j : ℕ} (hj : j < 16) {q : Cell × Cell} (hq : fillPairs[j]? = some q) :
    q.1 ∈ regionLocal ∧ q.2 ∈ regionLocal ∧ q.1 ∈ localTerms ∧ q.2 ∈ localTerms ∧
      q.1 ≠ q.2 := by
  have := List.all_eq_true.1 fill_bool j (List.mem_range.2 hj)
  rw [hq] at this
  simpa [List.contains_iff_mem, Bool.and_eq_true, bne_iff_ne, and_assoc] using this

lemma fill_exists {j : ℕ} (hj : j < 16) : ∃ q, fillPairs[j]? = some q :=
  ⟨_, List.getElem?_eq_getElem (by simp [fillPairs]; omega)⟩

lemma localTerms_bool : localTerms.all (fun w => wallCells.contains w ||
    (List.range 16).any (fun j => match fillPairs[j]? with
      | some q => w == q.1 || w == q.2
      | none => false)) = true := by decide +kernel

lemma localTerm_fill {w : Cell} (hw : w ∈ localTerms) (hnw : w ∉ wallCells) :
    ∃ j < 16, ∃ q, fillPairs[j]? = some q ∧ (w = q.1 ∨ w = q.2) := by
  have h := List.all_eq_true.1 localTerms_bool w hw
  simp only [Bool.or_eq_true, List.contains_iff_mem, List.any_eq_true, List.mem_range] at h
  rcases h with h | ⟨j, hj, h⟩
  · exact absurd h hnw
  · revert h
    cases hq : fillPairs[j]? with
    | none => simp
    | some q =>
      intro h
      simp only [Bool.or_eq_true, beq_iff_eq] at h
      exact ⟨j, hj, q, hq, h⟩

lemma center_region : center ∈ regionLocal := by decide +kernel

lemma base_ge (s : Cell) : I.pairs.length ≤ base I s := by unfold base; omega

/-! ## Active ports as a finite set -/

open Classical in
/-- The active ports of tile `t`. -/
noncomputable def actSet (I : Instance) (col : Cell → ℕ) (t : Cell) : Finset Dir :=
  allDirs.toFinset.filter fun d => Active I col t d

lemma mem_actSet {t : Cell} {d : Dir} : d ∈ actSet I col t ↔ Active I col t d := by
  unfold actSet; simp [mem_allDirs]

lemma nActive_eq (t : Cell) : nActive I col t = (actSet I col t).card := by
  classical
  unfold nActive
  rw [← List.toFinset_card_of_nodup (allDirs_nodup.filter _)]
  refine congrArg Finset.card (Finset.ext fun d => ?_)
  rw [mem_actSet]
  simp [List.mem_toFinset, List.mem_filter, mem_allDirs]

lemma nActiveC_eq (t : Cell) (c : ℕ) : nActiveC I col t c =
    ((actSet I col t).filter fun d => col (shift t.1 t.2 d.port) = c).card := by
  classical
  unfold nActiveC
  refine congrArg Finset.card (Finset.ext fun d => ?_)
  simp [Finset.mem_filter, mem_actSet, mem_allDirs]

lemma nActiveC_le (t : Cell) (c : ℕ) : nActiveC I col t c ≤ (actSet I col t).card := by
  rw [nActiveC_eq]; exact Finset.card_filter_le _ _

lemma nActiveC_pos {t : Cell} {c : ℕ} {d : Dir} (h : Active I col t d)
    (hc : col (shift t.1 t.2 d.port) = c) : 0 < nActiveC I col t c := by
  rw [nActiveC_eq]; exact Finset.card_pos.2 ⟨d, Finset.mem_filter.2 ⟨mem_actSet.2 h, hc⟩⟩

lemma nActiveC_all {t : Cell} {c : ℕ} (h : (actSet I col t).card ≤ nActiveC I col t c)
    {d : Dir} (hd : Active I col t d) : col (shift t.1 t.2 d.port) = c := by
  rw [nActiveC_eq] at h
  have heq := Finset.eq_of_subset_of_card_le (Finset.filter_subset _ _) h
  have hm := mem_actSet.2 hd
  rw [← heq] at hm
  exact (Finset.mem_filter.1 hm).2

lemma parity_two {F : Finset Cell} {n : ℕ} {a b : Cell} (h : (F.card + n) % 2 = 0)
    (hab : a ≠ b) (hF : ∀ w, w ∈ F ↔ w = a ∨ w = b) : n % 2 = 0 := by
  have : F = {a, b} := Finset.ext fun w => by simp [hF]
  rw [this, Finset.card_pair hab] at h; omega

lemma parity_zero {F : Finset Cell} {n : ℕ} (h : (F.card + n) % 2 = 0) (hF : ∀ w, w ∉ F) :
    n % 2 = 0 := by
  have : F.card = 0 := Finset.card_eq_zero.2 (Finset.ext fun w => by simp [hF])
  rw [this] at h; omega

lemma parity_one {F : Finset Cell} {n : ℕ} {a : Cell} (h : (F.card + n) % 2 = 0)
    (hF : ∀ w, w ∈ F ↔ w = a) : n % 2 = 1 := by
  have : F = {a} := Finset.ext fun w => by simp [hF]
  rw [this, Finset.card_singleton] at h; omega

section
variable (hwf : I.WF) (hs : (reduce I).IsTouchlessSolution col)
include hwf hs

/-! ## Colours of terminals -/

lemma zz_center_col {i : ℕ} (hi : i < I.pairs.length) :
    col (centerOf (I.pairs[i]).1) = i ∧ col (centerOf (I.pairs[i]).2) = i := by
  have h := reduce_pairs_orig (I := I) hi
  obtain ⟨hlt, hget⟩ := List.getElem?_eq_some_iff.1 h
  have hterm := hs.term ⟨i, hlt⟩
  simp only [List.get_eq_getElem, hget] at hterm
  exact hterm

lemma center_col_lt {t : Cell} (ht : t ∈ I.terminals) :
    col (shift t.1 t.2 center) < I.pairs.length := by
  unfold Instance.terminals at ht
  obtain ⟨p, hp, ht⟩ := List.mem_flatMap.1 ht
  obtain ⟨i, hi, rfl⟩ := List.getElem_of_mem hp
  have h := zz_center_col hwf hs hi
  unfold centerOf at h
  simp only [List.mem_cons, List.not_mem_nil, or_false] at ht
  rcases ht with rfl | rfl
  · rw [h.1]; exact hi
  · rw [h.2]; exact hi

lemma localTerm_col {t w : Cell} (ht : I.InGrid t) (hw : w ∈ regionLocal)
    (hlt : w ∈ localTerms) :
    ∃ j < 16, ∃ q, fillPairs[j]? = some q ∧ (w = q.1 ∨ w = q.2) ∧
      col (shift t.1 t.2 w) = base I t + j := by
  obtain ⟨j, hj, q, hq, hwq⟩ := localTerm_fill hlt (mem_regionLocal.1 hw).2
  have hfc := fill_color hs ht hj hq
  refine ⟨j, hj, q, hq, hwq, ?_⟩
  rcases hwq with rfl | rfl
  exacts [hfc.1, hfc.2]

/-- A colour in the region of tile `s` belongs to an active port, is a filler colour of `s`,
or is the colour of the terminal in the centre of `s`. -/
lemma region_color {s w : Cell} (hsg : I.InGrid s) (hw : w ∈ regionLocal) :
    (∃ d, Active I col s d ∧ col (shift s.1 s.2 d.port) = col (shift s.1 s.2 w)) ∨
    (∃ j < 16, col (shift s.1 s.2 w) = base I s + j) ∨
    (s ∈ I.terminals ∧ col (shift s.1 s.2 w) = col (shift s.1 s.2 center)) := by
  have hl := mem_allLocal.1 (mem_regionLocal.1 hw).1
  have hxg := grid_shift hsg hw
  have hxs : tileOf (shift s.1 s.2 w) = s := tileOf_shift hl
  have hxR : loc (shift s.1 s.2 w) ∉ wallCells := by
    rw [loc_shift hl]; exact (mem_regionLocal.1 hw).2
  by_cases hout : ∃ y, (reduce I).InGrid y ∧ tileOf y ≠ s ∧ col y = col (shift s.1 s.2 w)
  · obtain ⟨y, hyg, hys, hcy⟩ := hout
    exact Or.inl (cross_port hwf hs hxg hxs hxR hyg hys hcy)
  · push_neg at hout
    right
    have hrange := hs.range _ hxg
    have hT := ((reduce I).terminal_mem ⟨_, hrange⟩).1
    have hcT : col ((reduce I).pairs.get ⟨_, hrange⟩).1 = col (shift s.1 s.2 w) :=
      (hs.term ⟨_, hrange⟩).1
    generalize ((reduce I).pairs.get ⟨_, hrange⟩).1 = x at hT hcT
    have hxg' := (reduce_wf I hwf).1 _ hT
    have hxs' : tileOf x = s := by
      by_contra hne
      exact hout x hxg' hne hcT
    have hxR' := region_of_same hwf hs hxg' hxg hxR hcT
    have hxe : shift s.1 s.2 (loc x) = x := by rw [← hxs']; exact shift_tileOf_loc x
    rcases mem_terminals_reduce.1 hT with ⟨hlt, -⟩ | ⟨hlc, htt⟩
    · obtain ⟨j, hj, q, hq, hwq⟩ := localTerm_fill hlt hxR'
      have hfc := fill_color hs hsg hj hq
      refine Or.inl ⟨j, hj, ?_⟩
      rw [← hcT, ← hxe]
      rcases hwq with h | h <;> rw [h]
      exacts [hfc.1, hfc.2]
    · refine Or.inr ⟨by rw [← hxs']; exact htt, ?_⟩
      rw [← hcT, ← hxe, hlc]

/-! ## Counting active ports -/

lemma actSet_card {t : Cell} (ht : I.InGrid t) :
    (actSet I col t).card = if t ∈ I.terminals then 1 else 2 := by
  have h := lemma3 hwf hs ht
  rw [nActive_eq] at h
  split_ifs at h ⊢ <;> omega

lemma exists_active {t : Cell} (ht : I.InGrid t) : ∃ d, Active I col t d := by
  have h := actSet_card hwf hs ht
  have hpos : 0 < (actSet I col t).card := by split_ifs at h <;> omega
  obtain ⟨d, hd⟩ := Finset.card_pos.1 hpos
  exact ⟨d, mem_actSet.1 hd⟩

lemma active_unique_term {t : Cell} (ht : I.InGrid t) (hT : t ∈ I.terminals) {d d' : Dir}
    (h1 : Active I col t d) (h2 : Active I col t d') : d = d' := by
  have h := actSet_card hwf hs ht
  rw [if_pos hT] at h
  exact Finset.card_le_one.1 (le_of_eq h) d (mem_actSet.2 h1) d' (mem_actSet.2 h2)

lemma active_three {t : Cell} (ht : I.InGrid t) {d1 d2 d3 : Dir} (h1 : Active I col t d1)
    (h2 : Active I col t d2) (h3 : Active I col t d3) (h12 : d1 ≠ d2) (h13 : d1 ≠ d3)
    (h23 : d2 ≠ d3) : False := by
  have h := actSet_card hwf hs ht
  have : 2 < (actSet I col t).card := Finset.two_lt_card.2
    ⟨d1, mem_actSet.2 h1, d2, mem_actSet.2 h2, d3, mem_actSet.2 h3, h12, h13, h23⟩
  split_ifs at h <;> omega

lemma active_two_free {t : Cell} (ht : I.InGrid t) (hT : t ∉ I.terminals) :
    ∃ a b, a ≠ b ∧ ∀ d, Active I col t d ↔ d = a ∨ d = b := by
  have h := actSet_card hwf hs ht
  rw [if_neg hT] at h
  obtain ⟨a, b, hab, hset⟩ := Finset.card_eq_two.1 h
  refine ⟨a, b, hab, fun d => ?_⟩
  rw [← mem_actSet, hset]; simp

/-! ## Parities from Lemma 3 -/

lemma parity_fill {t : Cell} (ht : I.InGrid t) {j : ℕ} (hj : j < 16) :
    nActiveC I col t (base I t + j) % 2 = 0 := by
  obtain ⟨q, hq⟩ := fill_exists hj
  obtain ⟨hq1, hq2, hq1t, hq2t, hne⟩ := fill_props hj hq
  have hfc := fill_color hs ht hj hq
  refine parity_two (lemma3_color hwf hs ht _) hne fun w => ?_
  simp only [Finset.mem_filter, List.mem_toFinset, colQ, decide_eq_true_eq, termL]
  constructor
  · rintro ⟨hw, hc, hlt | ⟨rfl, hb⟩⟩
    · obtain ⟨j', hj', q', hq', hwq, hc'⟩ := localTerm_col hwf hs ht hw hlt
      have : j' = j := by omega
      subst this
      obtain rfl := Option.some.inj (hq.symm.trans hq')
      exact hwq
    · have := center_col_lt hwf hs hb
      have := base_ge (I := I) t
      omega
  · rintro (rfl | rfl)
    · exact ⟨hq1, hfc.1, Or.inl hq1t⟩
    · exact ⟨hq2, hfc.2, Or.inl hq2t⟩

lemma parity_zz_free {t : Cell} (ht : I.InGrid t) (hT : t ∉ I.terminals) {c : ℕ}
    (hc : c < I.pairs.length) : nActiveC I col t c % 2 = 0 := by
  refine parity_zero (lemma3_color hwf hs ht c) fun w hw => ?_
  simp only [Finset.mem_filter, List.mem_toFinset, colQ, decide_eq_true_eq, termL] at hw
  obtain ⟨hw, hcw, hlt | ⟨-, hb⟩⟩ := hw
  · obtain ⟨j, -, -, -, -, hc'⟩ := localTerm_col hwf hs ht hw hlt
    have := base_ge (I := I) t
    omega
  · exact hT hb

lemma parity_center {t : Cell} (ht : I.InGrid t) (hT : t ∈ I.terminals) :
    nActiveC I col t (col (shift t.1 t.2 center)) % 2 = 1 := by
  refine parity_one (a := center) (lemma3_color hwf hs ht _) fun w => ?_
  simp only [Finset.mem_filter, List.mem_toFinset, colQ, decide_eq_true_eq, termL]
  constructor
  · rintro ⟨hw, hc, hlt | ⟨h, -⟩⟩
    · obtain ⟨j, -, -, -, -, hc'⟩ := localTerm_col hwf hs ht hw hlt
      have := center_col_lt hwf hs hT
      have := base_ge (I := I) t
      omega
    · exact h
  · rintro rfl
    exact ⟨center_region, rfl, Or.inr ⟨rfl, hT⟩⟩

/-! ## Colours of the active ports -/

/-- No filler leaves its tile (Lemma 3 for terminal tiles, Lemma 4 for free tiles). -/
theorem fill_no_exit {t : Cell} (ht : I.InGrid t) {d : Dir} (hd : Active I col t d) {j : ℕ}
    (hj : j < 16) (hc : col (shift t.1 t.2 d.port) = base I t + j) : False := by
  have hpar := parity_fill hwf hs ht hj
  have hpos := nActiveC_pos hd hc
  have hle := nActiveC_le (I := I) (col := col) t (base I t + j)
  have hcard := actSet_card hwf hs ht
  by_cases hT : t ∈ I.terminals
  · rw [if_pos hT] at hcard; omega
  · rw [if_neg hT] at hcard
    have hcol : ∀ d', Active I col t d' → col (shift t.1 t.2 d'.port) = base I t + j :=
      fun d' hd' => nActiveC_all (by omega) hd'
    obtain ⟨a, b, hab, hact⟩ := active_two_free hwf hs ht hT
    refine no_excursion hwf hs (s := t) (f := j) (a := a) (b := b)
      ⟨ht, hT, hj, hab, hact, hcol a ((hact a).2 (Or.inl rfl)),
        hcol b ((hact b).2 (Or.inr rfl)), ?_⟩
    intro w hw
    rcases region_color hwf hs ht hw with ⟨d', hd', hc'⟩ | ⟨j', hj', hc'⟩ | ⟨hT', -⟩
    · rw [← hc', hcol d' hd']; omega
    · rw [hc']; omega
    · exact absurd hT' hT

/-- Every active port carries a colour of the original instance. -/
theorem active_lt {t : Cell} (ht : I.InGrid t) {d : Dir} (hd : Active I col t d) :
    col (shift t.1 t.2 d.port) < I.pairs.length := by
  have hpl := port_local d
  have hzg := grid_shift ht (port_region d)
  have hzs : tileOf (shift t.1 t.2 d.port) = t := tileOf_shift hpl
  have hzR : loc (shift t.1 t.2 d.port) ∉ wallCells := by
    rw [loc_shift hpl]; exact (mem_regionLocal.1 (port_region d)).2
  have hrange := hs.range _ hzg
  have hT := ((reduce I).terminal_mem ⟨_, hrange⟩).1
  have hcT : col ((reduce I).pairs.get ⟨_, hrange⟩).1 = col (shift t.1 t.2 d.port) :=
    (hs.term ⟨_, hrange⟩).1
  generalize ((reduce I).pairs.get ⟨_, hrange⟩).1 = x at hT hcT
  have hxg := (reduce_wf I hwf).1 _ hT
  have hxR := region_of_same hwf hs hxg hzg hzR hcT
  have hxe : shift (tileOf x).1 (tileOf x).2 (loc x) = x := shift_tileOf_loc x
  rcases mem_terminals_reduce.1 hT with ⟨hlt, -⟩ | ⟨hlc, htt⟩
  · have hug : I.InGrid (tileOf x) := reduce_inGrid.1 hxg
    obtain ⟨j, hj, -, -, -, hcx⟩ :=
      localTerm_col hwf hs hug (mem_regionLocal.2 ⟨loc_mem x, hxR⟩) hlt
    rw [hxe] at hcx
    exfalso
    by_cases hu : tileOf x = t
    · exact fill_no_exit hwf hs ht hd hj (by rw [← hcT, hcx, hu])
    · obtain ⟨d', hd', hc'⟩ := cross_port hwf hs hxg rfl hxR hzg
        (by rw [hzs]; exact Ne.symm hu) hcT.symm
      exact fill_no_exit hwf hs hug hd' hj (by rw [hc', hcx])
  · rw [← hcT, ← hxe, hlc]
    exact center_col_lt hwf hs htt

/-- All active ports of a tile carry the same colour. -/
theorem active_same_col {t : Cell} (ht : I.InGrid t) {d d' : Dir} (hd : Active I col t d)
    (hd' : Active I col t d') : col (shift t.1 t.2 d'.port) = col (shift t.1 t.2 d.port) := by
  by_cases hT : t ∈ I.terminals
  · rw [active_unique_term hwf hs ht hT hd hd']
  · have hpar := parity_zz_free hwf hs ht hT (active_lt hwf hs ht hd)
    have hpos := nActiveC_pos hd rfl
    have hle := nActiveC_le (I := I) (col := col) t (col (shift t.1 t.2 d.port))
    have hcard := actSet_card hwf hs ht
    rw [if_neg hT] at hcard
    exact nActiveC_all (by omega) hd'

/-- The active port of a terminal tile carries the colour of its terminal. -/
theorem active_term_col {i : ℕ} (hi : i < I.pairs.length) {t : Cell}
    (htI : t = (I.pairs[i]).1 ∨ t = (I.pairs[i]).2) {d : Dir} (hd : Active I col t d) :
    col (shift t.1 t.2 d.port) = i := by
  have hT : t ∈ I.terminals := by
    have := I.terminal_mem ⟨i, hi⟩
    simp only [List.get_eq_getElem] at this
    rcases htI with rfl | rfl
    exacts [this.1, this.2]
  have ht := hwf.1 t hT
  have hcen : col (shift t.1 t.2 center) = i := by
    have := zz_center_col hwf hs hi
    unfold centerOf at this
    rcases htI with rfl | rfl
    exacts [this.1, this.2]
  have hpar := parity_center hwf hs ht hT
  rw [hcen] at hpar
  have hpos : 0 < nActiveC I col t i := by omega
  rw [nActiveC_eq] at hpos
  obtain ⟨d0, hd0⟩ := Finset.card_pos.1 hpos
  rw [Finset.mem_filter, mem_actSet] at hd0
  rw [active_unique_term hwf hs ht hT hd hd0.1]
  exact hd0.2

end

end TouchlessNumberlink

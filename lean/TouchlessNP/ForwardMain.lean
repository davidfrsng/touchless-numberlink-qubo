import TouchlessNP.ForwardDirs

/-!
# Forward direction, part 4: terminals, colour range, (G2) and the main forward theorem
-/

namespace TouchlessNumberlink

open Relation

/-! ## Indexing the pairs of `f(I)` -/

lemma getElem?_flatMap_const {α β : Type*} (L : List α) (f : α → List β) (c : ℕ)
    (hc : ∀ a ∈ L, (f a).length = c) {q r : ℕ} (hq : q < L.length) (hr : r < c) :
    (L.flatMap f)[c * q + r]? = (f L[q])[r]? := by
  induction L generalizing q with
  | nil => simp at hq
  | cons a L ih =>
    have ha := hc a List.mem_cons_self
    rcases q with _ | q
    · simp only [List.flatMap_cons, Nat.mul_zero, Nat.zero_add, List.getElem_cons_zero]
      rw [List.getElem?_append_left (by omega)]
    · simp only [List.flatMap_cons, List.getElem_cons_succ]
      rw [List.getElem?_append_right (by rw [ha]; nlinarith)]
      have : c * (q + 1) + r - (f a).length = c * q + r := by rw [ha, Nat.mul_succ]; omega
      rw [this]
      exact ih (fun b hb => hc b (List.mem_cons_of_mem _ hb)) (by simp at hq; omega)

lemma tiles_getElem? {m n a b : ℕ} (ha : a < m) (hb : b < n) :
    (tiles m n)[m * b + a]? = some (a, b) := by
  unfold tiles
  rw [getElem?_flatMap_const _ _ m (by simp) (by simpa using hb) ha]
  simp [ha]

variable {I : Instance} {P : List (List Cell)}

lemma reduce_pairs_orig {i : ℕ} (hi : i < I.pairs.length) :
    (reduce I).pairs[i]? = some (centerOf (I.pairs[i]).1, centerOf (I.pairs[i]).2) := by
  simp only [reduce]
  rw [List.getElem?_append_left (by simpa using hi)]
  simp [hi]

lemma reduce_pairs_tile {a b r : ℕ} (ha : a < I.m) (hb : b < I.n) (hr : r < 28) :
    (reduce I).pairs[I.pairs.length + 28 * (I.m * b + a) + r]? =
      ((fillPairs ++ wallPairs)[r]?).map fun p => (shift a b p.1, shift a b p.2) := by
  simp only [reduce]
  rw [List.getElem?_append_right (by simp only [List.length_map]; omega), List.length_map]
  have : I.pairs.length + 28 * (I.m * b + a) + r - I.pairs.length = 28 * (I.m * b + a) + r := by
    omega
  rw [this, getElem?_flatMap_const _ _ 28 (fun t _ => tilePairs_length t.1 t.2)
    (by rw [tiles_length]; nlinarith) hr]
  have ht : (tiles I.m I.n)[I.m * b + a]'(by rw [tiles_length]; nlinarith) = (a, b) := by
    have := tiles_getElem? (m := I.m) (n := I.n) ha hb
    rw [List.getElem?_eq_some_iff] at this
    exact this.2
  rw [ht]
  simp only [tilePairs, List.getElem?_map]

/-! ## Wall facts -/

lemma wall_facts_bool : (List.range 12).all (fun j => match wallPairs[j]? with
    | some p => decide (p.1 ∈ wallCells ∧ p.2 ∈ wallCells ∧ wallCode p.1 = 17 + j ∧
        wallCode p.2 = 17 + j ∧ p.1.1 < 13 ∧ p.1.2 < 13 ∧ p.2.1 < 13 ∧ p.2.2 < 13 ∧ Adj p.1 p.2)
    | none => false) = true := by
  decide +kernel

lemma wall_facts {j : ℕ} (hj : j < 12) {p : Cell × Cell} (hp : wallPairs[j]? = some p) :
    p.1 ∈ wallCells ∧ p.2 ∈ wallCells ∧ wallCode p.1 = 17 + j ∧ wallCode p.2 = 17 + j ∧
      p.1.1 < 13 ∧ p.1.2 < 13 ∧ p.2.1 < 13 ∧ p.2.2 < 13 ∧ Adj p.1 p.2 := by
  have := List.all_eq_true.1 wall_facts_bool j (List.mem_range.2 hj)
  rw [hp] at this
  simpa using this

/-- A wall code determines the wall pair. -/
lemma wallCode_eq_bool : allLocal.all (fun w => (List.range 12).all fun j =>
    !(wallCode w == 17 + j) || (match wallPairs[j]? with
      | some p => w == p.1 || w == p.2
      | none => false)) = true := by
  decide +kernel

lemma wallCode_eq {w : Cell} (hw : w ∈ allLocal) {j : ℕ} (hj : j < 12) (h : wallCode w = 17 + j) :
    ∃ p, wallPairs[j]? = some p ∧ (w = p.1 ∨ w = p.2) := by
  have := List.all_eq_true.1 (List.all_eq_true.1 wallCode_eq_bool w hw) j (List.mem_range.2 hj)
  simp only [h, beq_self_eq_true, Bool.not_true, Bool.false_or] at this
  revert this
  cases hp : wallPairs[j]? with
  | none => simp
  | some p => intro this; exact ⟨p, rfl, by simpa using this⟩

lemma fill_local {j : ℕ} (hj : j < 16) {p : Cell × Cell} (hp : fillPairs[j]? = some p) :
    p.1.1 < 13 ∧ p.1.2 < 13 ∧ p.2.1 < 13 ∧ p.2.2 < 13 := by
  have hb : (List.range 16).all (fun j => match fillPairs[j]? with
      | some p => decide (p.1.1 < 13 ∧ p.1.2 < 13 ∧ p.2.1 < 13 ∧ p.2.2 < 13)
      | none => false) = true := by decide +kernel
  have := List.all_eq_true.1 hb j (List.mem_range.2 hj)
  rw [hp] at this
  simpa using this

/-! ## Chains give connectivity -/

lemma chain_rtg {Q : Cell → Prop} {l : List Cell} (hl : l.IsChain Adj) (hQ : ∀ x ∈ l, Q x)
    {x y : Cell} (hx : x ∈ l) (hy : y ∈ l) :
    ReflTransGen (fun a b => Q a ∧ Q b ∧ Adj a b) x y := by
  induction l generalizing x y with
  | nil => simp at hx
  | cons a l ih =>
    cases l with
    | nil =>
      simp only [List.mem_singleton] at hx hy
      subst hx; subst hy; exact ReflTransGen.refl
    | cons b l =>
      obtain ⟨hab, hl'⟩ := List.isChain_cons_cons.1 hl
      have hQ' : ∀ z ∈ b :: l, Q z := fun z hz => hQ z (List.mem_cons_of_mem _ hz)
      have hQa := hQ a List.mem_cons_self
      have hQb := hQ' b List.mem_cons_self
      have step : ReflTransGen (fun a b => Q a ∧ Q b ∧ Adj a b) a b :=
        ReflTransGen.single ⟨hQa, hQb, hab⟩
      have step' : ReflTransGen (fun a b => Q a ∧ Q b ∧ Adj a b) b a :=
        ReflTransGen.single ⟨hQb, hQa, adj_symm hab⟩
      rcases List.mem_cons.1 hx with rfl | hx' <;> rcases List.mem_cons.1 hy with rfl | hy'
      · exact ReflTransGen.refl
      · exact step.trans (ih hl' hQ' List.mem_cons_self hy')
      · exact (ih hl' hQ' hx' List.mem_cons_self).trans step'
      · exact ih hl' hQ' hx' hy'

lemma adj_shift {a b : ℕ} {w w' : Cell} : Adj (shift a b w) (shift a b w') ↔ Adj w w' := by
  simp only [Adj, shift, K]; omega

lemma isChain_map_shift {a b : ℕ} {l : List Cell} (hl : l.IsChain Adj) :
    (l.map (shift a b)).IsChain Adj := by
  induction l with
  | nil => exact List.IsChain.nil
  | cons x l ih =>
    cases l with
    | nil => exact List.IsChain.singleton _
    | cons y l =>
      obtain ⟨hxy, hl'⟩ := List.isChain_cons_cons.1 hl
      simp only [List.map_cons] at ih ⊢
      exact List.isChain_cons_cons.2 ⟨adj_shift.2 hxy, ih hl'⟩

lemma touchlessCol_shift {a b : ℕ} {w : Cell} (hw : w.1 < 13 ∧ w.2 < 13) :
    touchlessCol I P (shift a b w) = if lcol (cfgAt P (a, b)) w = 16 then pathColor P (a, b)
      else codeColor I (a, b) (lcol (cfgAt P (a, b)) w) := by
  unfold touchlessCol code
  rw [tileOf_shift hw, loc_shift hw]

lemma port_adj {a b : Cell} {d : Dir} (h : nbDir d a = some b) :
    Adj (shift a.1 a.2 d.port) (shift b.1 b.2 d.opp.port) := by
  rcases a with ⟨x, y⟩
  cases d <;> simp only [nbDir, Option.some.injEq] at h
  · subst h; simp [Adj, shift, Dir.port, Dir.opp, K] <;> omega
  · subst h; simp [Adj, shift, Dir.port, Dir.opp, K] <;> omega
  · split at h
    · rename_i hx
      simp only [Option.some.injEq] at h; subst h; simp [Adj, shift, Dir.port, Dir.opp, K]
      omega
    · simp at h
  · split at h
    · rename_i hy
      simp only [Option.some.injEq] at h; subst h; simp [Adj, shift, Dir.port, Dir.opp, K]
      omega
    · simp at h

section
variable (hwf : I.WF) (hP : I.IsZZSolution P)
include hwf hP

/-- Terminals of `f(I)` carry their own colour. -/
theorem forward_term (i : Fin (reduce I).pairs.length) :
    touchlessCol I P ((reduce I).pairs.get i).1 = i ∧ touchlessCol I P ((reduce I).pairs.get i).2 = i := by
  obtain ⟨i, hi⟩ := i
  simp only [List.get_eq_getElem]
  generalize hpr : (reduce I).pairs[i] = pr
  have hget : (reduce I).pairs[i]? = some pr := by rw [← hpr]; exact List.getElem?_eq_getElem hi
  have hc : center.1 < 13 ∧ center.2 < 13 := by decide
  by_cases hik : i < I.pairs.length
  · rw [reduce_pairs_orig hik, Option.some.injEq] at hget
    rw [← hget]
    have hT := head_at hP hik
    obtain ⟨j, hj, -⟩ := last_at hP hik
    have hgT := at_inGrid hP hT
    have hgT' := at_inGrid hP hj
    simp only [centerOf]
    rw [touchlessCol_shift hc, touchlessCol_shift hc, Prod.mk.eta, Prod.mk.eta,
      (localOK_at hwf hP hgT).center, (localOK_at hwf hP hgT').center]
    simp only [↓reduceIte]
    exact ⟨pathColor_eq hP hT, pathColor_eq hP hj⟩
  · have hlen := (reduce_size I).2.2
    have hs : i - I.pairs.length < 28 * (I.m * I.n) := by
      have : i < (reduce I).pairs.length := hi
      omega
    set s := i - I.pairs.length with hsdef
    have hidx : s / 28 < I.m * I.n := by omega
    have hm : 0 < I.m := by
      rcases Nat.eq_zero_or_pos I.m with h | h
      · rw [h] at hidx; simp at hidx
      · exact h
    set idx := s / 28 with hidxdef
    have ha : idx % I.m < I.m := Nat.mod_lt _ hm
    have hb : idx / I.m < I.n := by
      rw [Nat.div_lt_iff_lt_mul hm]; rw [Nat.mul_comm] at hidx; exact hidx
    have hr : s % 28 < 28 := Nat.mod_lt _ (by decide)
    have hidx' : I.m * (idx / I.m) + idx % I.m = idx := Nat.div_add_mod idx I.m
    have hi' : i = I.pairs.length + 28 * (I.m * (idx / I.m) + idx % I.m) + s % 28 := by
      rw [hidx']; omega
    rw [hi', reduce_pairs_tile ha hb hr] at hget
    set a := idx % I.m
    set b := idx / I.m
    set r := s % 28
    have hgt : I.InGrid (a, b) := ⟨ha, hb⟩
    have hok := localOK_at hwf hP hgt
    have hcol : ∀ w : Cell, w.1 < 13 ∧ w.2 < 13 → lcol (cfgAt P (a, b)) w = (if r < 16 then r else r + 1) →
        touchlessCol I P (shift a b w) = i := by
      intro w hw hlw
      rw [touchlessCol_shift hw, hlw, hi']
      unfold codeColor tileIdx
      dsimp only
      split_ifs <;> omega
    by_cases hr16 : r < 16
    · obtain ⟨p, hp, hp1, hp2⟩ := hok.fill r hr16
      have hfl := fill_local hr16 hp
      rw [List.getElem?_append_left (by simp [fillPairs]; omega), hp] at hget
      simp only [Option.map_some, Option.some.injEq] at hget
      rw [← hget]
      exact ⟨hcol _ ⟨hfl.1, hfl.2.1⟩ (by rw [hp1, if_pos hr16]),
        hcol _ ⟨hfl.2.2.1, hfl.2.2.2⟩ (by rw [hp2, if_pos hr16])⟩
    · have hj : r - 16 < 12 := by omega
      have hfl : fillPairs.length = 16 := by simp [fillPairs]
      rw [List.getElem?_append_right (by rw [hfl]; omega), hfl] at hget
      cases hp : wallPairs[r - 16]? with
      | none => rw [hp] at hget; simp at hget
      | some p =>
        rw [hp] at hget
        simp only [Option.map_some, Option.some.injEq] at hget
        rw [← hget]
        obtain ⟨hw1, hw2, hc1, hc2, h11, h12, h21, h22, -⟩ := wall_facts hj hp
        refine ⟨hcol _ ⟨h11, h12⟩ ?_, hcol _ ⟨h21, h22⟩ ?_⟩
        · rw [lcol_wall hok hw1, hc1, if_neg hr16]; omega
        · rw [lcol_wall hok hw2, hc2, if_neg hr16]; omega

/-- Colours of `f(I)` are valid colour indices. -/
theorem forward_range {v : Cell} (hv : (reduce I).InGrid v) :
    touchlessCol I P v < (reduce I).pairs.length := by
  rw [(reduce_size I).2.2]
  have ht := reduce_inGrid.1 hv
  have hpc := pathColor_lt hP ht
  have hcode := code_le hwf hP hv
  have h1 : I.m * (tileOf v).2 + (tileOf v).1 + 1 ≤ I.m * I.n := by
    have : I.m * (tileOf v).2 + I.m ≤ I.m * I.n := by
      rw [← Nat.mul_succ]; exact Nat.mul_le_mul_left _ ht.2
    have := ht.1
    omega
  unfold touchlessCol codeColor tileIdx
  split_ifs <;> omega

/-- The relation used for connectivity, for a fixed colour `c`. -/
def SameCol (I : Instance) (P : List (List Cell)) (c : ℕ) (a b : Cell) : Prop :=
  ((reduce I).InGrid a ∧ touchlessCol I P a = c) ∧ ((reduce I).InGrid b ∧ touchlessCol I P b = c) ∧ Adj a b

omit hwf hP in
lemma sameCol_symm {c : ℕ} {a b : Cell} (h : ReflTransGen (SameCol I P c) a b) :
    ReflTransGen (SameCol I P c) b a :=
  rtg_symm (fun _ _ ⟨h1, h2, h3⟩ => ⟨h2, h1, adj_symm h3⟩) h

/-- Two cells of the same tile with the same local code `q ≤ 16` are connected. -/
lemma class_connected {t : Cell} (ht : I.InGrid t) {q : ℕ} (hq : q < 17) {x y : Cell}
    (hxt : tileOf x = t) (hyt : tileOf y = t) (hx : code P x = q) (hy : code P y = q) :
    ReflTransGen (SameCol I P (touchlessCol I P x)) x y := by
  obtain ⟨p, -, hch, -, hall, hcov⟩ := (localOK_at hwf hP ht).path q hq
  have hxg : (reduce I).InGrid x := reduce_inGrid.2 (hxt ▸ ht)
  have hmem : ∀ z, tileOf z = t → code P z = q → z ∈ p.map (shift t.1 t.2) := by
    intro z hz hcz
    refine List.mem_map.2 ⟨loc z, hcov _ (loc_mem z) ?_, ?_⟩
    · unfold code at hcz; rw [hz] at hcz; exact hcz
    · rw [← hz]; exact shift_tileOf_loc z
  apply chain_rtg (isChain_map_shift hch) _ (hmem x hxt hx) (hmem y hyt hy)
  intro z hz
  obtain ⟨w, hw, rfl⟩ := List.mem_map.1 hz
  have hwl := mem_allLocal.1 (hall w hw).2
  have hzt : tileOf (shift t.1 t.2 w) = t := by rw [tileOf_shift hwl]
  have hzg : (reduce I).InGrid (shift t.1 t.2 w) := reduce_inGrid.2 (by rw [hzt]; exact ht)
  refine ⟨hzg, (touchlessCol_same_tile hwf hP hzg hxg (hzt.trans hxt.symm)).2 ?_⟩
  unfold code
  rw [hzt, loc_shift hwl, (hall w hw).1]
  exact hx.symm

/-- Two cells of the same tile with the same wall code are connected. -/
lemma wall_connected {t : Cell} (ht : I.InGrid t) {x y : Cell}
    (hxt : tileOf x = t) (hyt : tileOf y = t) (hxy : code P x = code P y) (h16 : 16 < code P x) :
    ReflTransGen (SameCol I P (touchlessCol I P x)) x y := by
  have hok := localOK_at hwf hP ht
  have hxg : (reduce I).InGrid x := reduce_inGrid.2 (hxt ▸ ht)
  have hyg : (reduce I).InGrid y := reduce_inGrid.2 (hyt ▸ ht)
  have hwall : ∀ z, tileOf z = t → 16 < code P z →
      loc z ∈ wallCells ∧ code P z = wallCode (loc z) := by
    intro z hz h
    have hr := lcol_range hok (loc_mem z)
    unfold code at h ⊢
    rw [hz] at h ⊢
    have hw : loc z ∈ wallCells := by
      by_contra hn; have := hr.2.2 hn; omega
    exact ⟨hw, lcol_wall hok hw⟩
  obtain ⟨hwx, hcx⟩ := hwall x hxt h16
  obtain ⟨hwy, hcy⟩ := hwall y hyt (hxy ▸ h16)
  have hle := code_le hwf hP hxg
  have hj : code P x - 17 < 12 := by omega
  obtain ⟨p, hp, hxp⟩ := wallCode_eq (loc_mem x) hj (by rw [← hcx]; omega)
  obtain ⟨p', hp', hyp⟩ := wallCode_eq (loc_mem y) hj (by rw [← hcy, ← hxy]; omega)
  rw [hp] at hp'
  obtain rfl := Option.some.inj hp'
  obtain ⟨-, -, -, -, -, -, -, -, hadj⟩ := wall_facts hj hp
  have hsame : touchlessCol I P y = touchlessCol I P x := (touchlessCol_same_tile hwf hP hyg hxg (hyt.trans hxt.symm)).2 hxy.symm
  have hx' : x = shift t.1 t.2 (loc x) := by rw [← hxt]; exact (shift_tileOf_loc x).symm
  have hy' : y = shift t.1 t.2 (loc y) := by rw [← hyt]; exact (shift_tileOf_loc y).symm
  by_cases he : loc x = loc y
  · have : x = y := by rw [hx', hy', he]
    rw [this]
  · apply ReflTransGen.single
    refine ⟨⟨hxg, rfl⟩, ⟨hyg, hsame⟩, ?_⟩
    rw [hx', hy', adj_shift]
    rcases hxp with h1 | h1 <;> rcases hyp with h2 | h2
    · exact absurd (h1.trans h2.symm) he
    · rw [h1, h2]; exact hadj
    · rw [h1, h2]; exact adj_symm hadj
    · exact absurd (h1.trans h2.symm) he

lemma center_code {t : Cell} (ht : I.InGrid t) : code P (centerOf t) = 16 := by
  have hc : center.1 < 13 ∧ center.2 < 13 := by decide
  unfold code centerOf
  rw [tileOf_shift hc, loc_shift hc, Prod.mk.eta]
  exact (localOK_at hwf hP ht).center

omit hwf hP in
lemma center_tile (t : Cell) : tileOf (centerOf t) = t := by
  have hc : center.1 < 13 ∧ center.2 < 13 := by decide
  unfold centerOf; rw [tileOf_shift hc]

lemma touchlessCol_center {t : Cell} (ht : I.InGrid t) : touchlessCol I P (centerOf t) = pathColor P t := by
  unfold touchlessCol; rw [center_code hwf hP ht, if_pos rfl, center_tile]

/-- Consecutive tiles of a path: their centres are connected. -/
lemma succ_centers {a b : Cell} (h : Succ P a b) :
    ReflTransGen (SameCol I P (pathColor P a)) (centerOf a) (centerOf b) := by
  have hga : I.InGrid a := by obtain ⟨i, j, h1, -⟩ := h; exact at_inGrid hP h1
  have hgb : I.InGrid b := by obtain ⟨i, j, -, h2⟩ := h; exact at_inGrid hP h2
  have hcol := succ_color hP h
  have hadj := succ_adj hP h
  set d := dirOf a b
  have hda : d ∈ tileDirs P a := mem_tileDirs.2 (Or.inr ⟨b, (succOf_eq_some hP).2 h, rfl⟩)
  have hdb : d.opp ∈ tileDirs P b :=
    mem_tileDirs.2 (Or.inl ⟨a, (predOf_eq_some hP).2 h, dirOf_symm hadj⟩)
  have hport_lt : ∀ e : Dir, e.port.1 < 13 ∧ e.port.2 < 13 := by intro e; cases e <;> decide
  set pa := shift a.1 a.2 d.port
  set pb := shift b.1 b.2 d.opp.port
  have hpa_t : tileOf pa = a := by rw [tileOf_shift (hport_lt d)]
  have hpb_t : tileOf pb = b := by rw [tileOf_shift (hport_lt d.opp)]
  have hpa_g : (reduce I).InGrid pa := reduce_inGrid.2 (hpa_t ▸ hga)
  have hpb_g : (reduce I).InGrid pb := reduce_inGrid.2 (hpb_t ▸ hgb)
  have hpa_c : code P pa = 16 := by
    rw [port_code hwf hP hpa_g (loc_shift (hport_lt d)), hpa_t]; exact hda
  have hpb_c : code P pb = 16 := by
    rw [port_code hwf hP hpb_g (loc_shift (hport_lt d.opp)), hpb_t]; exact hdb
  have hfa : touchlessCol I P (centerOf a) = pathColor P a := touchlessCol_center hwf hP hga
  have hfb : touchlessCol I P (centerOf b) = pathColor P a := by rw [touchlessCol_center hwf hP hgb, hcol]
  have h1 : ReflTransGen (SameCol I P (pathColor P a)) (centerOf a) pa := by
    have := class_connected hwf hP hga (q := 16) (by decide) (center_tile a) hpa_t
      (center_code hwf hP hga) hpa_c
    rwa [hfa] at this
  have h3 : ReflTransGen (SameCol I P (pathColor P a)) (centerOf b) pb := by
    have := class_connected hwf hP hgb (q := 16) (by decide) (center_tile b) hpb_t
      (center_code hwf hP hgb) hpb_c
    rwa [hfb] at this
  have hfpa : touchlessCol I P pa = pathColor P a := by
    unfold touchlessCol; rw [hpa_c, if_pos rfl, hpa_t]
  have hfpb : touchlessCol I P pb = pathColor P a := by
    unfold touchlessCol; rw [hpb_c, if_pos rfl, hpb_t, hcol]
  have h2 : SameCol I P (pathColor P a) pa pb :=
    ⟨⟨hpa_g, hfpa⟩, ⟨hpb_g, hfpb⟩, port_adj (nbDir_dirOf hadj)⟩
  exact (h1.tail h2).trans (sameCol_symm h3)

/-- Every centre of path `i` is connected to the centre of `T_i`. -/
lemma path_centers {i : ℕ} (hi : i < I.pairs.length) {t : Cell}
    (ht : ReflTransGen (Succ P) (I.pairs[i]).1 t) :
    pathColor P t = i ∧ ReflTransGen (SameCol I P i) (centerOf (I.pairs[i]).1) (centerOf t) := by
  induction ht with
  | refl => exact ⟨pathColor_eq hP (head_at hP hi), ReflTransGen.refl⟩
  | tail _ hab ih =>
    obtain ⟨hpc, hr⟩ := ih
    refine ⟨(succ_color hP hab).trans hpc, hr.trans ?_⟩
    have := succ_centers hwf hP hab
    rwa [hpc] at this

/-- **(G2)** for the colouring of `f(I)`. -/
theorem forward_g2 {u v : Cell} (hu : (reduce I).InGrid u) (hv : (reduce I).InGrid v)
    (huv : touchlessCol I P u = touchlessCol I P v) :
    ReflTransGen (fun a b => (reduce I).InGrid a ∧ (reduce I).InGrid b ∧ Adj a b ∧
      touchlessCol I P a = touchlessCol I P u ∧ touchlessCol I P b = touchlessCol I P u) u v := by
  suffices h : ReflTransGen (SameCol I P (touchlessCol I P u)) u v by
    clear huv hv
    induction h with
    | refl => exact ReflTransGen.refl
    | tail _ hab ih =>
      obtain ⟨⟨ha, hca⟩, ⟨hb, hcb⟩, hadj⟩ := hab
      exact ih.tail ⟨ha, hb, hadj, hca, hcb⟩
  have htu := reduce_inGrid.1 hu
  have htv := reduce_inGrid.1 hv
  rcases (touchlessCol_eq_iff hwf hP hu hv).1 huv with ⟨ht, hc, h16⟩ | ⟨h1, h2, hpc⟩
  · by_cases hq : code P u < 17
    · exact class_connected hwf hP htu hq rfl ht.symm rfl hc.symm
    · exact wall_connected hwf hP htu rfl ht.symm hc (by omega)
  · -- original colour: go through the centres of the path
    obtain ⟨i, j, hij⟩ := at_exists hP htu
    obtain ⟨i', j', hij'⟩ := at_exists hP htv
    have hpu := pathColor_eq hP hij
    have hpv := pathColor_eq hP hij'
    have hii : i' = i := by rw [← hpv, ← hpu]; exact hpc.symm
    subst hii
    have hi2 : i' < I.pairs.length := hP.len ▸ hij.1
    obtain ⟨-, hcu⟩ := path_centers hwf hP hi2 (reach_head hP hi2 hij)
    obtain ⟨-, hcv⟩ := path_centers hwf hP hi2 (reach_head hP hi2 hij')
    have hfu : touchlessCol I P u = i' := by unfold touchlessCol; rw [h1, if_pos rfl, hpu]
    rw [hfu]
    have hu_c : ReflTransGen (SameCol I P i') u (centerOf (tileOf u)) := by
      have := class_connected hwf hP htu (q := 16) (by decide) rfl (center_tile _) h1
        (center_code hwf hP htu)
      rwa [hfu] at this
    have hv_c : ReflTransGen (SameCol I P i') v (centerOf (tileOf v)) := by
      have hfv : touchlessCol I P v = i' := by rw [← huv, hfu]
      have := class_connected hwf hP htv (q := 16) (by decide) rfl (center_tile _) h2
        (center_code hwf hP htv)
      rwa [hfv] at this
    exact (hu_c.trans (sameCol_symm hcu)).trans (hcv.trans (sameCol_symm hv_c))

/-- **Forward direction**: the colouring built from a Zig-Zag solution solves `f(I)`. -/
theorem forward : (reduce I).IsTouchlessSolution (touchlessCol I P) where
  term := forward_term hwf hP
  range := fun _ hv => forward_range hwf hP hv
  g1 := fun _ hv => forward_g1 hwf hP hv
  g2 := fun _ _ hu hv huv => forward_g2 hwf hP hu hv huv

end

/-- `I` Zig-Zag solvable ⇒ `f(I)` Touchless Numberlink solvable. -/
theorem zz_to_touchless (hwf : I.WF) : I.ZZSolvable → (reduce I).TouchlessSolvable :=
  fun ⟨P, hP⟩ => ⟨touchlessCol I P, forward hwf hP⟩

end TouchlessNumberlink

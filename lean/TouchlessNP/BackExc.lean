import TouchlessNP.BackBlock
import TouchlessNP.ExcCheck
import TouchlessNP.ExcAll

/-!
# Backward direction, part 8: Lemma 4 (no excursion) from the SAT certificates

If filler `f` of a free tile left the tile through the ports `a` and `b`, the colouring of the
region would satisfy all constraints of the corresponding excursion case, contradicting
`excCases_unsat` (proved by `bv_decide`).
-/

set_option linter.constructorNameAsVariable false
set_option maxRecDepth 20000

namespace TouchlessNumberlink

open Relation

variable {I : Instance} {col : Cell → ℕ}

/-- First colour index of tile `s`: filler `j` has colour `base I s + j`. -/
def base (I : Instance) (s : Cell) : ℕ := I.pairs.length + 28 * tileIdx I s

/-- Local code of a region cell of tile `s`. -/
def codeAt (I : Instance) (col : Cell → ℕ) (s w : Cell) : ℕ := col (shift s.1 s.2 w) - base I s

/-- The 4-bit codes of the region cells, by index. -/
def cvOf (I : Instance) (col : Cell → ℕ) (s : Cell) (i : ℕ) : BitVec 4 :=
  BitVec.ofNat 4 (codeAt I col s (cellAt i))

/-- `exactlyB r bs` holds iff exactly `r` entries are `true`. -/
lemma exactlyB_iff (r : ℕ) (bs : List Bool) : exactlyB r bs = true ↔ (bs.filter id).length = r := by
  induction bs generalizing r with
  | nil => cases r <;> simp [exactlyB]
  | cons b bs ih =>
    cases r with
    | zero => cases b <;> simp [exactlyB, ih]
    | succ r => cases b <;> simp [exactlyB, ih]

lemma ofNat4_beq {x y : ℕ} (hx : x < 16) (hy : y < 16) :
    (BitVec.ofNat 4 x == BitVec.ofNat 4 y) = decide (x = y) := by
  apply Bool.eq_iff_iff.2
  simp only [beq_iff_eq, decide_eq_true_eq]
  constructor
  · intro h
    have := congrArg BitVec.toNat h
    simp only [BitVec.toNat_ofNat] at this
    omega
  · intro h; rw [h]

lemma cellAt_idxR {u : Cell} (hu : u ∈ regionCells) : cellAt (idxR u) = u := by
  unfold cellAt idxR
  rw [List.getD_eq_getElem?_getD, List.getElem?_eq_getElem (List.idxOf_lt_length_of_mem hu)]
  simp [List.getElem_idxOf]

lemma cellAt_mem {i : ℕ} (hi : i < 145) : cellAt i ∈ regionLocal := by
  have h := regionCells_spec
  unfold cellAt
  rw [List.getD_eq_getElem?_getD, List.getElem?_eq_getElem (by rw [h.2.1]; exact hi)]
  exact (h.2.2 _).1 (List.getElem_mem _)

lemma filter_map_id_length {α : Type*} (l : List α) (f : α → Bool) :
    ((l.map f).filter id).length = (l.filter f).length := by
  induction l with
  | nil => rfl
  | cons a l ih => cases h : f a <;> simp [h, ih]

/-- Region neighbours counted by direction. -/
lemma count_regNbrs (w : Cell) (P : Cell → Bool) :
    ((regNbrs w).filter P).length =
      (allDirs.filter fun d => (nbDir d w).any fun u => regionLocal.contains u && P u).length := by
  unfold regNbrs
  rw [List.filter_filter, count_filterMap]
  congr 1
  apply List.filter_congr
  intro d _
  cases nbDir d w <;> simp [Bool.and_comm]

open Classical in
lemma degL_eq_regNbrs (s w : Cell) :
    degL col s w = ((regNbrs w).filter
      fun u => decide (col (shift s.1 s.2 u) = col (shift s.1 s.2 w))).length := by
  rw [count_regNbrs]
  unfold degL
  congr 1
  apply List.filter_congr
  intro d _
  cases h : nbDir d w
  · simp [LPt, h]
  · apply Bool.eq_iff_iff.2
    simp [LPt, h, List.contains_iff_mem]

lemma fill_color (hs : (reduce I).IsTouchlessSolution col) {s : Cell} (hsg : I.InGrid s) {j : ℕ}
    (hj : j < 16) {q : Cell × Cell} (hq : fillPairs[j]? = some q) :
    col (shift s.1 s.2 q.1) = base I s + j ∧ col (shift s.1 s.2 q.2) = base I s + j := by
  have hidx := reduce_pairs_tile (I := I) (r := j) hsg.1 hsg.2 (by omega)
  rw [List.getElem?_append_left (by simp [fillPairs]; omega), hq] at hidx
  simp only [Option.map_some] at hidx
  obtain ⟨hlt, hget⟩ := List.getElem?_eq_some_iff.1 hidx
  have hterm := hs.term ⟨_, hlt⟩
  simp only [List.get_eq_getElem, hget] at hterm
  exact hterm

/-- An excursion in the free tile `s`: filler `f` uses exactly the active ports `a` and `b`, and
the region of `s` is coloured by fillers of `s` only. -/
structure ExcSit (I : Instance) (col : Cell → ℕ) (s : Cell) (f : ℕ) (a b : Dir) : Prop where
  grid : I.InGrid s
  free : s ∉ I.terminals
  hf : f < 16
  hab : a ≠ b
  act : ∀ d, Active I col s d ↔ d = a ∨ d = b
  pa : col (shift s.1 s.2 a.port) = base I s + f
  pb : col (shift s.1 s.2 b.port) = base I s + f
  fills : ∀ w ∈ regionLocal, base I s ≤ col (shift s.1 s.2 w) ∧
    col (shift s.1 s.2 w) < base I s + 16

lemma mem_regNbrs {w u : Cell} : u ∈ regNbrs w ↔ (∃ d, nbDir d w = some u) ∧ u ∈ regionLocal := by
  unfold regNbrs
  simp only [List.mem_filter, List.mem_filterMap, List.contains_iff_mem, decide_eq_true_eq]
  constructor
  · rintro ⟨⟨d, -, hd⟩, hu⟩; exact ⟨⟨d, hd⟩, hu⟩
  · rintro ⟨⟨d, hd⟩, hu⟩; exact ⟨⟨d, mem_allDirs d, hd⟩, hu⟩

lemma regNbrs_symm {w u : Cell} (hw : w ∈ regionLocal) (h : u ∈ regNbrs w) : w ∈ regNbrs u := by
  obtain ⟨⟨d, hd⟩, -⟩ := mem_regNbrs.1 h
  exact mem_regNbrs.2 ⟨⟨d.opp, nbDir_opp hd⟩, hw⟩

/-- Two adjacent cells of the same tile are local neighbours. -/
lemma regNbrs_of_adj {z z' : Cell} (hzt : tileOf z' = tileOf z) (hadj : Adj z z')
    (hR : loc z' ∈ regionLocal) : loc z' ∈ regNbrs (loc z) := by
  have hl : Adj (loc z) (loc z') := by
    rcases z with ⟨x, y⟩; rcases z' with ⟨x', y'⟩
    simp only [tileOf, K, Prod.mk.injEq] at hzt
    simp only [Adj, loc, K] at hadj ⊢
    omega
  exact mem_regNbrs.2 ⟨exists_dir hl, hR⟩

lemma filter_sublist_filter {α : Type*} (l : List α) {p q : α → Bool}
    (h : ∀ x ∈ l, p x = true → q x = true) : List.Sublist (l.filter p) (l.filter q) := by
  induction l with
  | nil => exact List.Sublist.slnil
  | cons a l ih =>
    have ih' := ih (fun x hx => h x (List.mem_cons_of_mem _ hx))
    simp only [List.filter_cons]
    by_cases hp : p a = true
    · rw [if_pos hp, if_pos (h a List.mem_cons_self hp)]; exact ih'.cons₂ a
    · rw [if_neg hp]
      by_cases hq : q a = true
      · rw [if_pos hq]; exact ih'.cons a
      · rw [if_neg hq]; exact ih'

lemma not_mem_of_contains {l : List Cell} {a : Cell} (h : l.contains a = false) : a ∉ l := by
  intro hm
  rw [List.contains_iff_mem.2 hm] at h
  exact Bool.noConfusion h

section
variable (hwf : I.WF) (hs : (reduce I).IsTouchlessSolution col)
include hwf hs

variable {s : Cell} {f : ℕ} {a b : Dir}

lemma exc_code {E : ExcSit I col s f a b} {w : Cell} (hw : w ∈ regionLocal) :
    codeAt I col s w < 16 ∧ col (shift s.1 s.2 w) = base I s + codeAt I col s w := by
  have := E.fills w hw
  unfold codeAt
  omega

lemma exc_beq {E : ExcSit I col s f a b} {w u : Cell} (hw : w ∈ regionLocal)
    (hu : u ∈ regionLocal) :
    (BitVec.ofNat 4 (codeAt I col s u) == BitVec.ofNat 4 (codeAt I col s w)) =
      decide (col (shift s.1 s.2 u) = col (shift s.1 s.2 w)) := by
  have h1 := exc_code hwf hs (E := E) hw
  have h2 := exc_code hwf hs (E := E) hu
  rw [ofNat4_beq h2.1 h1.1]
  apply Bool.eq_iff_iff.2
  simp only [decide_eq_true_eq]
  omega

open Classical in
lemma exc_actL (E : ExcSit I col s f a b) {w : Cell} :
    actL I col s w = if w = a.port ∨ w = b.port then 1 else 0 := by
  unfold actL
  have hcp : ∀ d, CPt I col s w d ↔ w = d.port ∧ (d = a ∨ d = b) := fun d => by
    simp only [CPt, E.act d]
  rw [List.filter_congr (q := fun d => decide (w = d.port ∧ (d = a ∨ d = b)))
    (fun d _ => by simp only [hcp d])]
  have hpne : a.port ≠ b.port := fun h => E.hab (port_inj _ _ h)
  by_cases ha : w = a.port
  · rw [if_pos (Or.inl ha)]
    have : allDirs.filter (fun d => decide (w = d.port ∧ (d = a ∨ d = b))) =
        allDirs.filter (fun d => decide (d = a)) := by
      apply List.filter_congr
      intro d _
      apply Bool.eq_iff_iff.2
      simp only [decide_eq_true_eq, ha]
      constructor
      · rintro ⟨h, rfl | rfl⟩
        · rfl
        · first | exact absurd h hpne | exact absurd h.symm hpne
      · rintro rfl; exact ⟨rfl, Or.inl rfl⟩
    rw [this]
    cases a <;> decide
  · by_cases hb : w = b.port
    · rw [if_pos (Or.inr hb)]
      have : allDirs.filter (fun d => decide (w = d.port ∧ (d = a ∨ d = b))) =
          allDirs.filter (fun d => decide (d = b)) := by
        apply List.filter_congr
        intro d _
        apply Bool.eq_iff_iff.2
        simp only [decide_eq_true_eq, hb]
        constructor
        · rintro ⟨h, rfl | rfl⟩
          · first | exact absurd h hpne | exact absurd h.symm hpne
          · rfl
        · rintro rfl; exact ⟨rfl, Or.inr rfl⟩
      rw [this]
      cases b <;> decide
    · rw [if_neg (by tauto)]
      rw [List.length_eq_zero_iff, List.filter_eq_nil_iff]
      intro d _ h
      simp only [decide_eq_true_eq] at h
      rcases h with ⟨h, rfl | rfl⟩
      · exact ha h
      · exact hb h

lemma exc_deg (E : ExcSit I col s f a b) (C : ExcCase)
    (hC : (C.a = a ∧ C.b = b) ∨ (C.a = b ∧ C.b = a)) {w : Cell} (hw : w ∈ regionLocal) :
    degL col s w = reqF C w := by
  have hld := local_deg hwf hs E.grid hw
  rw [reqDeg_shift E.grid (mem_allLocal.1 (mem_regionLocal.1 hw).1), exc_actL hwf hs E] at hld
  have hfree : decide (s ∈ I.terminals) = false := by simp [E.free]
  rw [hfree] at hld
  have hports : (w = C.a.port ∨ w = C.b.port) ↔ (w = a.port ∨ w = b.port) := by
    rcases hC with ⟨h1, h2⟩ | ⟨h1, h2⟩ <;> rw [h1, h2]; tauto
  unfold reqF
  unfold reqT termL at hld
  by_cases ht : w ∈ localTerms
  · have hnp : ¬ (w = a.port ∨ w = b.port) := by
      rintro (rfl | rfl) <;> exact ports_not_localTerms _ ht
    rw [if_neg hnp] at hld
    rw [if_pos (Or.inl ht)] at hld
    simp [List.contains_iff_mem, ht]
    omega
  · have h1 : ¬ (w ∈ localTerms ∨ (w = center ∧ false = true)) := by simp [ht]
    rw [if_neg h1] at hld
    by_cases hp : w = a.port ∨ w = b.port
    · rw [if_pos hp] at hld
      have : (localTerms.contains w || w == C.a.port || w == C.b.port) = true := by
        rcases hports.2 hp with h | h <;> simp [h]
      rw [if_pos this]; omega
    · rw [if_neg hp] at hld
      have : ¬ (localTerms.contains w || w == C.a.port || w == C.b.port) = true := by
        simp only [Bool.or_eq_true, List.contains_iff_mem, beq_iff_eq]
        intro h
        rcases h with (h | h) | h
        · exact ht h
        · exact hp (hports.1 (Or.inl h))
        · exact hp (hports.1 (Or.inr h))
      rw [if_neg this]; omega

/-- The cut sets of the SAT encoding are sound. -/
lemma exc_cut (E : ExcSit I col s f a b) (C : ExcCase)
    (hC : (C.a = a ∧ C.b = b) ∨ (C.a = b ∧ C.b = a)) (hCf : C.f = f) (l : List ℕ)
    (hcut : cutOK C l = true)
    (hall : ∀ j ∈ l, col (shift s.1 s.2 (cellAt j)) = base I s + f) : False := by
  set cf := base I s + f
  set K := l.map cellAt with hK
  simp only [cutOK, Bool.and_eq_true, List.all_eq_true, beq_iff_eq, Bool.not_eq_true',
    List.isEmpty_eq_false_iff, decide_eq_true_eq, Bool.or_eq_true] at hcut
  obtain ⟨⟨⟨hne, hlt⟩, hdegK⟩, hcase⟩ := hcut
  have hKR : ∀ w ∈ K, w ∈ regionLocal := by
    intro w hw
    obtain ⟨j, hj, rfl⟩ := List.mem_map.1 hw
    exact cellAt_mem (by simpa using hlt j hj)
  have hKc : ∀ w ∈ K, col (shift s.1 s.2 w) = cf := by
    intro w hw
    obtain ⟨j, hj, rfl⟩ := List.mem_map.1 hw
    exact hall j hj
  -- K is closed under equally coloured region neighbours
  have hclosedR : ∀ w ∈ K, ∀ u ∈ regNbrs w, col (shift s.1 s.2 u) = col (shift s.1 s.2 w) →
      u ∈ K := by
    intro w hw u hu hcu
    have h1 := hdegK w hw
    have h2 : ((regNbrs w).filter fun u => decide (col (shift s.1 s.2 u) =
        col (shift s.1 s.2 w))).length = reqF C w := by
      rw [← degL_eq_regNbrs, exc_deg hwf hs E C hC (hKR w hw)]
    have hsub : List.Sublist ((regNbrs w).filter (fun u => K.contains u))
        ((regNbrs w).filter (fun u => decide (col (shift s.1 s.2 u) = col (shift s.1 s.2 w)))) := by
      apply filter_sublist_filter
      intro x _ hx
      simp only [List.contains_iff_mem] at hx
      simp [hKc x hx, hKc w hw]
    have heq := hsub.eq_of_length (by rw [h1, h2])
    have : u ∈ (regNbrs w).filter (fun u => K.contains u) := by
      rw [heq]; exact List.mem_filter.2 ⟨hu, by simpa using hcu⟩
    simpa using (List.mem_filter.1 this).2
  have hports : ∀ d, Active I col s d → d.port = C.a.port ∨ d.port = C.b.port := by
    intro d hd
    rcases (E.act d).1 hd with rfl | rfl <;> rcases hC with ⟨h1, h2⟩ | ⟨h1, h2⟩ <;> simp [h1, h2]
  obtain ⟨j0, hj0⟩ := List.exists_mem_of_ne_nil l hne
  have hw0 : cellAt j0 ∈ K := List.mem_map.2 ⟨j0, hj0, rfl⟩
  rcases hcase with ⟨hna, hnb⟩ | ⟨⟨hca, hcb⟩, hT⟩
  · -- both ports outside the cut: the cut is closed in the whole grid
    replace hna := not_mem_of_contains hna
    replace hnb := not_mem_of_contains hnb
    obtain ⟨t', ht', hgt', hc⟩ := (E.act a).2 (Or.inl rfl)
    have hcl := closure_of_closed hs (C := fun z => tileOf z = s ∧ loc z ∈ K)
      (x := shift s.1 s.2 (cellAt j0)) (y := shift t'.1 t'.2 a.opp.port) ?_ ?_ (hKc _ hw0) ?_
    · -- the partner of port `a` has colour `cf` but lies in another tile
      have hl := port_local a.opp
      have hp : (reduce I).InGrid (shift t'.1 t'.2 a.opp.port) :=
        reduce_inGrid.2 (by rw [tileOf_shift hl]; exact hgt')
      have := (hcl hp (by rw [← hc, E.pa])).1
      rw [tileOf_shift hl] at this
      have hne' : t' ≠ s := by
        intro h; subst h
        have := nbDir_adj ht'
        unfold Adj at this; omega
      exact hne' this
    · have hl := mem_allLocal.1 (mem_regionLocal.1 (hKR _ hw0)).1
      exact ⟨tileOf_shift hl, by rw [loc_shift hl]; exact hw0⟩
    · have hl := mem_allLocal.1 (mem_regionLocal.1 (hKR _ hw0)).1
      exact reduce_inGrid.2 (by rw [tileOf_shift hl]; exact E.grid)
    · intro z z' ⟨hzs, hzK⟩ hz hz' hadj hcz hcz'
      have hzR : loc z ∉ wallCells := (mem_regionLocal.1 (hKR _ hzK)).2
      rcases same_nbr_cases hwf hs hz hzR hz' hadj (hcz'.trans hcz.symm) with h | ⟨d, hp, hA⟩
      · have hz'R := region_of_same hwf hs hz' hz hzR (hcz'.trans hcz.symm)
        have hz'L : loc z' ∈ regionLocal := mem_regionLocal.2 ⟨loc_mem z', hz'R⟩
        refine ⟨h.trans hzs, hclosedR _ hzK _ (regNbrs_of_adj h hadj hz'L) ?_⟩
        have e1 : shift s.1 s.2 (loc z) = z := by rw [← hzs]; exact shift_tileOf_loc z
        have e2 : shift s.1 s.2 (loc z') = z' := by rw [← h.trans hzs]; exact shift_tileOf_loc z'
        rw [e1, e2, hcz, hcz']
      · exfalso
        rw [hzs] at hA
        rcases hports d hA with h | h
        · exact hna (by rw [← h, ← hp]; exact hzK)
        · exact hnb (by rw [← h, ← hp]; exact hzK)
  · -- both ports inside the cut, first terminal outside
    simp only [List.contains_iff_mem] at hca hcb
    revert hT
    cases hq : fillPairs[C.f]? with
    | none => simp
    | some q =>
      intro hT
      replace hT : (List.map cellAt l).contains q.1 = false := by
        dsimp only at hT; simpa only [Bool.not_eq_true'] using hT
      replace hT := not_mem_of_contains hT
      rw [hCf] at hq
      have hfc := (fill_color hs E.grid E.hf hq).1
      have hq1 : q.1 ∈ regionLocal := by
        have hb : (List.range 16).all (fun j => match fillPairs[j]? with
            | some q => regionLocal.contains q.1 && regionLocal.contains q.2
            | none => false) = true := by decide +kernel
        have := List.all_eq_true.1 hb f (List.mem_range.2 E.hf)
        rw [hq] at this
        exact (by simpa [List.contains_iff_mem] using this :
          q.1 ∈ regionLocal ∧ q.2 ∈ regionLocal).1
      -- reachability from the first terminal inside the region
      let Rel : Cell → Cell → Prop := fun u v => u ∈ regionLocal ∧ v ∈ regNbrs u ∧
        col (shift s.1 s.2 u) = cf ∧ col (shift s.1 s.2 v) = cf
      have hRsymm : ∀ u v, Rel u v → Rel v u := fun u v ⟨hu, huv, hcu, hcv⟩ =>
        ⟨(mem_regNbrs.1 huv).2, regNbrs_symm hu huv, hcv, hcu⟩
      have hprop : ∀ x y, ReflTransGen Rel x y → x ∈ K → y ∈ K := by
        intro x y hxy hx
        induction hxy with
        | refl => exact hx
        | tail _ hbc ih =>
          obtain ⟨-, hbc', hcb', hcc'⟩ := hbc
          exact hclosedR _ ih _ hbc' (by rw [hcc', hcb'])
      have hDK : ∀ v, ReflTransGen Rel q.1 v → v ∉ K :=
        fun v hv hvK => hT (hprop _ _ (rtg_symm hRsymm hv) hvK)
      have hcl := closure_of_closed hs
        (C := fun z => tileOf z = s ∧ loc z ∈ regionLocal ∧ ReflTransGen Rel q.1 (loc z))
        (x := shift s.1 s.2 q.1) (y := shift s.1 s.2 (cellAt j0)) ?_ ?_ hfc ?_
      · have hl := mem_allLocal.1 (mem_regionLocal.1 (hKR _ hw0)).1
        have hg : (reduce I).InGrid (shift s.1 s.2 (cellAt j0)) :=
          reduce_inGrid.2 (by rw [tileOf_shift hl]; exact E.grid)
        have := (hcl hg (hKc _ hw0)).2.2
        rw [loc_shift hl] at this
        exact hDK _ this hw0
      · have hl := mem_allLocal.1 (mem_regionLocal.1 hq1).1
        exact ⟨tileOf_shift hl, by rw [loc_shift hl]; exact hq1, by rw [loc_shift hl]⟩
      · have hl := mem_allLocal.1 (mem_regionLocal.1 hq1).1
        exact reduce_inGrid.2 (by rw [tileOf_shift hl]; exact E.grid)
      · intro z z' ⟨hzs, hzR, hzD⟩ hz hz' hadj hcz hcz'
        have hzW : loc z ∉ wallCells := (mem_regionLocal.1 hzR).2
        rcases same_nbr_cases hwf hs hz hzW hz' hadj (hcz'.trans hcz.symm) with h | ⟨d, hp, hA⟩
        · have hz'R := region_of_same hwf hs hz' hz hzW (hcz'.trans hcz.symm)
          have hz'L : loc z' ∈ regionLocal := mem_regionLocal.2 ⟨loc_mem z', hz'R⟩
          have e1 : shift s.1 s.2 (loc z) = z := by rw [← hzs]; exact shift_tileOf_loc z
          have e2 : shift s.1 s.2 (loc z') = z' := by
            rw [← h.trans hzs]; exact shift_tileOf_loc z'
          refine ⟨h.trans hzs, hz'L, hzD.tail ⟨hzR, regNbrs_of_adj h hadj hz'L, ?_, ?_⟩⟩
          · rw [e1, hcz]
          · rw [e2, hcz']
        · exfalso
          rw [hzs] at hA
          rcases hports d hA with h | h
          · exact hDK _ hzD (by rw [hp, h]; exact hca)
          · exact hDK _ hzD (by rw [hp, h]; exact hcb)

end

lemma not_and3 {x y z : Bool} (h : x = true → y = true → z = true → False) :
    (!(x && y && z)) = true := by
  cases x <;> cases y <;> cases z <;> first | rfl | exact (h rfl rfl rfl).elim

lemma grid_shift {s : Cell} (hsg : I.InGrid s) {w : Cell} (hw : w ∈ regionLocal) :
    (reduce I).InGrid (shift s.1 s.2 w) :=
  reduce_inGrid.2 (by rw [tileOf_shift (mem_allLocal.1 (mem_regionLocal.1 hw).1)]; exact hsg)

section
variable (hwf : I.WF) (hs : (reduce I).IsTouchlessSolution col)
include hwf hs

variable {s : Cell} {f : ℕ} {a b : Dir}

/-- Equal codes of two region cells mean equal colours. -/
lemma exc_col_eq (E : ExcSit I col s f a b) {i j : ℕ} (hi : i < 145) (hj : j < 145)
    (h : (cvOf I col s j == cvOf I col s i) = true) :
    col (shift s.1 s.2 (cellAt j)) = col (shift s.1 s.2 (cellAt i)) := by
  simp only [cvOf] at h
  rw [exc_beq hwf hs (E := E) (cellAt_mem hi) (cellAt_mem hj)] at h
  exact of_decide_eq_true h

/-- **Lemma 4 (no excursion).** No filler of a free tile leaves the tile. -/
theorem no_excursion (E : ExcSit I col s f a b) : False := by
  -- the case of `f`, `a`, `b`
  have hcov := List.all_eq_true.1 cases_cover f (List.mem_range.2 E.hf)
  have hcov2 := List.all_eq_true.1 (List.all_eq_true.1 hcov a (mem_allDirs a)) b (mem_allDirs b)
  obtain ⟨C, hCmem, hCf, hCp⟩ : ∃ C ∈ excCases, C.f = f ∧
      ((C.a = a ∧ C.b = b) ∨ (C.a = b ∧ C.b = a)) := by
    simp only [Bool.or_eq_true, beq_iff_eq, List.any_eq_true, Bool.and_eq_true] at hcov2
    rcases hcov2 with h | ⟨C, hC, h1, h2⟩
    · exact absurd h E.hab
    · exact ⟨C, hC, h1, h2⟩
  have hok := List.all_eq_true.1 cases_ok C hCmem
  simp only [caseOK, Bool.and_eq_true] at hok
  obtain ⟨⟨⟨-, hfixed⟩, hdeg⟩, hcuts⟩ := hok
  have hdeg' := eq_of_beq hdeg
  -- fixed codes
  have hF : C.fixed.all (fun p => cvOf I col s p.1 == BitVec.ofNat 4 p.2) = true := by
    rw [List.all_eq_true]
    intro p hp
    have h := List.all_eq_true.1 hfixed p hp
    simp only [fixedOK, Bool.and_eq_true, decide_eq_true_eq, Bool.or_eq_true] at h
    obtain ⟨-, h⟩ := h
    have hcode : codeAt I col s (cellAt p.1) = p.2 := by
      rcases h with h | ⟨hport, hpf⟩
      · revert h
        cases hq : fillPairs[p.2]? with
        | none => simp
        | some q =>
          intro h
          have hj : p.2 < 16 := by
            have := (List.getElem?_eq_some_iff.1 hq).1
            simpa [fillPairs] using this
          have hfc := fill_color hs E.grid hj hq
          simp only [Bool.or_eq_true, beq_iff_eq] at h
          unfold codeAt
          rcases h with h | h
          · rw [h, hfc.1]; omega
          · rw [h, hfc.2]; omega
      · simp only [beq_iff_eq] at hport hpf
        unfold codeAt
        rw [hpf, hCf]
        rcases hport with h | h <;> rw [h] <;> rcases hCp with ⟨h1, h2⟩ | ⟨h1, h2⟩ <;>
          simp only [h1, h2, E.pa, E.pb] <;> omega
    simp [cvOf, hcode]
  -- degrees
  have hD : C.deg.all (fun t => exactlyB t.2.1
      (t.2.2.map fun j => cvOf I col s j == cvOf I col s t.1)) = true := by
    rw [hdeg', List.all_eq_true]
    intro t ht
    obtain ⟨i, hi, rfl⟩ := List.mem_map.1 ht
    have hi' := List.mem_range.1 hi
    have hw : cellAt i ∈ regionLocal := cellAt_mem hi'
    dsimp only
    rw [exactlyB_iff, List.map_map, filter_map_id_length, ← exc_deg hwf hs E C hCp hw,
      degL_eq_regNbrs]
    congr 1
    apply List.filter_congr
    intro u hu
    have hu' := (mem_regNbrs.1 hu).2
    simp only [Function.comp_apply, cvOf, cellAt_idxR ((regionCells_spec.2.2 u).2 hu')]
    exact exc_beq hwf hs (E := E) hw hu'
  -- 2x2 blocks
  have hB : regionBlocks.all (blockOK (cvOf I col s)) = true := by
    rw [List.all_eq_true]
    intro bl hbl
    have hshape := List.all_eq_true.1 blocks_ok bl hbl
    match bl, hshape with
    | [i, j, k, l], hshape =>
      simp only [blockShapeOK, Bool.and_eq_true, decide_eq_true_eq, beq_iff_eq] at hshape
      obtain ⟨⟨⟨⟨⟨⟨hi, hj⟩, hk⟩, hl⟩, hj'⟩, hk'⟩, hl'⟩ := hshape
      simp only [blockOK]
      refine not_and3 fun h1 h2 h3 => ?_
      have c1 := exc_col_eq hwf hs E hi hj h1
      have c2 := exc_col_eq hwf hs E hi hk h2
      have c3 := exc_col_eq hwf hs E hi hl h3
      have g0 := grid_shift E.grid (cellAt_mem hi)
      have g1 := grid_shift E.grid (cellAt_mem hj)
      have g2 := grid_shift E.grid (cellAt_mem hk)
      have g3 := grid_shift E.grid (cellAt_mem hl)
      rw [hj'] at c1 g1
      rw [hk'] at c2 g2
      rw [hl'] at c3 g3
      exact no_block hwf hs (v := shift s.1 s.2 (cellAt i)) g0 g1 g2 g3 c1 c2 c3
  -- cuts
  have hK : C.cuts.all (fun l => !(l.all fun j => cvOf I col s j == BitVec.ofNat 4 C.f)) =
      true := by
    rw [List.all_eq_true]
    intro l hl
    have hc := List.all_eq_true.1 hcuts l hl
    cases hall : l.all (fun j => cvOf I col s j == BitVec.ofNat 4 C.f)
    · rfl
    · exfalso
      apply exc_cut hwf hs E C hCp hCf l hc
      intro j hj
      have hlt : j < 145 := by
        simp only [cutOK, Bool.and_eq_true] at hc
        have := List.all_eq_true.1 hc.1.1.2 j hj
        simpa using this
      have hmem := cellAt_mem hlt
      have h := List.all_eq_true.1 hall j hj
      obtain ⟨h16, hcol⟩ := exc_code hwf hs (E := E) hmem
      simp only [cvOf] at h
      rw [ofNat4_beq h16 (by rw [hCf]; exact E.hf), hCf] at h
      rw [hcol, of_decide_eq_true h]
  have htrue : excFormula regionBlocks C (cvOf I col s) = true := by
    simp only [excFormula, hF, hD, hB, hK, Bool.and_self]
  rw [excCases_unsat C hCmem] at htrue
  exact Bool.noConfusion htrue

end

end TouchlessNumberlink

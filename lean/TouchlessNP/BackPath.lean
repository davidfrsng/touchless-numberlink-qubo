import TouchlessNP.BackPorts
import Mathlib.Combinatorics.SimpleGraph.Paths
import Mathlib.Combinatorics.SimpleGraph.Connectivity.Connected

/-!
# Backward direction, part 10: tracing the paths

The tiles whose active ports have colour `i` form a path from the first to the second terminal
of pair `i` in the tile graph. Together these paths form a Zig-Zag Numberlink solution.
-/

set_option linter.constructorNameAsVariable false
set_option linter.unusedSectionVars false

namespace TouchlessNumberlink

open Relation

variable {I : Instance} {col : Cell → ℕ}

/-! ## Generic facts about chains -/

/-- In a simple chain with at least two elements, an element is the head with a successor,
the last element with a predecessor, or has a predecessor and a successor that differ. -/
theorem chain_pos {α : Type*} {R : α → α → Prop} :
    ∀ (l : List α), l.IsChain R → l.Nodup → ∀ t ∈ l, 2 ≤ l.length →
      (l.head? = some t ∧ ∃ y ∈ l, R t y) ∨ (l.getLast? = some t ∧ ∃ x ∈ l, R x t) ∨
        (∃ x ∈ l, ∃ y ∈ l, x ≠ y ∧ R x t ∧ R t y)
  | [], _, _, _, _, h2 => by simp at h2
  | [_], _, _, _, _, h2 => by simp at h2
  | a :: b :: l', hc, hn, t, ht, _ => by
    obtain ⟨hab, hc'⟩ := List.isChain_cons_cons.1 hc
    have hn' := List.nodup_cons.1 hn
    rcases List.mem_cons.1 ht with rfl | ht'
    · exact Or.inl ⟨rfl, b, by simp, hab⟩
    · by_cases hl' : l' = []
      · subst hl'
        simp only [List.mem_singleton] at ht'
        subst ht'
        exact Or.inr (Or.inl ⟨rfl, a, by simp, hab⟩)
      · have hlen : 2 ≤ (b :: l').length := by
          cases l' with
          | nil => exact absurd rfl hl'
          | cons _ _ => simp
        rcases chain_pos (b :: l') hc' hn'.2 t ht' hlen with
          ⟨hh, y, hy, hty⟩ | ⟨hl, x, hx, hxt⟩ | ⟨x, hx, y, hy, hxy, hxt, hty⟩
        · simp only [List.head?_cons, Option.some.injEq] at hh
          subst hh
          refine Or.inr (Or.inr ⟨a, by simp, y, List.mem_cons_of_mem _ hy, ?_, hab, hty⟩)
          rintro rfl
          exact hn'.1 hy
        · refine Or.inr (Or.inl ⟨?_, x, List.mem_cons_of_mem _ hx, hxt⟩)
          rw [List.getLast?_cons_cons]; exact hl
        · exact Or.inr (Or.inr ⟨x, List.mem_cons_of_mem _ hx, y, List.mem_cons_of_mem _ hy, hxy,
            hxt, hty⟩)

lemma two_le_length {α : Type*} {l : List α} {a b : α} (h1 : l.head? = some a)
    (h2 : l.getLast? = some b) (hab : a ≠ b) : 2 ≤ l.length := by
  match l, h1, h2 with
  | [], h1, _ => simp at h1
  | [x], h1, h2 =>
    simp only [List.head?_cons, List.getLast?_singleton, Option.some.injEq] at h1 h2
    subst h1; subst h2
    exact absurd rfl hab
  | _ :: _ :: _, _, _ => simp

/-! ## The tile graph of colour `i` -/

/-- Tiles `t` and `t'` are joined by an active connection of colour `i`. -/
def TAdj (I : Instance) (col : Cell → ℕ) (i : ℕ) (t t' : Cell) : Prop :=
  I.InGrid t ∧ I.InGrid t' ∧ ∃ d, nbDir d t = some t' ∧
    col (shift t.1 t.2 d.port) = col (shift t'.1 t'.2 d.opp.port) ∧
    col (shift t.1 t.2 d.port) = i

lemma TAdj.symm' {i : ℕ} {t t' : Cell} (h : TAdj I col i t t') : TAdj I col i t' t := by
  obtain ⟨ht, ht', d, hd, hc, hi⟩ := h
  refine ⟨ht', ht, d.opp, nbDir_opp hd, ?_, ?_⟩
  · rw [Dir.opp_opp]; exact hc.symm
  · rw [← hc]; exact hi

lemma TAdj.adj {i : ℕ} {t t' : Cell} (h : TAdj I col i t t') : Adj t t' := by
  obtain ⟨-, -, d, hd, -⟩ := h
  exact nbDir_adj hd

lemma TAdj.ne {i : ℕ} {t t' : Cell} (h : TAdj I col i t t') : t ≠ t' := by
  have := h.adj
  rintro rfl
  unfold Adj at this; omega

lemma TAdj.active {i : ℕ} {t t' : Cell} (h : TAdj I col i t t') :
    ∃ d, nbDir d t = some t' ∧ Active I col t d ∧ col (shift t.1 t.2 d.port) = i := by
  obtain ⟨-, ht', d, hd, hc, hi⟩ := h
  exact ⟨d, hd, ⟨t', hd, ht', hc⟩, hi⟩

/-- The tile graph of colour `i`. -/
def tGraph (I : Instance) (col : Cell → ℕ) (i : ℕ) : SimpleGraph Cell where
  Adj := TAdj I col i
  symm := ⟨fun _ _ h => h.symm'⟩
  loopless := ⟨fun _ h => h.ne rfl⟩

/-- Two cells of different tiles are adjacent only at matching ports. -/
lemma cross_tile {z z' : Cell} (hadj : Adj z z') (hne : tileOf z ≠ tileOf z')
    (hz : loc z ∉ wallCells) (hz' : loc z' ∉ wallCells) :
    ∃ d, loc z = d.port ∧ loc z' = d.opp.port ∧ nbDir d (tileOf z) = some (tileOf z') := by
  have hloc := isolation hadj hne hz hz'
  rcases z with ⟨x, y⟩
  rcases z' with ⟨x', y'⟩
  unfold Adj at hadj
  simp only [loc, tileOf, K, Prod.mk.injEq] at hloc hne ⊢
  rcases hloc with ⟨⟨h1, h2⟩, h3, h4⟩ | ⟨⟨h1, h2⟩, h3, h4⟩ | ⟨⟨h1, h2⟩, h3, h4⟩ |
    ⟨⟨h1, h2⟩, h3, h4⟩
  · refine ⟨.E, ?_, ?_, ?_⟩
    · simp only [Dir.port, Prod.mk.injEq]; omega
    · simp only [Dir.opp, Dir.port, Prod.mk.injEq]; omega
    · simp only [nbDir, Option.some.injEq, Prod.mk.injEq]; omega
  · refine ⟨.W, ?_, ?_, ?_⟩
    · simp only [Dir.port, Prod.mk.injEq]; omega
    · simp only [Dir.opp, Dir.port, Prod.mk.injEq]; omega
    · simp only [nbDir]
      rw [if_pos (by omega)]
      simp only [Option.some.injEq, Prod.mk.injEq]; omega
  · refine ⟨.S, ?_, ?_, ?_⟩
    · simp only [Dir.port, Prod.mk.injEq]; omega
    · simp only [Dir.opp, Dir.port, Prod.mk.injEq]; omega
    · simp only [nbDir, Option.some.injEq, Prod.mk.injEq]; omega
  · refine ⟨.N, ?_, ?_, ?_⟩
    · simp only [Dir.port, Prod.mk.injEq]; omega
    · simp only [Dir.opp, Dir.port, Prod.mk.injEq]; omega
    · simp only [nbDir]
      rw [if_pos (by omega)]
      simp only [Option.some.injEq, Prod.mk.injEq]; omega

/-- A path of colour `i` from the first to the second terminal of pair `i` that contains all
tiles of colour `i`. -/
structure PathSpec (I : Instance) (col : Cell → ℕ) (i : ℕ) (hi : i < I.pairs.length)
    (l : List Cell) : Prop where
  head : l.head? = some (I.pairs[i]).1
  last : l.getLast? = some (I.pairs[i]).2
  chain : l.IsChain Adj
  nodup : l.Nodup
  mem : ∀ t ∈ l, I.InGrid t ∧ ∃ d, Active I col t d ∧ col (shift t.1 t.2 d.port) = i
  cover : ∀ t, I.InGrid t → (∃ d, Active I col t d ∧ col (shift t.1 t.2 d.port) = i) → t ∈ l

section
variable (hwf : I.WF) (hs : (reduce I).IsTouchlessSolution col)
include hwf hs

/-- Equally coloured cells give connected tiles in the tile graph. -/
lemma reach_of_cells {i : ℕ} {z0 z : Cell} (hz0g : (reduce I).InGrid z0)
    (hz0R : loc z0 ∉ wallCells) (hc0 : col z0 = i)
    (h : ReflTransGen (fun a b => (reduce I).InGrid a ∧ (reduce I).InGrid b ∧ Adj a b ∧
      col a = col z0 ∧ col b = col z0) z0 z) :
    (tGraph I col i).Reachable (tileOf z0) (tileOf z) := by
  induction h with
  | refl => exact SimpleGraph.Reachable.refl _
  | @tail b c _ hbc ih =>
    obtain ⟨hb, hc, hadj, hcb, hcc⟩ := hbc
    by_cases hsame : tileOf b = tileOf c
    · rw [← hsame]; exact ih
    · have hbR := region_of_same hwf hs hb hz0g hz0R hcb
      have hcR := region_of_same hwf hs hc hz0g hz0R hcc
      obtain ⟨d, hpb, hpc, hnb⟩ := cross_tile hadj hsame hbR hcR
      refine ih.trans (SimpleGraph.Adj.reachable ?_)
      refine ⟨reduce_inGrid.1 hb, reduce_inGrid.1 hc, d, hnb, ?_, ?_⟩
      · rw [← hpb, ← hpc, shift_tileOf_loc, shift_tileOf_loc, hcb, hcc]
      · rw [← hpb, shift_tileOf_loc, hcb, hc0]

lemma two_nbrs_term {i : ℕ} {t u v : Cell} (ht : I.InGrid t) (hT : t ∈ I.terminals)
    (hu : TAdj I col i t u) (hv : TAdj I col i t v) : u = v := by
  obtain ⟨d, hd, ha, -⟩ := hu.active
  obtain ⟨d', hd', ha', -⟩ := hv.active
  have := active_unique_term hwf hs ht hT ha ha'
  subst this
  rw [hd] at hd'
  exact Option.some.inj hd'

lemma three_nbrs {i : ℕ} {t u v w : Cell} (ht : I.InGrid t) (hu : TAdj I col i t u)
    (hv : TAdj I col i t v) (hw : TAdj I col i t w) (huv : u ≠ v) (huw : u ≠ w) (hvw : v ≠ w) :
    False := by
  obtain ⟨d1, hd1, ha1, -⟩ := hu.active
  obtain ⟨d2, hd2, ha2, -⟩ := hv.active
  obtain ⟨d3, hd3, ha3, -⟩ := hw.active
  refine active_three hwf hs ht ha1 ha2 ha3 ?_ ?_ ?_
  · rintro rfl; rw [hd1] at hd2; exact huv (Option.some.inj hd2)
  · rintro rfl; rw [hd1] at hd3; exact huw (Option.some.inj hd3)
  · rintro rfl; rw [hd2] at hd3; exact hvw (Option.some.inj hd3)

/-- **Path tracing.** -/
theorem color_path {i : ℕ} (hi : i < I.pairs.length) : ∃ l, PathSpec I col i hi l := by
  obtain ⟨A, hA⟩ : ∃ A, A = (I.pairs[i]).1 := ⟨_, rfl⟩
  obtain ⟨B, hB⟩ : ∃ B, B = (I.pairs[i]).2 := ⟨_, rfl⟩
  have hAT : A ∈ I.terminals := by rw [hA]; exact (I.terminal_mem ⟨i, hi⟩).1
  have hBT : B ∈ I.terminals := by rw [hB]; exact (I.terminal_mem ⟨i, hi⟩).2
  have hAg := hwf.1 A hAT
  have hBg := hwf.1 B hBT
  have hAB : A ≠ B := by
    have h := (List.nodup_flatMap.1 hwf.2).1 _ (List.getElem_mem hi)
    rw [hA, hB]
    simpa using h
  -- every tile of colour `i` is reachable from `A`
  have hcA := (zz_center_col hwf hs hi).1
  rw [← hA] at hcA
  have hcenA : (reduce I).InGrid (centerOf A) :=
    reduce_inGrid.2 (by rw [center_tile]; exact hAg)
  have reach : ∀ t, I.InGrid t → (∃ d, Active I col t d ∧ col (shift t.1 t.2 d.port) = i) →
      (tGraph I col i).Reachable A t := by
    intro t ht ⟨d, hd, hc⟩
    have hpl := port_local d
    have hzg := grid_shift ht (port_region d)
    have hzR : loc (shift t.1 t.2 d.port) ∉ wallCells := by
      rw [loc_shift hpl]; exact (mem_regionLocal.1 (port_region d)).2
    have h := hs.g2 _ _ hzg hcenA (hc.trans hcA.symm)
    have hr := reach_of_cells hwf hs hzg hzR hc h
    rw [tileOf_shift hpl, center_tile] at hr
    exact hr.symm
  obtain ⟨dB, hdB⟩ := exists_active hwf hs hBg
  have hcB := active_term_col hwf hs hi (Or.inr hB) hdB
  obtain ⟨p, hpath⟩ := ((reach B hBg ⟨dB, hdB, hcB⟩).some).toPath
  set l := p.support with hl
  have hhead : l.head? = some A := by
    rw [List.head?_eq_head (SimpleGraph.Walk.support_ne_nil _)]
    simp [l]
  have hlast : l.getLast? = some B := by
    rw [List.getLast?_eq_getLast (SimpleGraph.Walk.support_ne_nil _)]
    simp [l]
  have hchainG : l.IsChain (tGraph I col i).Adj := SimpleGraph.Walk.isChain_adj_support p
  have hnodup : l.Nodup := hpath.support_nodup
  have hlen := two_le_length hhead hlast hAB
  have hAl : A ∈ l := List.mem_of_mem_head? hhead
  -- the path is closed under the tile graph
  have hclosed : ∀ x y, x ∈ l → TAdj I col i x y → y ∈ l := by
    intro x y hx hxy
    by_contra hy
    have hxg := hxy.1
    rcases chain_pos l hchainG hnodup x hx hlen with
      ⟨hh, y', hy', hxy'⟩ | ⟨hl', x', hx', hx'x⟩ | ⟨x1, hx1, x2, hx2, h12, h1x, hx2'⟩
    · have hxA : x = A := (Option.some.inj (hh.symm.trans hhead))
      rw [hxA] at hxy hxy'
      exact hy (by rw [two_nbrs_term hwf hs hAg hAT hxy hxy']; exact hy')
    · have hxB : x = B := (Option.some.inj (hl'.symm.trans hlast))
      have hxx' : TAdj I col i x x' := TAdj.symm' hx'x
      rw [hxB] at hxy hxx'
      exact hy (by rw [two_nbrs_term hwf hs hBg hBT hxy hxx']; exact hx')
    · have hx1' : TAdj I col i x x1 := TAdj.symm' h1x
      have hx2'' : TAdj I col i x x2 := hx2'
      refine three_nbrs hwf hs hxg hx1' hx2'' hxy h12 ?_ ?_
      · rintro rfl; exact hy hx1
      · rintro rfl; exact hy hx2
  refine ⟨l, ?_, ?_, ?_, hnodup, ?_, ?_⟩
  · rw [← hA]; exact hhead
  · rw [← hB]; exact hlast
  · exact hchainG.imp fun _ _ h => TAdj.adj h
  · intro t ht
    rcases chain_pos l hchainG hnodup t ht hlen with
      ⟨-, y, -, hty⟩ | ⟨-, x, -, hxt⟩ | ⟨-, -, y, -, -, -, hty⟩
    · obtain ⟨d, -, hd, hc⟩ := TAdj.active hty
      exact ⟨(hty : TAdj I col i t y).1, d, hd, hc⟩
    · have htx : TAdj I col i t x := TAdj.symm' hxt
      obtain ⟨d, -, hd, hc⟩ := htx.active
      exact ⟨htx.1, d, hd, hc⟩
    · obtain ⟨d, -, hd, hc⟩ := TAdj.active hty
      exact ⟨(hty : TAdj I col i t y).1, d, hd, hc⟩
  · intro t ht hc
    have hr := (SimpleGraph.reachable_iff_reflTransGen _ _).1 (reach t ht hc)
    clear ht hc
    induction hr with
    | refl => exact hAl
    | tail _ hbc ih => exact hclosed _ _ ih hbc

/-- **Backward direction**: a Touchless Numberlink solution of `f(I)` gives a Zig-Zag Numberlink solution
of `I`. -/
theorem zz_of_touchless : I.ZZSolvable := by
  have hP : ∀ i : Fin I.pairs.length, ∃ l, PathSpec I col i i.2 l := fun i =>
    color_path hwf hs i.2
  choose L hL using hP
  refine ⟨List.ofFn L, ⟨?_, ?_, ?_, ?_, ?_, ?_⟩⟩
  · simp
  · intro i h₁ h₂
    simp only [List.getElem_ofFn]
    exact ⟨(hL ⟨i, h₂⟩).head, (hL ⟨i, h₂⟩).last⟩
  · intro p hp
    obtain ⟨i, rfl⟩ := List.mem_ofFn.1 hp
    exact (hL i).chain
  · intro p hp v hv
    obtain ⟨i, rfl⟩ := List.mem_ofFn.1 hp
    exact ((hL i).mem v hv).1
  · refine List.nodup_flatten.2 ⟨?_, ?_⟩
    · intro p hp
      obtain ⟨i, rfl⟩ := List.mem_ofFn.1 hp
      exact (hL i).nodup
    · refine List.pairwise_ofFn.2 fun i j hij t hti htj => ?_
      obtain ⟨htg, d, hd, hci⟩ := (hL i).mem t hti
      obtain ⟨-, d', hd', hcj⟩ := (hL j).mem t htj
      have := active_same_col hwf hs htg hd hd'
      rw [hci, hcj] at this
      exact absurd (Fin.ext this.symm) (ne_of_lt hij)
  · intro v hv
    obtain ⟨d, hd⟩ := exists_active hwf hs hv
    have hlt := active_lt hwf hs hv hd
    refine List.mem_flatten.2 ⟨L ⟨_, hlt⟩, List.mem_ofFn.2 ⟨_, rfl⟩, ?_⟩
    exact (hL ⟨_, hlt⟩).cover v hv ⟨d, hd, rfl⟩

end

end TouchlessNumberlink

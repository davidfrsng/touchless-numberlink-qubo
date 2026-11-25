import TouchlessNP.BackClosure

/-!
# Backward direction, part 7: no monochromatic 2x2 block
-/

set_option linter.constructorNameAsVariable false

namespace TouchlessNumberlink

open Relation

variable {I : Instance} {col : Cell → ℕ}

lemma nbrs_nodup (J : Instance) (v : Cell) : (J.nbrs v).Nodup := by
  unfold Instance.nbrs
  apply List.Nodup.filter
  by_cases h1 : 0 < v.1 <;> by_cases h2 : 0 < v.2 <;>
    simp [h1, h2, Prod.ext_iff] <;> omega

lemma mem_of_length_two {l : List Cell} (hl : l.length = 2) {a b u : Cell} (ha : a ∈ l)
    (hb : b ∈ l) (hab : a ≠ b) (hu : u ∈ l) : u = a ∨ u = b := by
  obtain ⟨x, y, rfl⟩ := List.length_eq_two.1 hl
  simp only [List.mem_cons, List.not_mem_nil, or_false] at ha hb hu
  rcases ha with rfl | rfl <;> rcases hb with rfl | rfl <;> rcases hu with rfl | rfl <;>
    first | exact Or.inl rfl | exact Or.inr rfl | exact absurd rfl hab

section
variable (hwf : I.WF) (hs : (reduce I).IsTouchlessSolution col)
include hwf hs

/-- A cell with two distinct equally coloured neighbours is no terminal, and these are all its
equally coloured neighbours. -/
lemma two_nbrs {z a b : Cell} (hz : (reduce I).InGrid z) (ha : (reduce I).InGrid a)
    (hb : (reduce I).InGrid b) (hza : Adj z a) (hzb : Adj z b) (hab : a ≠ b)
    (hca : col a = col z) (hcb : col b = col z) :
    z ∉ (reduce I).terminals ∧
      ∀ u, (reduce I).InGrid u → Adj z u → col u = col z → u = a ∨ u = b := by
  have hg := hs.g1 z hz
  set L := ((reduce I).nbrs z).filter fun u => decide (col u = col z)
  have haL : a ∈ L := List.mem_filter.2 ⟨((reduce I).mem_nbrs).2 ⟨ha, hza⟩, by simpa using hca⟩
  have hbL : b ∈ L := List.mem_filter.2 ⟨((reduce I).mem_nbrs).2 ⟨hb, hzb⟩, by simpa using hcb⟩
  have hnt : z ∉ (reduce I).terminals := by
    intro hT
    rw [Instance.reqDeg, if_pos hT] at hg
    exact hab (eq_of_filter_length_one hg (List.mem_filter.1 haL).1 (List.mem_filter.1 haL).2
      (List.mem_filter.1 hbL).1 (List.mem_filter.1 hbL).2)
  rw [Instance.reqDeg, if_neg hnt] at hg
  refine ⟨hnt, fun u hu hzu hcu => mem_of_length_two hg haL hbL hab ?_⟩
  exact List.mem_filter.2 ⟨((reduce I).mem_nbrs).2 ⟨hu, hzu⟩, by simpa using hcu⟩

/-- **No monochromatic 2x2 block.** -/
theorem no_block {v : Cell} (h0 : (reduce I).InGrid v) (h1 : (reduce I).InGrid (v.1 + 1, v.2))
    (h2 : (reduce I).InGrid (v.1, v.2 + 1)) (h3 : (reduce I).InGrid (v.1 + 1, v.2 + 1))
    (c1 : col (v.1 + 1, v.2) = col v) (c2 : col (v.1, v.2 + 1) = col v)
    (c3 : col (v.1 + 1, v.2 + 1) = col v) : False := by
  set e := (v.1 + 1, v.2)
  set s := (v.1, v.2 + 1)
  set es := (v.1 + 1, v.2 + 1)
  have a1 : Adj v e := by simp [Adj, e]
  have a2 : Adj v s := by simp [Adj, s]
  have a3 : Adj e es := by simp [Adj, e, es]
  have a4 : Adj s es := by simp [Adj, s, es]
  have n1 : e ≠ s := by simp [e, s, Prod.ext_iff]
  have n2 : v ≠ es := by simp [es, Prod.ext_iff]
  have t0 := two_nbrs hwf hs h0 h1 h2 a1 a2 n1 c1 c2
  have t1 := two_nbrs hwf hs h1 h0 h3 (adj_symm a1) a3 n2 (c1.symm) (c3.trans c1.symm)
  have t2 := two_nbrs hwf hs h2 h0 h3 (adj_symm a2) a4 n2 (c2.symm) (c3.trans c2.symm)
  have t3 := two_nbrs hwf hs h3 h1 h2 (adj_symm a3) (adj_symm a4) n1 (c1.trans c3.symm)
    (c2.trans c3.symm)
  -- the block is closed under equally coloured neighbours
  have hC : ∀ y, (reduce I).InGrid y → col y = col v → y = v ∨ y = e ∨ y = s ∨ y = es := by
    intro y hy hcy
    refine closure_of_closed hs (C := fun y => y = v ∨ y = e ∨ y = s ∨ y = es) (Or.inl rfl) h0
      rfl ?_ hy hcy
    intro z z' hz _ hz' hadj hcz hcz'
    rcases hz with rfl | rfl | rfl | rfl
    · rcases t0.2 z' hz' hadj (hcz'.trans hcz.symm) with h | h <;> simp [h]
    · rcases t1.2 z' hz' hadj (hcz'.trans hcz.symm) with h | h <;> simp [h]
    · rcases t2.2 z' hz' hadj (hcz'.trans hcz.symm) with h | h <;> simp [h]
    · rcases t3.2 z' hz' hadj (hcz'.trans hcz.symm) with h | h <;> simp [h]
  -- a terminal of this colour would lie in the block
  have hrange := hs.range v h0
  obtain ⟨hT, -⟩ := (reduce I).terminal_mem ⟨_, hrange⟩
  have hcT := (hs.term ⟨_, hrange⟩).1
  have hgT := (reduce_wf I hwf).1 _ hT
  rcases hC _ hgT hcT with h | h | h | h
  · exact t0.1 (h ▸ hT)
  · exact t1.1 (h ▸ hT)
  · exact t2.1 (h ▸ hT)
  · exact t3.1 (h ▸ hT)

end

end TouchlessNumberlink

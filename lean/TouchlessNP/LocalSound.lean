import TouchlessNP.Lemma5Defs
import Mathlib.Data.Finset.Card

/-!
# Lemma 5 as propositions

`checkConfig ... = true` is turned into the statements used by the forward direction.
-/

namespace TouchlessNumberlink

/-- Symmetric relations have symmetric reflexive transitive closures. -/
lemma rtg_symm {α : Type*} {r : α → α → Prop} (hr : ∀ a b, r a b → r b a) {a b : α}
    (h : Relation.ReflTransGen r a b) : Relation.ReflTransGen r b a := by
  induction h with
  | refl => exact Relation.ReflTransGen.refl
  | tail _ hbc ih => exact Relation.ReflTransGen.head (hr _ _ hbc) ih

lemma isChain_of_zip {p : List Cell} (h : ∀ e ∈ p.zip p.tail, adjB e.1 e.2 = true) :
    p.IsChain Adj := by
  induction p with
  | nil => exact List.IsChain.nil
  | cons a p ih =>
    cases p with
    | nil => exact List.IsChain.singleton a
    | cons b p =>
      simp only [List.tail_cons, List.zip_cons_cons, List.mem_cons, forall_eq_or_imp] at h
      refine List.isChain_cons_cons.2 ⟨by simpa [adjB] using h.1, ih ?_⟩
      simpa using h.2

/-- A duplicate-free list inside a list `F` of the same length contains all of `F`. -/
lemma mem_of_length_eq {p F : List Cell} (hp : p.Nodup) (hsub : ∀ x ∈ p, x ∈ F)
    (hlen : F.length = p.length) {w : Cell} (hw : w ∈ F) : w ∈ p := by
  classical
  by_contra hwp
  have h1 : p.toFinset ⊆ F.toFinset.erase w := by
    intro x hx
    rw [List.mem_toFinset] at hx
    exact Finset.mem_erase.2 ⟨fun h => hwp (h ▸ hx), List.mem_toFinset.2 (hsub x hx)⟩
  have h2 := Finset.card_le_card h1
  rw [List.toFinset_card_of_nodup hp, Finset.card_erase_of_mem (List.mem_toFinset.2 hw)] at h2
  have h3 := List.toFinset_card_le F
  have h4 : 0 < F.length := List.length_pos_of_mem hw
  omega

/-- Propositional content of `checkConfig`. -/
structure LocalOK (s : List (Cell × ℕ)) (paths : List (List Cell)) (dirs : List Dir)
    (term : Bool) : Prop where
  table : ∀ e ∈ s, e.1 ∈ allLocal ∧ e.1 ∉ wallCells ∧ e.2 ≤ 16
  colored : ∀ w ∈ allLocal, lcol s w ≠ 100
  border : ∀ w ∈ allLocal, (w.1 = 0 ∨ w.1 = 12 ∨ w.2 = 0 ∨ w.2 = 12) → lcol s w = 16 →
    w ∈ [(12, 6), (6, 12), (0, 6), (6, 0)]
  deg : ∀ w ∈ allLocal,
    ((localNbrs w).filter fun u => lcol s u == lcol s w).length = reqLocal s dirs term w
  ports : ∀ d : Dir, lcol s d.port = 16 ↔ d ∈ dirs
  fill : ∀ j < 16, ∃ p, fillPairs[j]? = some p ∧ lcol s p.1 = j ∧ lcol s p.2 = j
  center : lcol s center = 16
  path : ∀ q < 17, ∃ p, paths[q]? = some p ∧ p.IsChain Adj ∧ p.Nodup ∧
    (∀ w ∈ p, lcol s w = q ∧ w ∈ allLocal) ∧ (∀ w ∈ allLocal, lcol s w = q → w ∈ p)

theorem checkConfig_sound {s : List (Cell × ℕ)} {paths : List (List Cell)} {dirs : List Dir}
    {term : Bool} (h : checkConfig s paths dirs term = true) : LocalOK s paths dirs term := by
  simp only [checkConfig, Bool.and_eq_true, List.all_eq_true, beq_iff_eq] at h
  obtain ⟨⟨⟨⟨⟨⟨⟨⟨hT, hC⟩, hB⟩, hD⟩, hP⟩, hF⟩, hc⟩, -⟩, hQ⟩ := h
  refine ⟨?_, ?_, ?_, ?_, ?_, ?_, ?_, ?_⟩
  · intro e he
    have := hT e he
    simp only [Bool.and_eq_true, List.contains_iff_mem, Bool.not_eq_true',
      decide_eq_true_eq] at this
    refine ⟨this.1.1, ?_, this.2⟩
    intro hw
    have := this.1.2
    simp [List.contains_iff_mem, hw] at this
  · intro w hw
    simpa using hC w hw
  · intro w hw hb hx
    have := hB w hw
    simp only [Bool.or_eq_true, Bool.not_eq_true', beq_iff_eq, List.contains_iff_mem,
      bne_iff_ne, ne_eq] at this
    rcases this with (h | h) | h
    · exfalso; simp only [Bool.or_eq_false_iff, beq_eq_false_iff_ne, ne_eq] at h; omega
    · exact absurd hx h
    · exact h
  · intro w hw
    exact hD w hw
  · intro d
    have := hP d (by cases d <;> simp)
    rw [Bool.eq_iff_iff] at this
    simpa [List.contains_iff_mem] using this
  · intro j hj
    have := hF j (List.mem_range.2 hj)
    revert this
    cases hfj : fillPairs[j]? with
    | none => simp
    | some p => simp
  · exact hc
  · intro q hq
    have := hQ q (List.mem_range.2 hq)
    revert this
    cases hpq : paths[q]? with
    | none => simp
    | some p =>
      intro hp
      simp only [Bool.and_eq_true, List.all_eq_true, decide_eq_true_eq, beq_iff_eq,
        List.contains_iff_mem] at hp
      obtain ⟨⟨⟨hz, hnd⟩, hall⟩, hlen⟩ := hp
      refine ⟨p, rfl, isChain_of_zip hz, hnd, fun w hw => hall w hw, ?_⟩
      intro w hw hwq
      refine mem_of_length_eq hnd (fun x hx => ?_) hlen (List.mem_filter.2 ⟨hw, by simpa using hwq⟩)
      exact List.mem_filter.2 ⟨(hall x hx).2, by simpa using (hall x hx).1⟩

end TouchlessNumberlink

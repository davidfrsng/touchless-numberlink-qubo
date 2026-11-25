import TouchlessNP.BackParity

/-!
# Backward direction, part 5: Lemma 3 (parity)

* a free tile has exactly two active ports, a terminal tile exactly one;
* for every colour `c`, (number of `c`-terminals in the region) + (number of active ports of
  colour `c`) is even.
-/

set_option linter.constructorNameAsVariable false
set_option maxRecDepth 20000

namespace TouchlessNumberlink

open Relation

variable {I : Instance} {col : Cell → ℕ}

/-- Terminals of a tile region: filler terminals, and the centre for a terminal tile. -/
def termL (b : Bool) (w : Cell) : Prop := w ∈ localTerms ∨ (w = center ∧ b = true)

instance (b : Bool) : DecidablePred (termL b) := fun w => by unfold termL; infer_instance

/-- Required degree in a tile region. -/
def reqT (b : Bool) (w : Cell) : ℕ := if termL b w then 1 else 2

/-- The predicate "true". -/
def trueQ (_ : Cell) : Bool := true

/-- Cells of tile `t` with colour `c`. -/
def colQ (col : Cell → ℕ) (t : Cell) (c : ℕ) (w : Cell) : Bool := decide (col (shift t.1 t.2 w) = c)

open Classical in
/-- Number of active ports of tile `t` with colour `c`. -/
noncomputable def nActiveC (I : Instance) (col : Cell → ℕ) (t : Cell) (c : ℕ) : ℕ :=
  (allDirs.toFinset.filter (fun d => Active I col t d ∧ col (shift t.1 t.2 d.port) = c)).card

lemma reqDeg_shift {t w : Cell} (ht : I.InGrid t) (hw : w.1 < 13 ∧ w.2 < 13) :
    (reduce I).reqDeg (shift t.1 t.2 w) = reqT (decide (t ∈ I.terminals)) w := by
  unfold Instance.reqDeg reqT termL
  have hmem : shift t.1 t.2 w ∈ (reduce I).terminals ↔
      w ∈ localTerms ∨ (w = center ∧ decide (t ∈ I.terminals) = true) := by
    rw [mem_terminals_reduce, loc_shift hw, tileOf_shift hw]
    simp [mem_tiles.2 ht]
  by_cases h : shift t.1 t.2 w ∈ (reduce I).terminals
  · rw [if_pos h, if_pos (hmem.1 h)]
  · rw [if_neg h, if_neg (fun h' => h (hmem.2 h'))]

open Classical in
lemma actL_eq_card (t w : Cell) :
    actL I col t w = (allDirs.toFinset.filter (fun d => CPt I col t w d)).card := by
  unfold actL
  rw [← List.toFinset_card_of_nodup (allDirs_nodup.filter _), List.toFinset_filter]
  simp

open Classical in
/-- Summing `actL` over a set of cells counts the active ports in that set. -/
lemma sum_actL (t : Cell) (S : Finset Cell) :
    ∑ w ∈ S, actL I col t w =
      (allDirs.toFinset.filter (fun d => Active I col t d ∧ d.port ∈ S)).card := by
  simp only [actL_eq_card, Finset.card_filter]
  rw [Finset.sum_comm]
  refine Finset.sum_congr rfl fun d _ => ?_
  simp only [CPt]
  by_cases hA : Active I col t d <;> simp [hA]

lemma port_even (d : Dir) : evenC d.port = true := by cases d <;> rfl

lemma port_mem_region (d : Dir) : d.port ∈ regionLocal := by cases d <;> decide

/-- The sums of the required degrees over the even and the odd region cells. -/
lemma req_sums (b : Bool) :
    (∑ w ∈ regionLocal.toFinset.filter (fun w => trueQ w = true ∧ evenC w = true), reqT b w) =
      (∑ w ∈ regionLocal.toFinset.filter (fun w => trueQ w = true ∧ oddC w = true), reqT b w) +
        2 - (if b then 1 else 0) := by
  cases b <;> decide +kernel

section
variable (hwf : I.WF) (hs : (reduce I).IsTouchlessSolution col)
include hwf hs

lemma deg_eq_req {t : Cell} (ht : I.InGrid t) :
    ∀ w ∈ regionLocal.toFinset,
      degL col t w + actL I col t w = reqT (decide (t ∈ I.terminals)) w := by
  intro w hw
  have hwR := List.mem_toFinset.1 hw
  rw [local_deg hwf hs ht hwR, reqDeg_shift ht (mem_allLocal.1 (mem_regionLocal.1 hwR).1)]

/-- **Lemma 3.** A free tile has exactly two active ports, a terminal tile exactly one. -/
theorem lemma3 {t : Cell} (ht : I.InGrid t) :
    nActive I col t + (if t ∈ I.terminals then 1 else 0) = 2 := by
  classical
  have hdeg := deg_eq_req hwf hs ht
  set b := decide (t ∈ I.terminals) with hb
  have hQ : ∀ w w', trueQ w = true → col (shift t.1 t.2 w') = col (shift t.1 t.2 w) →
      trueQ w' = true := fun _ _ _ _ => rfl
  have h1 := card_even_odd (col := col) (t := t) hQ
  rw [card_edges_filter t trueQ evenC, card_edges_filter t trueQ oddC] at h1
  have he : ∑ w ∈ regionLocal.toFinset.filter (fun w => trueQ w = true ∧ evenC w = true),
      (degL col t w + actL I col t w) =
      ∑ w ∈ regionLocal.toFinset.filter (fun w => trueQ w = true ∧ evenC w = true), reqT b w :=
    Finset.sum_congr rfl fun w hw => hdeg w (Finset.mem_filter.1 hw).1
  have ho : ∑ w ∈ regionLocal.toFinset.filter (fun w => trueQ w = true ∧ oddC w = true),
      (degL col t w + actL I col t w) =
      ∑ w ∈ regionLocal.toFinset.filter (fun w => trueQ w = true ∧ oddC w = true), reqT b w :=
    Finset.sum_congr rfl fun w hw => hdeg w (Finset.mem_filter.1 hw).1
  rw [Finset.sum_add_distrib, sum_actL] at he ho
  have hae : (allDirs.toFinset.filter (fun d => Active I col t d ∧
      d.port ∈ regionLocal.toFinset.filter (fun w => trueQ w = true ∧ evenC w = true))).card = nActive I col t := by
    unfold nActive
    rw [← List.toFinset_card_of_nodup (allDirs_nodup.filter _), List.toFinset_filter]
    refine congrArg Finset.card (Finset.ext fun d => ?_)
    simp only [Finset.mem_filter, List.mem_toFinset, decide_eq_true_eq]
    constructor
    · rintro ⟨hd, hA, -⟩; exact ⟨hd, hA⟩
    · rintro ⟨hd, hA⟩; exact ⟨hd, hA, port_mem_region d, rfl, port_even d⟩
  have hao : (allDirs.toFinset.filter (fun d => Active I col t d ∧
      d.port ∈ regionLocal.toFinset.filter (fun w => trueQ w = true ∧ oddC w = true))).card = 0 := by
    rw [Finset.card_eq_zero, Finset.filter_eq_empty_iff]
    intro d _ ⟨_, h⟩
    simp [oddC, port_even] at h
  rw [hae] at he
  rw [hao] at ho
  have hr := req_sums b
  have hbv : (if t ∈ I.terminals then 1 else 0) = (if b then 1 else 0) := by
    by_cases h : t ∈ I.terminals <;> simp [hb, h]
  rw [hbv]
  split_ifs at hr ⊢ <;> omega

/-- **Lemma 3 per colour.** (number of `c`-terminals in the region) + (number of active ports of
colour `c`) is even. -/
theorem lemma3_color {t : Cell} (ht : I.InGrid t) (c : ℕ) :
    ((regionLocal.toFinset.filter
        (fun w => colQ col t c w = true ∧ termL (decide (t ∈ I.terminals)) w)).card +
      nActiveC I col t c) % 2 = 0 := by
  classical
  have hdeg := deg_eq_req hwf hs ht
  set b := decide (t ∈ I.terminals)
  have hQ : ∀ w w', colQ col t c w = true → col (shift t.1 t.2 w') = col (shift t.1 t.2 w) →
      colQ col t c w' = true := by
    intro w w' h h'
    simp only [colQ, decide_eq_true_eq] at h ⊢
    exact h'.trans h
  have h1 := card_even_odd (col := col) (t := t) hQ
  rw [card_edges_filter t (colQ col t c) evenC, card_edges_filter t (colQ col t c) oddC] at h1
  -- the degree sum over the colour class splits into an even and an odd half
  have hsplit := Finset.sum_filter_add_sum_filter_not (regionLocal.toFinset.filter (fun w => colQ col t c w = true))
    (fun w => evenC w = true) (degL col t)
  rw [Finset.filter_filter, Finset.filter_filter] at hsplit
  have hc2 : (regionLocal.toFinset.filter fun w => colQ col t c w = true ∧ ¬ evenC w = true) =
      regionLocal.toFinset.filter fun w => colQ col t c w = true ∧ oddC w = true := by
    ext w; simp [oddC]
  rw [hc2] at hsplit
  -- sum of the degree equation over the colour class
  have hsum : ∑ w ∈ regionLocal.toFinset.filter (fun w => colQ col t c w = true),
      (degL col t w + actL I col t w) =
      ∑ w ∈ regionLocal.toFinset.filter (fun w => colQ col t c w = true), reqT b w :=
    Finset.sum_congr rfl fun w hw => hdeg w (Finset.mem_filter.1 hw).1
  rw [Finset.sum_add_distrib, sum_actL] at hsum
  have hact : (allDirs.toFinset.filter (fun d => Active I col t d ∧
      d.port ∈ regionLocal.toFinset.filter (fun w => colQ col t c w = true))).card = nActiveC I col t c := by
    unfold nActiveC
    refine congrArg Finset.card (Finset.ext fun d => ?_)
    simp only [Finset.mem_filter, List.mem_toFinset, colQ, decide_eq_true_eq]
    constructor
    · rintro ⟨hd, hA, -, hc⟩; exact ⟨hd, hA, hc⟩
    · rintro ⟨hd, hA, hc⟩; exact ⟨hd, hA, port_mem_region d, hc⟩
  rw [hact] at hsum
  -- required degrees: 2 per cell minus the terminals
  have hreq : ∑ w ∈ regionLocal.toFinset.filter (fun w => colQ col t c w = true), reqT b w +
      (regionLocal.toFinset.filter (fun w => colQ col t c w = true ∧ termL b w)).card =
      2 * (regionLocal.toFinset.filter (fun w => colQ col t c w = true)).card := by
    have h2 : ∑ _w ∈ regionLocal.toFinset.filter (fun w => colQ col t c w = true), (2 : ℕ) =
        2 * (regionLocal.toFinset.filter (fun w => colQ col t c w = true)).card := by
      rw [Finset.sum_const_nat (fun _ _ => rfl), mul_comm]
    rw [← Finset.filter_filter, Finset.card_filter, ← h2, ← Finset.sum_add_distrib]
    refine Finset.sum_congr rfl fun w _ => ?_
    unfold reqT
    split_ifs <;> rfl
  omega

end

end TouchlessNumberlink

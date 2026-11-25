import TouchlessNP.Reduction

/-!
# Lemma 1 (domino) and Lemma 2 (isolation)
-/

namespace TouchlessNumberlink

lemma adj_symm {u v : Cell} (h : Adj u v) : Adj v u := by
  unfold Adj at *; omega

namespace Instance

variable (I : Instance)

lemma mem_nbrs {u v : Cell} : u ∈ I.nbrs v ↔ I.InGrid u ∧ Adj v u := by
  rcases u with ⟨x, y⟩; rcases v with ⟨a, b⟩
  unfold nbrs
  by_cases ha : 0 < a <;> by_cases hb : 0 < b <;>
    simp [ha, hb, Adj, InGrid, List.mem_filter, Prod.ext_iff] <;> omega

lemma terminal_mem (i : Fin I.pairs.length) :
    (I.pairs.get i).1 ∈ I.terminals ∧ (I.pairs.get i).2 ∈ I.terminals := by
  constructor <;>
    exact List.mem_flatMap.2 ⟨I.pairs.get i, List.get_mem _ _, by simp⟩

end Instance

lemma eq_of_filter_length_one {l : List Cell} {p : Cell → Bool}
    (h1 : (l.filter p).length = 1) {x y : Cell} (hx : x ∈ l) (hpx : p x = true)
    (hy : y ∈ l) (hpy : p y = true) : x = y := by
  obtain ⟨z, hz⟩ := List.length_eq_one_iff.1 h1
  have hx' : x ∈ l.filter p := List.mem_filter.2 ⟨hx, hpx⟩
  have hy' : y ∈ l.filter p := List.mem_filter.2 ⟨hy, hpy⟩
  rw [hz, List.mem_singleton] at hx' hy'
  rw [hx', hy']

/-- In a solution, a terminal has exactly one equally coloured neighbour. -/
lemma terminal_unique_nbr (I : Instance) {col : Cell → ℕ} (hs : I.IsTouchlessSolution col) (hwf : I.WF)
    {T w w' : Cell} (hT : T ∈ I.terminals) (hw : I.InGrid w) (hTw : Adj T w)
    (hcw : col w = col T) (hw' : I.InGrid w') (hTw' : Adj T w') (hcw' : col w' = col T) :
    w = w' := by
  have hg := hs.g1 T (hwf.1 T hT)
  simp only [Instance.reqDeg, hT, ↓reduceIte] at hg
  exact eq_of_filter_length_one hg ((I.mem_nbrs).2 ⟨hw, hTw⟩) (by simpa using hcw)
    ((I.mem_nbrs).2 ⟨hw', hTw'⟩) (by simpa using hcw')

/-- **Lemma 1 (domino).** If the two terminals of a pair are adjacent, then in every solution
the colour class of the pair consists of exactly these two cells. -/
theorem domino (I : Instance) {col : Cell → ℕ} (hs : I.IsTouchlessSolution col) (hwf : I.WF)
    (i : Fin I.pairs.length) (hadj : Adj (I.pairs.get i).1 (I.pairs.get i).2)
    (v : Cell) (hv : I.InGrid v) (hcol : col v = i) :
    v = (I.pairs.get i).1 ∨ v = (I.pairs.get i).2 := by
  set T := (I.pairs.get i).1 with hTdef
  set T' := (I.pairs.get i).2 with hT'def
  obtain ⟨hT, hT'⟩ := I.terminal_mem i
  obtain ⟨hcT, hcT'⟩ := hs.term i
  have hgT := hwf.1 T hT
  have hgT' := hwf.1 T' hT'
  have hreach := hs.g2 T v hgT hv (by rw [hcT, hcol])
  clear hcol hv
  induction hreach with
  | refl => exact Or.inl rfl
  | tail _ hab ih =>
    obtain ⟨ha, hb, hadjab, hca, hcb⟩ := hab
    rcases ih with rfl | rfl
    · right
      exact terminal_unique_nbr I hs hwf hT hb hadjab hcb hgT' hadj (by rw [hcT', ← hcT])
    · left
      exact terminal_unique_nbr I hs hwf hT' hb hadjab (by rw [hcb, hcT, ← hcT']) hgT
        (adj_symm hadj) (by rw [hcT', ← hcT])

/-! ## Lemma 2 (isolation) -/

/-- Local coordinates of a global cell. -/
def loc (v : Cell) : Cell := (v.1 % K, v.2 % K)

/-- The tile of a global cell. -/
def tileOf (v : Cell) : ℕ × ℕ := (v.1 / K, v.2 / K)

lemma ports_EW : ∀ y < 13, (12, y) ∉ wallCells → (0, y) ∉ wallCells → y = 6 := by decide

lemma ports_SN : ∀ x < 13, (x, 12) ∉ wallCells → (x, 0) ∉ wallCells → x = 6 := by decide

/-- **Lemma 2 (isolation).** Two adjacent non-wall cells of different tiles are a pair of
facing ports: E/W ports at local row 6 or S/N ports at local column 6. -/
theorem isolation {u v : Cell} (h : Adj u v) (hne : tileOf u ≠ tileOf v)
    (hu : loc u ∉ wallCells) (hv : loc v ∉ wallCells) :
    (loc u = (12, 6) ∧ loc v = (0, 6)) ∨ (loc u = (0, 6) ∧ loc v = (12, 6)) ∨
    (loc u = (6, 12) ∧ loc v = (6, 0)) ∨ (loc u = (6, 0) ∧ loc v = (6, 12)) := by
  rcases u with ⟨x, y⟩; rcases v with ⟨x', y'⟩
  simp only [Adj, tileOf, loc, K, ne_eq, Prod.mk.injEq] at h hne hu hv ⊢
  rcases h with ⟨rfl, h | h⟩ | ⟨rfl, h | h⟩
  · -- vertical step down: S port of u, N port of v
    have h1 : y % 13 = 12 ∧ y' % 13 = 0 := by omega
    have h2 := ports_SN (x % 13) (Nat.mod_lt _ (by decide)) (h1.1 ▸ hu) (h1.2 ▸ hv)
    right; right; left; omega
  · have h1 : y % 13 = 0 ∧ y' % 13 = 12 := by omega
    have h2 := ports_SN (x % 13) (Nat.mod_lt _ (by decide)) (h1.2 ▸ hv) (h1.1 ▸ hu)
    right; right; right; omega
  · have h1 : x % 13 = 12 ∧ x' % 13 = 0 := by omega
    have h2 := ports_EW (y % 13) (Nat.mod_lt _ (by decide)) (h1.1 ▸ hu) (h1.2 ▸ hv)
    left; omega
  · have h1 : x % 13 = 0 ∧ x' % 13 = 12 := by omega
    have h2 := ports_EW (y % 13) (Nat.mod_lt _ (by decide)) (h1.2 ▸ hv) (h1.1 ▸ hu)
    right; left; omega

end TouchlessNumberlink

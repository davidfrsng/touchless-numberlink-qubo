import TouchlessNP.Defs

/-!
# The reduction `f` from Zig-Zag Numberlink to Touchless Numberlink

Every cell `(a, b)` of a Zig-Zag instance becomes a 13x13 tile with origin `(13a, 13b)`.
Each tile carries 16 filler pairs (four rotated copies of the quadrant gadget) and 12 wall
pairs (dominoes on the border). An original terminal is moved to the centre `(6, 6)` of its
tile. Data from `flowfree_np/design13.json`.
-/

namespace TouchlessNumberlink

/-- Side length of a tile. -/
def K : ℕ := 13

/-- Centre `C` of a tile (local coordinates). -/
def center : Cell := (6, 6)

/-- The 16 filler pairs of a tile: quadrant gadget `Q_N` and its rotations
`(x, y) ↦ (12 - y, x)`. -/
def fillPairs : List (Cell × Cell) :=
  [((7, 1), (11, 5)), ((8, 1), (10, 1)), ((8, 3), (10, 2)), ((9, 3), (10, 5)),
   ((11, 7), (7, 11)), ((11, 8), (11, 10)), ((9, 8), (10, 10)), ((9, 9), (7, 10)),
   ((5, 11), (1, 7)), ((4, 11), (2, 11)), ((4, 9), (2, 10)), ((3, 9), (2, 7)),
   ((1, 5), (5, 1)), ((1, 4), (1, 2)), ((3, 4), (2, 2)), ((3, 3), (5, 2))]

/-- The 12 wall pairs: each of the four border segments of 6 cells split into 3 dominoes. -/
def wallPairs : List (Cell × Cell) :=
  [((0, 0), (1, 0)), ((2, 0), (3, 0)), ((4, 0), (5, 0)),
   ((12, 0), (12, 1)), ((12, 2), (12, 3)), ((12, 4), (12, 5)),
   ((12, 12), (11, 12)), ((10, 12), (9, 12)), ((8, 12), (7, 12)),
   ((0, 12), (0, 11)), ((0, 10), (0, 9)), ((0, 8), (0, 7))]

/-- The 56 terminals of a tile in local coordinates. -/
def localTerms : List Cell := (fillPairs ++ wallPairs).flatMap fun p => [p.1, p.2]

/-- The 24 wall cells of a tile in local coordinates. -/
def wallCells : List Cell := wallPairs.flatMap fun p => [p.1, p.2]

/-- Moves a local cell into tile `(a, b)`. -/
def shift (a b : ℕ) (v : Cell) : Cell := (K * a + v.1, K * b + v.2)

/-- The 28 local pairs of tile `(a, b)` in global coordinates. -/
def tilePairs (a b : ℕ) : List (Cell × Cell) :=
  (fillPairs ++ wallPairs).map fun p => (shift a b p.1, shift a b p.2)

/-- All tiles `(a, b)` of an `m x n` instance, row by row. -/
def tiles (m n : ℕ) : List (ℕ × ℕ) :=
  (List.range n).flatMap fun b => (List.range m).map fun a => (a, b)

/-- The centre of the tile of a cell `(a, b)` of `I`. -/
def centerOf (v : Cell) : Cell := shift v.1 v.2 center

/-- The reduction `f(I)`: original pairs moved to the tile centres, then the local pairs of
every tile. -/
def reduce (I : Instance) : Instance where
  m := K * I.m
  n := K * I.n
  pairs := I.pairs.map (fun p => (centerOf p.1, centerOf p.2)) ++
    (tiles I.m I.n).flatMap fun t => tilePairs t.1 t.2

/-! ## Size of `f(I)` -/

lemma tilePairs_length (a b : ℕ) : (tilePairs a b).length = 28 := by
  simp [tilePairs, fillPairs, wallPairs]

lemma length_flatMap_tilePairs (L : List (ℕ × ℕ)) :
    (L.flatMap fun t => tilePairs t.1 t.2).length = 28 * L.length := by
  induction L with
  | nil => simp
  | cons t L ih => simp [List.flatMap_cons, tilePairs_length, ih]; omega

lemma mem_tiles {m n : ℕ} {t : ℕ × ℕ} : t ∈ tiles m n ↔ t.1 < m ∧ t.2 < n := by
  rcases t with ⟨a, b⟩
  simp only [tiles, List.mem_flatMap, List.mem_range, List.mem_map, Prod.mk.injEq]
  constructor
  · rintro ⟨b', hb', a', ha', rfl, rfl⟩; exact ⟨ha', hb'⟩
  · rintro ⟨ha, hb⟩; exact ⟨b, hb, a, ha, rfl, rfl⟩

lemma tiles_nodup (m n : ℕ) : (tiles m n).Nodup := by
  unfold tiles
  rw [List.nodup_flatMap]
  refine ⟨fun b _ => (List.nodup_range).map (fun a a' h => (Prod.mk.inj h).1), ?_⟩
  refine (List.nodup_range).imp ?_
  intro b b' hbb'
  simp only [Function.onFun, List.disjoint_left, List.mem_map, List.mem_range]
  rintro x ⟨a, -, rfl⟩ ⟨a', -, h⟩
  exact hbb' (Prod.mk.inj h).2.symm

lemma tiles_length (m n : ℕ) : (tiles m n).length = m * n := by
  induction n with
  | zero => simp [tiles]
  | succ n ih =>
    simp only [tiles, List.range_succ, List.flatMap_append, List.length_append] at ih ⊢
    simp [ih, Nat.mul_succ]

/-- Size of `f(I)`: a `13m x 13n` grid with `k + 28mn` terminal pairs, computable in time
linear in `mn`. -/
theorem reduce_size (I : Instance) :
    (reduce I).m = 13 * I.m ∧ (reduce I).n = 13 * I.n ∧
    (reduce I).pairs.length = I.pairs.length + 28 * (I.m * I.n) := by
  refine ⟨rfl, rfl, ?_⟩
  simp only [reduce, List.length_append, List.length_map, length_flatMap_tilePairs, tiles_length]

/-! ## `f(I)` is a valid instance -/

/-- Global cells of tile `(a, b)` from local cells below 13 determine tile and local cell. -/
lemma shift_inj {a b a' b' : ℕ} {v w : Cell} (hv : v.1 < K ∧ v.2 < K) (hw : w.1 < K ∧ w.2 < K)
    (h : shift a b v = shift a' b' w) : a = a' ∧ b = b' ∧ v = w := by
  rcases v with ⟨x, y⟩; rcases w with ⟨x', y'⟩
  simp only [shift, K, Prod.mk.injEq] at h hv hw ⊢
  omega

lemma localTerms_lt : ∀ v ∈ localTerms, v.1 < K ∧ v.2 < K := by decide

lemma center_lt : center.1 < K ∧ center.2 < K := by decide

lemma localTerms_nodup : localTerms.Nodup := by decide

lemma center_not_mem_localTerms : center ∉ localTerms := by decide

lemma terminals_reduce (I : Instance) :
    (reduce I).terminals =
      I.terminals.map centerOf ++
        (tiles I.m I.n).flatMap fun t => localTerms.map (shift t.1 t.2) := by
  simp [Instance.terminals, reduce, tilePairs, localTerms, List.flatMap_append,
    List.flatMap_map, List.map_flatMap, List.flatMap_assoc]

theorem reduce_wf (I : Instance) (hI : I.WF) : (reduce I).WF := by
  constructor
  · intro v hv
    rw [terminals_reduce, List.mem_append] at hv
    simp only [Instance.InGrid, reduce, K]
    rcases hv with hv | hv
    · obtain ⟨w, hw, rfl⟩ := List.mem_map.1 hv
      have := hI.1 w hw
      simp only [Instance.InGrid] at this
      simp only [centerOf, shift, center, K]
      omega
    · obtain ⟨t, ht, hv⟩ := List.mem_flatMap.1 hv
      obtain ⟨w, hw, rfl⟩ := List.mem_map.1 hv
      have h1 := mem_tiles.1 ht
      have h2 := localTerms_lt w hw
      simp only [shift, K] at h2 ⊢
      constructor <;> omega
  · rw [terminals_reduce, List.nodup_append]
    refine ⟨?_, ?_, ?_⟩
    · refine hI.2.map ?_
      intro v w h
      have := shift_inj center_lt center_lt h
      exact Prod.ext this.1 this.2.1
    · rw [List.nodup_flatMap]
      refine ⟨fun t _ => localTerms_nodup.map_on ?_, (tiles_nodup _ _).imp ?_⟩
      · intro v hv w hw h
        exact (shift_inj (localTerms_lt v hv) (localTerms_lt w hw) h).2.2
      · intro t t' htt'
        simp only [Function.onFun, List.disjoint_left, List.mem_map]
        rintro x ⟨v, hv, rfl⟩ ⟨w, hw, h⟩
        have := shift_inj (localTerms_lt w hw) (localTerms_lt v hv) h
        exact htt' (Prod.ext this.1.symm this.2.1.symm)
    · intro x hx y hy hxy
      obtain ⟨v, -, rfl⟩ := List.mem_map.1 hx
      obtain ⟨t, -, hy'⟩ := List.mem_flatMap.1 hy
      obtain ⟨w, hw, rfl⟩ := List.mem_map.1 hy'
      have := shift_inj center_lt (localTerms_lt w hw) hxy
      exact center_not_mem_localTerms (this.2.2 ▸ hw)

end TouchlessNumberlink

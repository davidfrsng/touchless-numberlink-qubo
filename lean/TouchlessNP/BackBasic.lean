import TouchlessNP.ForwardMain

/-!
# Backward direction, part 1: walls, active ports and local degrees

Throughout, `col` is a Touchless Numberlink solution of `f(I)`. The *region* of a tile consists of its 145
non-wall cells.
-/

namespace TouchlessNumberlink

open Relation

/-- Region cells in local coordinates. -/
def regionLocal : List Cell := allLocal.filter fun w => !wallCells.contains w

lemma mem_regionLocal {w : Cell} : w ∈ regionLocal ↔ w ∈ allLocal ∧ w ∉ wallCells := by
  simp [regionLocal, List.contains_iff_mem]

lemma wallCells_local {w : Cell} (h : w ∈ wallCells) : w.1 < 13 ∧ w.2 < 13 := by
  have hb : wallCells.all (fun w => w.1 < 13 && w.2 < 13) = true := by decide
  have := List.all_eq_true.1 hb w h
  simpa using this

lemma mem_wallCells {w : Cell} (h : w ∈ wallCells) :
    ∃ j < 12, ∃ p, wallPairs[j]? = some p ∧ (w = p.1 ∨ w = p.2) := by
  obtain ⟨p, hp, hw⟩ := List.mem_flatMap.1 h
  obtain ⟨j, hj, rfl⟩ := List.mem_iff_getElem.1 hp
  have hl : wallPairs.length = 12 := by simp [wallPairs]
  refine ⟨j, hl ▸ hj, _, List.getElem?_eq_getElem hj, ?_⟩
  simpa using hw

/-- Port cells of a tile (local). -/
lemma port_local (d : Dir) : d.port.1 < 13 ∧ d.port.2 < 13 := by cases d <;> decide

lemma port_region (d : Dir) : d.port ∈ regionLocal := by cases d <;> decide

variable {I : Instance} {col : Cell → ℕ}

section
variable (hwf : I.WF) (hs : (reduce I).IsTouchlessSolution col)
include hwf hs

/-- A wall cell has its own colour, shared only with its domino partner. -/
lemma wall_class {v : Cell} (hv : (reduce I).InGrid v) (hw : loc v ∈ wallCells) :
    ∃ v', Adj v v' ∧ loc v' ∈ wallCells ∧
      ∀ u, (reduce I).InGrid u → col u = col v → u = v ∨ u = v' := by
  have ht := reduce_inGrid.1 hv
  obtain ⟨j, hj, p, hp, hvp⟩ := mem_wallCells hw
  obtain ⟨hw1, hw2, -, -, h11, h12, h21, h22, hadj⟩ := wall_facts hj hp
  set a := (tileOf v).1
  set b := (tileOf v).2
  have hidx := reduce_pairs_tile (I := I) (r := 16 + j) ht.1 ht.2 (by omega)
  have hfl : fillPairs.length = 16 := by simp [fillPairs]
  rw [List.getElem?_append_right (by rw [hfl]; omega), hfl,
    show 16 + j - 16 = j by omega, hp] at hidx
  simp only [Option.map_some] at hidx
  obtain ⟨hlt, hget⟩ := List.getElem?_eq_some_iff.1 hidx
  have hwfJ := reduce_wf I hwf
  have hpadj : Adj (shift a b p.1) (shift a b p.2) := adj_shift.2 hadj
  have hdom := domino (reduce I) hs hwfJ ⟨_, hlt⟩ (by simp only [List.get_eq_getElem, hget]; exact hpadj)
  simp only [List.get_eq_getElem, hget] at hdom
  have hterm := hs.term ⟨_, hlt⟩
  simp only [List.get_eq_getElem, hget] at hterm
  have hv' : v = shift a b (loc v) := (shift_tileOf_loc v).symm
  rcases hvp with he | he
  · refine ⟨shift a b p.2, ?_, ?_, ?_⟩
    · rw [hv', he]; exact hpadj
    · rw [loc_shift ⟨h21, h22⟩]; exact hw2
    · intro u hu hcu
      have hcv := hterm.1
      rw [← he, ← hv'] at hcv
      rcases hdom u hu (hcu.trans hcv) with h | h
      · left; rw [h]; rw [he] at hv'; exact hv'.symm
      · right; exact h
  · refine ⟨shift a b p.1, ?_, ?_, ?_⟩
    · rw [hv', he]; exact adj_symm hpadj
    · rw [loc_shift ⟨h11, h12⟩]; exact hw1
    · intro u hu hcu
      have hcv := hterm.2
      rw [← he, ← hv'] at hcv
      rcases hdom u hu (hcu.trans hcv) with h | h
      · right; exact h
      · left; rw [h]; rw [he] at hv'; exact hv'.symm

/-- (W1) An equally coloured cell of a region cell is a region cell. -/
lemma region_of_same {u v : Cell} (hu : (reduce I).InGrid u) (hv : (reduce I).InGrid v)
    (hvR : loc v ∉ wallCells) (hc : col u = col v) : loc u ∉ wallCells := by
  intro huw
  obtain ⟨u', -, hu'w, hcls⟩ := wall_class hwf hs hu huw
  rcases hcls v hv hc.symm with rfl | rfl
  · exact hvR huw
  · exact hvR hu'w

end

end TouchlessNumberlink

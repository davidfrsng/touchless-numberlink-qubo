import TouchlessNP.ForwardMain
import TouchlessNP.BackPath

/-!
# Main theorem: correctness of the reduction from Zig-Zag Numberlink to Touchless Numberlink
-/

namespace TouchlessNumberlink

/-- Backward direction (Lemmas 3 and 4 and the path tracing). -/
theorem touchless_to_zz {I : Instance} (hI : I.WF) : (reduce I).TouchlessSolvable → I.ZZSolvable :=
  fun ⟨_, hs⟩ => zz_of_touchless hI hs

/-- **Main theorem**: `I` has a Zig-Zag Numberlink solution iff `f(I)` has a Touchless Numberlink solution. -/
theorem reduce_correct (I : Instance) (hI : I.WF) : I.ZZSolvable ↔ (reduce I).TouchlessSolvable :=
  ⟨zz_to_touchless hI, touchless_to_zz hI⟩

end TouchlessNumberlink

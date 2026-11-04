import FlowFreeNP.ForwardMain
import FlowFreeNP.BackPath

/-!
# Main theorem: correctness of the reduction from Zig-Zag Numberlink to Flow Free
-/

namespace FlowFree

/-- Backward direction (Lemmas 3 and 4 and the path tracing). -/
theorem ff_to_zz {I : Instance} (hI : I.WF) : (reduce I).FFSolvable → I.ZZSolvable :=
  fun ⟨_, hs⟩ => zz_of_ff hI hs

/-- **Main theorem**: `I` has a Zig-Zag Numberlink solution iff `f(I)` has a Flow Free solution. -/
theorem reduce_correct (I : Instance) (hI : I.WF) : I.ZZSolvable ↔ (reduce I).FFSolvable :=
  ⟨zz_to_ff hI, ff_to_zz hI⟩

end FlowFree

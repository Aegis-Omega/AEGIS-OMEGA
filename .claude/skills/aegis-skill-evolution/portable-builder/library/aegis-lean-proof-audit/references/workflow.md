# Proof readiness checklist

| Boundary | Evidence to inspect | State |
| --- | --- | --- |
| Exact repository/head | remote PR/head SHA | VERIFIED/OPEN/UNKNOWN |
| Statement fidelity | source vs quantifiers/Lean declaration | VERIFIED/OPEN/UNKNOWN |
| Dependency provenance | pin, source and `.olean` receipts | VERIFIED/OPEN/UNKNOWN |
| Compilation | real exit status at target ref/toolchain | VERIFIED/OPEN/UNKNOWN |
| Axiom audit | `#print axioms` exact target | VERIFIED/OPEN/UNKNOWN |
| CI | actual workflow and check conclusions | VERIFIED/OPEN/UNKNOWN |
| Reviewer/copyright | independently established source evidence | VERIFIED/OPEN/UNKNOWN |
| Protected branch | unchanged unless explicitly authorized | VERIFIED/OPEN/UNKNOWN |

Keep RH work and metadata-only PR review separate. No merge or protected-main changes on an audit request.

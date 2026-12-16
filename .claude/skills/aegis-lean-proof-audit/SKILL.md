---
name: aegis-lean-proof-audit
description: "Audit Lean 4 proof claims, sorryAx, exact GitHub heads, CI checks and formal-conjectures contribution boundaries without conflating build success with proof."
---

# AEGIS Lean Proof Audit

## Use when
Use for Lean 4, Mathlib, Riemann hypothesis formalisation, theorem verification, `.olean` checkpoints, CI, proof claims, and PR assessment.

## Mandatory source-of-truth sequence
1. Identify the repository, exact branch/PR/commit SHA, current head, and target declaration. Never inspect stale heads while claiming current status.
2. Read existing repository `AGENTS.md`, `PROOFS.md`, `CONTRIBUTING.md` and directory README on the exact ref before changing anything. Follow repository conventions, including the distinction between statement files and proof repositories.
3. Reuse proven artifacts: source/binary hashes, saved receipts, prior green jobs, exact `.olean` versions and CI logs. Recheck provenance and relation to the current tree.
4. Identify the *exact* theorem and its dependencies. Trace dependencies, assumptions, imported axioms, `sorry` and `sorryAx`. Do not infer a global conclusion from a local lemma, successful compilation, metadata or a proof sketch.
5. Run the narrowest legitimate build/test; collect the actual stdout/stderr and exit status. Where possible execute `#print axioms <TheoremName>` against the exact declaration and report the full result.
6. Verify proofs, integration, compilation, kernel/axiom status and CI independently. Do not collapse them into one green/red badge.
7. For official `formal-conjectures` contributions, respect its statement-first scope: substantive longer proofs belong in a proof repository and are linked using the appropriate `formal_proof` mechanism. Never weaken theorem statements or delete obligations to force a green build.

## Distinguish proof states
- VERIFIED statement: the source and Lean statement have been checked for fidelity.
- VERIFIED build: exact target compiled on a specified commit and toolchain.
- VERIFIED axiom audit: actual `#print axioms` output inspected; note all nonstandard axioms.
- VERIFIED theorem: exact theorem is kernel-checked and free of `sorryAx`, with additional trust assumptions disclosed.
- OPEN: any specific unresolved theorem, dependency, audit, integration or check.

## Non-negotiable
A `sorry` placeholder may be appropriate for stating an open conjecture and can compile. It does **not** prove that conjecture. Never claim RH solved without a valid complete mathematical proof and supporting formal audit.

## External authoritative repo guidance
- https://github.com/tarikskalic33/formal-conjectures/blob/main/AGENTS.md
- https://github.com/tarikskalic33/formal-conjectures/blob/main/PROOFS.md
- https://github.com/tarikskalic33/formal-conjectures/blob/main/CONTRIBUTING.md
These links are starting points, not substitutes for reading the rules on the exact target ref.

See `references/workflow.md` for the task-specific record format.

## Exact existing RH checkpoint route (v2)
First inspect the exact current heads of PR #90 and isolated draft PR #91, not their stale body text. Read the pinned RH `OFFICIAL_CHECKPOINT_HANDOFF.md`, `scripts/rh_restore_source_bound_oleans.py`, `scripts/rh_submission_from_checkpoint.py`, and `.github/workflows/rh-cofinal-actual-schur-v1.yml` before generating proof infrastructure. The restored `.olean` is usable only when source blobs and transitive dependencies are exact; recompile proof targets/axiom audits. Preserve `RiemannHypothesis.riemannHypothesis` and its theorem type. Never equate a completed build with discharge of RH.

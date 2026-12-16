# Source-index snapshot (not live proof)

Snapshot observed: 2026-10-24 | Origin: GitHub connector read-only inspection
Snapshot SHA256: `b2793341fc9670081fda29e58f8af66b9f0ef41297859bf4330364f5f4ca6a4a`

**WARNING:** Re-fetch exact current source HEAD and latest CI before every execution. This index is historical, and issue/PR prose is not an independently verified test. Changed HEAD => NEEDS_REVIEW.

| Source | Observed identity | Action boundary |
|---|---|---|
| [rh_pr_90](https://github.com/tarikskalic33/formal-conjectures/pull/90) | HEAD `b4170d0c1c39940948adcbd89ec4fcc1b4c2e061` | Do not equate branch integration, successful run, or generated proof graph with unconditional RH; direct proof+axiom gate required |
| [rh_pr_91](https://github.com/tarikskalic33/formal-conjectures/pull/91) | HEAD `d6dc5256a0a73773438cad49da222ff239b3aaf6` | Draft/isolated, no merge; historical PR-body 932df61 is not current head |
| [rh_agents](https://github.com/tarikskalic33/formal-conjectures/blob/main/AGENTS.md) | blob `7b2593ef0e0d8944c6e32f72c2468079cc04aa3b` | Repository statements vs proof artifacts; check narrowed build and changes |
| [rh_proofs](https://github.com/tarikskalic33/formal-conjectures/blob/main/PROOFS.md) | blob `edf4eb1afdbf0182fd9ac603d0f23adf97003d4c` | A compiled sorry file is not a proof. Use #print axioms; formal_proof linked source must entail target |
| [rh_contributing](https://github.com/tarikskalic33/formal-conjectures/blob/main/CONTRIBUTING.md) | blob `afe4fa32c8d2f9ede2165d099195d10387310bf7` | 25-50 line limit for long statements repo proof; longer proofs external and linked |
| [rh_submission_handoff](https://github.com/tarikskalic33/formal-conjectures/blob/49ac30550dab89396aed0a9f04421437b8051b28/research/rh/assembly/OFFICIAL_CHECKPOINT_HANDOFF.md) | blob `5b2eabaf8e77cb9308999055cfe9b99250c51015` | Read actual exact-source gate script; handoff is a historical pinned record, not current CI result |
| [rh_checkpoint_restorer](https://github.com/tarikskalic33/formal-conjectures/blob/49ac30550dab89396aed0a9f04421437b8051b28/scripts/rh_restore_source_bound_oleans.py) | blob `6c2f322df4ad3fb635cae6b445538272c2a7ed0a` | Reuse only source-bound SHA verified .olean; target/axiom-audited declarations must recompile |
| [rh_workflow](https://github.com/tarikskalic33/formal-conjectures/blob/b4170d0c1c39940948adcbd89ec4fcc1b4c2e061/.github/workflows/rh-cofinal-actual-schur-v1.yml) | blob `bd4b10a18356846a1795845363af75985977dffc` | Exact SHA checkout, non-cancelling cofinal runs and pinned toolchain; workflow presence != successful run |

No CI success, theorem result, service repair or deployed integration is asserted by this table.

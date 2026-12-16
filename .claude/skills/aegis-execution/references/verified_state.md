# Source-index snapshot (not live proof)

Snapshot observed: 2026-10-24 | Origin: GitHub connector read-only inspection
Snapshot SHA256: `b2793341fc9670081fda29e58f8af66b9f0ef41297859bf4330364f5f4ca6a4a`

**WARNING:** Re-fetch exact current source HEAD and latest CI before every execution. This index is historical, and issue/PR prose is not an independently verified test. Changed HEAD => NEEDS_REVIEW.

| Source | Observed identity | Action boundary |
|---|---|---|
| [ag_issue_776](https://github.com/Aegis-Omega/AEGIS-OMEGA/issues/776) | issue state: open | BLOCK: signature_root format is not signature verification; never synthesize operator approval |
| [ag_issue_774](https://github.com/Aegis-Omega/AEGIS-OMEGA/issues/774) | issue state: open | HOLD / NO_NEW_SPEND absent explicit operator authority; billing effective 2026-10-27 per issue |
| [ag_pr_773](https://github.com/Aegis-Omega/AEGIS-OMEGA/pull/773) | HEAD `6f1869054893459cf478cf58cb10a5cca955fbaa` | Existing issue_evolution + optimus_company_tick are read-only selection; admission != selection; exact HEAD differs from stale PR-body references |
| [ag_pr_775](https://github.com/Aegis-Omega/AEGIS-OMEGA/pull/775) | HEAD `bb5b8ad6c5e3d82d932104ab32febf69872d490a` | Reuse existing Bridge, Cockpit, Studio, MCP; local test claims are not hosted CI admission |
| [rh_pr_90](https://github.com/tarikskalic33/formal-conjectures/pull/90) | HEAD `b4170d0c1c39940948adcbd89ec4fcc1b4c2e061` | Do not equate branch integration, successful run, or generated proof graph with unconditional RH; direct proof+axiom gate required |
| [rh_pr_91](https://github.com/tarikskalic33/formal-conjectures/pull/91) | HEAD `d6dc5256a0a73773438cad49da222ff239b3aaf6` | Draft/isolated, no merge; historical PR-body 932df61 is not current head |
| [rh_agents](https://github.com/tarikskalic33/formal-conjectures/blob/main/AGENTS.md) | blob `7b2593ef0e0d8944c6e32f72c2468079cc04aa3b` | Repository statements vs proof artifacts; check narrowed build and changes |
| [rh_submission_handoff](https://github.com/tarikskalic33/formal-conjectures/blob/49ac30550dab89396aed0a9f04421437b8051b28/research/rh/assembly/OFFICIAL_CHECKPOINT_HANDOFF.md) | blob `5b2eabaf8e77cb9308999055cfe9b99250c51015` | Read actual exact-source gate script; handoff is a historical pinned record, not current CI result |
| [ag_readme](https://github.com/Aegis-Omega/AEGIS-OMEGA/blob/main/README.md) | blob `0d660c55de011dccdb6e2d160cb84921015011e9` | AdaptivePower <= ReplayVerifiability; canonical runtime / existing governance tests |
| [ag_handoff](https://github.com/Aegis-Omega/AEGIS-OMEGA/blob/main/HANDOFF.md) | blob `92c718bc35ec2418c425f03ff0107c26523fe41a` | Historical handoff as of July 2026, do not promote older live observations to present |
| [ag_ci](https://github.com/Aegis-Omega/AEGIS-OMEGA/blob/main/.github/workflows/ci.yml) | blob `b87b8a5e3a5d60b8d7c1fc166c064c56aa4ee417` | Seven-scale gates; workflow code not evidence of a currently green run |
| [ag_optimus](https://github.com/Aegis-Omega/AEGIS-OMEGA/blob/6f1869054893459cf478cf58cb10a5cca955fbaa/scripts/optimus_company_tick.py) | blob `9c5a249221cb6e493bc66d05e57365eba334bb11` | Use existing issue_evolution graph; selector is ADVISORY, execution_effect=NONE, authorization separate |
| [ag_skill_tree](https://github.com/Aegis-Omega/AEGIS-OMEGA/blob/main/harness/skill_tree.json) | blob `27cfea76e6beba19f5d1da335fa31445ffa035b4` | Pre-existing skill catalog: schema 2.0.0, non-authoritative until observed; UNOBSERVED entries are not proven capabilities |

No CI success, theorem result, service repair or deployed integration is asserted by this table.

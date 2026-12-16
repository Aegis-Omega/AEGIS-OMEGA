# Skill evolution receipt

Include: project, exact source head, source blob hashes, trusted issue graph/receipt identity, before-state, action and actual tool effects, test commands + raw outcomes, independent verification, head drift, authority effect, execution effect, remaining OPEN and UNKNOWN items.

Promotion rule: observed issue/PR text -> HISTORY; checked exact-head source+logs -> KNOWLEDGE; tests on actual path -> CAPABILITY. Do not let a successful ZIP build imply installed skill or completed external work.

The generated `verified_state.md` is an observed snapshot. On each new task refresh live heads; if the exact HEAD differs, mark all inherited claims NEEDS_REVIEW and recover newest source-bound checkpoint.

## Portability interface

Canonical interfaces: `aegis.provider_neutral_intake.v1` and `aegis.provider_agnostic_handoff.v1`. The `SKILL.md` and ZIP transport are neutral; operations resolve per provider at runtime. Missing connector authorization, unavailable archives and CI failures remain explicitly `UNKNOWN`, `MISSING` or `OPEN`. Never treat a successful import as a trusted approval, a mathematical proof, or a completed job.

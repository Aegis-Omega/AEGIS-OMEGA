# sovereign-omega-v2

Repository rules, commands and frozen-file hashes are in the root `CLAUDE.md`. This page
holds only what is specific to this directory. Rules in `.claude/rules/` load when you
open matching files. The previous long version is
`docs/archive/2026-12-23/sovereign-omega-v2-CLAUDE.full.md` (repository root).

## Checks

```bash
npm run test -- test/unit/jcs.test.ts                    # first, before touching hashing
npm run test -- test/unit/<name>.test.ts                 # one file
npm run test && npm run typecheck && npm run build       # Gate 8, before a TypeScript commit
python python/tests/test_platform.py                     # platform contract
python python/tests/stress_test.py --quick               # about 60 s
python python/tests/stress_test.py --crash-loops         # about 10 min
python python/tests/stress_test.py                       # 12 h, only before production
```

If hashing (`jcs.test.ts`) fails, results of the other gates mean nothing: fix it first.

## Critical Invariants

- TypeScript: the list in the root `CLAUDE.md`, plus: no `array.length` as a sequence
  number, version mismatch is a hard abort, `MutationOperatorRegistry.seal()` before the
  gates run, V4/V5 never in VCG calibration.
- Python: sequence numbers instead of `time.time()`, bit-shifted integer arithmetic in the
  core matrix, PGCS passes before TGCS telemetry counts, `corruption_count == 0`.

## Epistemic tiers

T0 mechanically proven · T1 empirically validated · T2 engineering hypothesis ·
T3 research conjecture · T4/T5 speculative, `docs/` only. A T4/T5 idea never grounds a
T0–T2 claim.

## Corpus Sovereignty

Research corpus enters through the `corpus-ingestion` skill, not by pasting raw narrative
into code or prompts.

# Instructions for coding agents: sovereign-omega-v2

Also read [`CLAUDE.md`](CLAUDE.md) here and the repository's [`AGENTS.md`](../AGENTS.md). What the code is: [`README.md`](README.md).

## Before you start

1. Run `node scripts/verify-hashes.mjs`. If it fails, stop and report it.
2. Check `../REPO_MAP.md` to see whether the code you are about to change is used.
3. Read the file you will edit and its tests.

## Checks

Run the tests in this order. If one fails, stop and report the command and the first error.

```bash
npm run test -- test/unit/jcs.test.ts
npm run test -- test/unit/sequence.test.ts
npm run test -- test/unit/immutable.test.ts
npm run test -- test/unit/reducer.test.ts
npm run test -- test/unit/vcg.test.ts
npm run test -- test/unit/gate.test.ts
npm run test -- test/integration/replay.test.ts test/integration/pipeline.test.ts
npm run test && npm run typecheck && npm run build
```

For Python changes:

```bash
python python/tests/stress_test.py --quick
python python/tests/stress_test.py --crash-loops   # about 10 minutes
python python/tests/stress_test.py                 # 12 hours, only before a production release
```

## Rules

- No `Date.now()` in TypeScript core code, and no `time.time()` in Python code whose output must be reproducible.
- Use Bernstein bounds, not Hoeffding.
- Do not use V4 or V5 in VCG calibration.
- A version mismatch stops the program.
- The PGCS check must pass before TGCS or AFSE numbers mean anything.
- The full list is in `handoff/05_INVARIANTS.md`.

## Files with extra limits

- `python/gate.py`, `python/dna.py`, `python/router.py` and `docs/SOVEREIGN_OMEGA_INTEGRATED_SPEC_v2.md` are frozen. Changing them needs a `/guardian` verdict of APPROVED. A hook blocks other writes.
- `handoff/` also needs that approval.
- `src/core/`, `src/event/`, `src/gate/` and `python/core_matrix.py` take bug fixes only.

## When something is unclear

Check `docs/SOVEREIGN_OMEGA_INTEGRATED_SPEC_v2.md`, then `docs/SOVEREIGN_OMEGA_IMPL_BRIEF_Qwen.md`. If they do not settle it, leave `// AGENT-FLAG: ambiguity at [location]: [description]` in the code, report it and stop. Do not deploy; the operator does that.

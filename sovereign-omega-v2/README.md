# sovereign-omega-v2

A TypeScript library for keeping records that can be replayed and checked, and a Python server that calls AI models. Most of the TypeScript is used only by its tests; see [`REPO_MAP.md`](../REPO_MAP.md).

## What is in it

| Path | What it does |
|------|--------------|
| `src/core/` | Turns data into one fixed byte form (RFC 8785) and hashes it with SHA-256 |
| `src/event/`, `src/ledger/` | Numbered events in a hash-linked log |
| `src/projection/`, `src/pipeline/` | Rebuild state by replaying the log |
| `src/gate/`, `src/calibration/` | Statistical checks that accept or reject a result |
| `src/consensus/` | Vote counting with a fixed threshold |
| `src/constitutional/` | Limits on how much the system may change at once |
| `python/bridge.py` | HTTP server on port 7890: `/health`, `/node`, `/claude`, `/platform/*` |

A replayed record shows that nothing changed. It does not show that the recorded answer was correct or safe.

## Build and test

```bash
npm install
npm run test -- test/unit/jcs.test.ts                 # run this one first
npm run test && npm run typecheck && npm run build    # must pass before a commit
node scripts/verify-hashes.mjs                        # protected files are unchanged

python python/tests/test_platform.py
python python/tests/stress_test.py --quick            # about a minute
```

## Rules the code depends on

- No `Date.now()` outside `src/event/uuid.ts`; the same input must always give the same output.
- No `Set` or `Map` in `ProjectionState`, because they have no fixed byte form.
- Hash with `canonicalizeJCS`, never with `JSON.stringify`.
- Call `deepFreeze` on state objects after building them.
- A version mismatch stops the program; there is no fallback.

`python/gate.py`, `python/dna.py`, `python/router.py` and `docs/SOVEREIGN_OMEGA_INTEGRATED_SPEC_v2.md` are protected. A hook blocks edits to them; see [`AGENTS.md`](AGENTS.md).

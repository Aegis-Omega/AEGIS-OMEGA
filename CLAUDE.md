# CLAUDE.md

Read `AGENTS.md` first (operator, rules, priorities). This page holds only what an agent
needs to change code here. `REPO_MAP.md` says what is wired, tested-only or dead;
`WORKFLOW.md` is the operating loop. Anything in `docs/archive/` is history, not
instruction (the previous long version of this file is `docs/archive/2026-12-22/CLAUDE.full.md`).

## Working rules

1. **Think first.** State assumptions; if a request has two readings, say which you took.
2. **Smallest change that works.** No speculative features, abstractions or config.
3. **Surgical.** Touch only what the task needs; match local style; remove only the
   orphans your change created. Mention unrelated dead code, do not delete it.
4. **Verify.** Turn the task into a check (a test, a command, a CI job) and run it.
   Report what ran and what did not.
5. **Debug against reality.** When sources disagree, trust, in order: the live system,
   the code paths that actually run, tests and CI logs, `REPO_MAP.md`, this file, then
   older docs. A stale doc is a finding, not a fix target.
6. **Reuse before building.** Skills in `sovereign-omega-v2/.claude/skills/`, the `aegis`
   CLI/SDK in `packages/aegis-py/`, the inference router in `packages/shared/`.

## Layout (what runs)

| Path | What |
|---|---|
| `sovereign-omega-v2/python/bridge.py` (+ modules) | Governance/swarm HTTP service, port 7890; Cloud Run |
| `vertex/serve.py` | Platform proxy; bundles `agents/` and `harness/` |
| `aegis-cl-psi/`, `aegis-runtime/` | Rust engines (CI-gated) |
| `hub/` | Storefront; payments via `supabase/functions/verify-{stripe,paypal}` |
| `platform-picker/`, `hook-generator/`, `content-calendar/` | Paid tools on `packages/shared` |
| `cockpit/`, `studio/`, `tactical/` | Internal dashboards |
| `sovereign-omega-v2/src/` | TypeScript governance library — mostly tested-only (see `REPO_MAP.md` §2) |

## Commands

```bash
cd sovereign-omega-v2 && npm run test && npm run typecheck && npm run build   # Gate 8, before TS commits
cd sovereign-omega-v2 && python python/tests/test_platform.py                  # Python platform contract
cd aegis-cl-psi && cargo test        # never --all-features (hip/rocblas need ROCm)
cd aegis-runtime && cargo test
cd sovereign-omega-v2 && node scripts/verify-hashes.mjs                        # hash integrity
```

Wrong working directory is the most common false failure: check `pwd` first.

## Pull requests and required checks

- Branch from `origin/main`, one PR per task. Never push to `main`; push with
  `git push -u origin <branch>`, run `scripts/merge_gate.py`, turn on auto-merge and keep the PR green yourself
  (AGENTS.md, "Driving a PR to main without waiting").
- `.claude.json` and `skill-hashes.sha256` are generated. Never edit them by hand:
  `python3 scripts/build-cognitive-manifest.py --canonical-source-ref --parent-state-hash <state_hash of origin/main:.claude.json>`
  then `--check` with the same flags. After `main` moves, regenerate again.
- Required on `main` (branch rules, 2026-12-22): Automaton-2, Automaton-3, kernel-one,
  osv-scan, Body cites current head, Main branch enforcement. Trusted Cognitive Admission
  and pr-overlap-guard also gate the PR. Run `scripts/trusted-cognitive-admission-v2.py`
  locally on a clean worktree (local `node_modules` symlinks are reported as violations).
- If a PR body names a head ("current head", "exact head:"), it must cite the full
  current head SHA, or "Body cites current head" fails.

## Invariants

- **TypeScript:** no `Date.now()` outside `src/event/uuid.ts`; no `Set`/`Map` in
  `ProjectionState`; integrity hashing only via `canonicalizeJCS` (RFC 8785 → SHA-256);
  `deepFreeze` state after construction; `.js` suffix on imports; Bernstein bounds.
- **Rust:** `BTreeMap`/`BTreeSet` only; `f64` hashed as `to_bits().to_be_bytes()`;
  big-endian in hash inputs; saturating arithmetic.
- **Python:** no `time.time()` in determinism-critical paths; `corruption_count == 0`.
- Never conflate: test pass ≠ correctness · auditability ≠ safety · governance ≠ alignment.

## Frozen files (change only with operator approval)

| File | SHA-256 |
|---|---|
| `sovereign-omega-v2/python/gate.py` | `bbe942b819594fd522b421bb9d3aa084735a873d526f35a1e782f31346f3d0fc` |
| `sovereign-omega-v2/python/dna.py` | `cd30ddd5db0403b0e64fb30ce53e0373997fc53cb900a26167eef7d0b69cf8d8` |
| `sovereign-omega-v2/python/router.py` | `8c06ed37a7d95d9de9129c32a426fe5c2b0cd960c2cf5c84c71726b72e6cf941` |

## Models, secrets, deploy

- Claude model defaults live in code (`AEGIS_SWARM_MODEL`, `AEGIS_DEFAULT_MODEL`,
  `CLAUDE_MODEL`); read them there, not here. `ANTHROPIC_API_KEY` is the default path;
  `AEGIS_USE_VERTEX=true` is opt-in only (auto-selecting Vertex caused a GCP bill).
- Never commit `.env` files, credentials or `.claude/settings.local.json`.
  `SUPABASE_SERVICE_ROLE_KEY` is server-side only.
- Payment tokens are minted server-side only (Supabase edge functions); never add
  client-side minting.
- Cloud Run auto-deploy is off (`deploy.yml`, `deploy-cloud-run.yml` are
  `workflow_dispatch` only) for billing safety; Vercel builds the hub on push.

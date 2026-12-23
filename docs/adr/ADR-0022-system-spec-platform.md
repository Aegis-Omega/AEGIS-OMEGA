# ADR-0022: SystemSpec, from a described need to a running system

Status: **Accepted by the operator on 2026-12-23.** Only step 0 has started; nothing else here is built.
Canonical base: `d71726c60c00d1c6650b45fd8e79662f546bf512` (`main`, 2026-12-23)
Depends on: ADR-0021 (authority), epic #734 (Universal Work Plane), PR #837 (Work Contract compiler)

## Context

The product takes a described need and produces a running, versioned, testable system: data model, agents, workflows, UI, permissions and tests. Every action leaves a receipt, and only a person can release.

The repository already has most of the evidence and authority parts. It has no `SystemSpec`, no runtime that runs one, no real sandbox, and no desktop or mobile app. The Universal Work Plane issues (UWP-01 to UWP-12) already plan the work contract, durable workflows, policy boundary, MCP/A2A, SDK and workbench. A second engine beside them would duplicate that programme.

## Decision in one paragraph

Add one new layer, `SystemSpec`, above the existing Work Contract. A fixed, reviewed runtime **interprets** the spec; the first version generates no code at all. The model only proposes a spec. A person approves an exact digest with a passkey, and that approval is the only way to release. Web comes first, inside `hub`. Desktop uses Tauri 2. Mobile uses Tauri 2 only if a short spike passes three tests, otherwise Expo/React Native.

## Decisions

### D1. `SystemSpec` is data, and it compiles to what already exists

- One JSON document, canonicalised with the existing RFC 8785 code and identified by SHA-256. A new version names its parent digest.
- Sections: `entities`, `agents`, `workflows`, `views`, `capabilities`, `budgets`, `acceptance_tests`, `data_protection`, `ai_use`.
- The type contract is written once in WIT and projected to Rust, TypeScript and Python by `packages/aegis-interface`, whose equivalence gate already runs.
- Each workflow compiles to a Work Contract (PR #837), which already rejects cycles, wildcard scopes, missing acceptance checks and authority above the ceiling.
- `data_protection` is mandatory for any field marked personal: purpose, lawful basis, retention. A spec without it does not validate.
- `ai_use` is mandatory. Uses under AI Act Art. 5 are refused. Annex III areas are held for legal review.

*Open point:* the WIT subset has records, variants, lists, options and ranges. Whether that covers every section is unproven; the first task is to write the contract and find out.

### D2. Version 1 interprets specs. It does not generate code

| Option | For | Against |
|---|---|---|
| A. Model writes React, SQL and server code | Most flexible | Every system needs a sandbox and review; hard to diff; conflicts with Apple 2.5.2 on iOS |
| **B. Fixed runtime interprets a declarative spec (chosen)** | Small attack surface, readable diffs, the same spec on all surfaces | Limited to what the component and step catalogues offer |
| C. New engine beside UWP | Clean start | Duplicates #734; excluded by the brief |

When the catalogue is not enough, version 2 adds **custom functions as WebAssembly modules**. Each has a declared import list and no ambient access:

- Hosted: Cloudflare Dynamic Workers with `globalOutbound: null`. Cloudflare documents this as blocking all outbound access, with bindings as the only capabilities. They need the Workers Paid plan (from $5 per month), so enabling them is an operator spending decision.
- Local (desktop): Wasmtime 52, the same module and digest.
- *Unproven:* that one module gives identical results on both hosts. A spike must show this before version 2 starts.

The existing `sandbox.ts` must not be described as isolation. It keeps an allowlist and returns `is_isolated: true` as a constant.

### D3. A release needs a person's passkey over an exact digest

Before step 0, `ApprovalGrant.signature_root` was only checked for shape (64 hex characters), so an invented value passed (#776). Step 0 makes the evaluator deny every approval until a signature is verified. This decision defines that signature.

- A **release statement** binds: spec digest, diff digest, test-report digest, policy digest, granted capabilities, previous release and expiry.
- Its SHA-256 is the WebAuthn challenge. The person signs with a passkey, with user verification required. WebAuthn Level 3 is a W3C Recommendation (25 August 2026).
- The server stores public keys only and cannot approve on the person's behalf. The HMAC key in `kernel-one` cannot give this property, because whoever verifies can also sign.
- Approval lifecycle reuses the signed Ed25519 event chain in `src/scale-os/control-plane.ts` (request, grant, deny, revoke, expire, execute, revert). It is tested and currently has no importers.

*Limit:* a passkey proves who approved a digest, not that the screen showed the true diff. The approval screen is therefore part of the fixed client, and the CLI can recompute the digest independently.

### D4. One authority evaluator, everywhere

ADR-0021 allows exactly one evaluator, and it is in Python. The hosted API is TypeScript and the desktop core is Rust.

- Port only the pure `AuthorityEvaluator.evaluate` function (about 100 lines) to Rust in the existing WASM kernel package. Python stays the reference.
- CI runs shared vectors through both and fails on any difference, the way `verifiable/cross_language` does now.
- Until the vectors match, TypeScript entry points deny every action above D0.

### D5. Generated systems cannot reach the kernel, the gates, the log or their own permissions

- Records live in one table keyed by tenant, system, entity and record, and are validated against the spec. Generated systems never run DDL.
- Tenant isolation uses Postgres row-level security in the existing Supabase project (`eu-central-1`).
- Receipts are append-only: no update or delete grant for any runtime role, plus a trigger that refuses both.
- Capabilities come from the signed release, never from the running system. Asking for more means a new spec version and a new approval.

*Trade-off:* generic records are slower for heavy reporting and have no database-level foreign keys. Acceptable for version 1; revisit on measured load.

### D6. What "replayable" means

Model output is not reproducible, so one word must not cover three cases. Every receipt carries its class:

| Class | Example | What a verifier can do |
|---|---|---|
| `DETERMINISTIC` | validation, policy decision, state change | Re-run and get the same bytes |
| `RECORDED` | model call | Check stored input and output against their hashes. Not re-run |
| `EXTERNAL` | email, payment, webhook | Check the idempotency key and recorded response. Never re-sent |

`is_replay_reconstructable: True` is a hardcoded constant in the Python bridge today. It must be computed or removed.

### D7. Model providers

- The existing `inference-router.ts` moves server-side. It reads `VITE_*_API_KEY` in the browser now, so any configured key would ship in the bundle.
- Providers and models come from configuration, hosted or local. No default in code.
- Model output is always a proposal: it passes schema validation and policy like any other untrusted input.

### D8. Surfaces

| Surface | Choice | Reason |
|---|---|---|
| Web (first) | `hub`: React 19, Vite 8, Tailwind 3, existing tokens in `hub/public/design-system` | UWP-12 already places the workbench here |
| Desktop | Tauri **2.13** | Rust core and React UI are reused; updater signatures are mandatory by design. 3.0 is alpha, so not used |
| Mobile | Tauri 2 **if the spike passes**, else Expo 58 / React Native 0.89 | See below |
| CLI, API | Existing `aegis` CLI and `/platform/*` contract, extended | Already wired |

Alternatives for desktop and mobile:

| Option | For | Against |
|---|---|---|
| Tauri 2 | One renderer and one Rust core on five platforms | System webviews differ; passkeys need a native plugin; no confirmed Tauri passkey support found |
| Electron 45 | Same browser engine everywhere | Ships a browser engine; no mobile |
| Expo / React Native | Native widgets and accessibility | Second renderer to keep equal to the web one |
| SwiftUI + Kotlin | Best platform fit | Three renderers for a small team |

**Mobile spike, all three must pass on real devices:** (1) passkey approval through a native plugin; (2) VoiceOver and TalkBack complete the approval flow; (3) offline edit and conflict screen work with local SQLite. This needs a Mac with Xcode, which the cloud container does not have.

**Store rules, read 2026-12-23** (Apple guidelines last updated 16 October 2026):

- *Apple 2.5.2* bars downloading or executing code that introduces or changes features. The app bundles the whole renderer and receives only spec data. Custom functions run on the server, never on the device.
- *Residual risk:* a reviewer may still see new screens from data as changed functionality. Guideline 4.7 covers HTML5 mini apps and adds duties (index of software, content filtering, reporting). We should put the question to App Review before building the iOS app.
- *Apple 4.2.6* rejects apps made by an app-generation service unless the content's provider submits them. We ship one AEGIS app and do not export customer apps.
- *Apple 5.1.2(i)* requires disclosure of, and explicit permission for, sharing personal data with third-party AI. *Google Play* requires prominent in-app disclosure and affirmative consent, and bars downloaded executable code. One consent gate before the first model call covers both.

### D9. Offline

- Local SQLite holds specs, records and an outbox of intended changes.
- The server orders changes. A change made against an old version becomes a visible conflict that a person resolves. No silent last-write-wins.
- Approval, release and rollback need a connection.
- CRDT libraries (Automerge, Yjs) are not used in version 1: they merge automatically, and the brief asks for explicit conflicts.

### D10. Integration

MCP specification 2026-07-28 and A2A 1.0.0, both current. The existing MCP server builds and passes its tests on SDK 1.32; whether that SDK covers the 2026-07-28 revision must be checked in UWP-08. Webhooks are signed and carry an idempotency key.

## Delivery order

Each step is one or more small PRs. A step is finished when its check passes, not when its code exists.

| Step | Content | Finished when |
|---|---|---|
| 0. Blockers | Items B1–B7 below | Every item has a failing-then-passing test. **No deployment of the platform before this**, except the fixes themselves |
| 1. Contract | `SystemSpec` v1, validator, evaluator port | Same digest and same decisions in TypeScript, Python and Rust; all negative cases rejected |
| 2. First system on the web | One sentence → spec → diff → passkey → running request tracker → rollback | The checks below pass in CI |
| 3. Compliance controls | Export, deletion, consent, AI marking, SBOM | Matrix rows move to DONE with evidence |
| 4. Desktop | Tauri 2, offline, signed updates | Offline conflict test; tampered update refused |
| 5. Mobile | Spike, App Review question, then build | Three spike tests pass |
| 6. Custom functions | WASM modules | Same result on both hosts; network and file access attempts fail |

**Step 0 items**

| # | Item | Test |
|---|---|---|
| B1 | `agent` serves internal callers only; `slack-events` refuses requests when it cannot verify the signature | `sovereign-omega-v2/test/unit/edge-function-auth.test.ts` |
| B2 | `notify` refuses everyone when its secret is not configured | same file |
| B3 | An approval without a verified signature grants nothing | `sovereign-omega-v2/python/tests/test_automaton3.py` |
| B4 | No browser-side grant secret, minting or legacy verification | `sovereign-omega-v2/test/shared/access.test.ts` |
| B5 | The leaked `kernel-one` key is refused by value, under any key ID | `kernel-one/test_kernel_one.py` |
| B6 | The site states no legal conformity without evidence | `sovereign-omega-v2/test/unit/hub-compliance-claims.test.ts` |
| B7 | The bridge accepts no API key without a configured key store | `sovereign-omega-v2/python/tests/test_platform.py` |

**Checks for step 2**
1. A spec that uses an undeclared capability does not validate.
2. A changed diff, expired approval or reused approval cannot release.
3. A generated system cannot update or delete a receipt, or read another tenant.
4. A model response cannot release anything.
5. Rollback restores the previous digest and leaves its own receipt.
6. `aegis verify-receipts` checks the exported chain offline.
7. Keyboard and screen-reader paths pass for the approval flow.

## Consequences

**Gained:** one contract for all surfaces, reviewable diffs, approvals the server cannot forge, and the existing test base stays useful.

**Accepted:** version 1 builds record-keeping and workflow systems, not arbitrary apps. New component types need a client release. The evaluator exists in two languages and is held together by shared vectors.

**Not decided here:** pricing, licence for store distribution (the repo is AGPL-3.0; compatibility with app-store terms needs a lawyer), and custom-function languages.

## What would change this decision

- The WIT subset cannot express the spec → author JSON Schema instead and generate types from it.
- Fewer than two of the first three real needs fit the catalogue → bring step 6 forward.
- App Review rejects the data-driven design → iOS becomes approval and viewing only.
- The mobile spike fails any test → Expo/React Native.

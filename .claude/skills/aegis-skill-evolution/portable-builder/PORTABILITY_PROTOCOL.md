# AEGIS Ω Provider-Neutral Portability Contract v1

## Principle

`State -> Action -> Evidence -> Update -> Stronger Next Action` is **provider-neutral**.
The model, chat application, storage host, coding runtime and deployment target can change without replacing the verified evidence chain. One provider's chat output is not another provider's authority.

## Three independent planes

| Plane | Portable source | Host-specific boundary |
|---|---|---|
| Knowledge / HISTORY | `aegis.provider_neutral_intake.v1` sanitized private inventories, source IDs and hashes | Claude/ChatGPT ZIP/export layouts, OAuth, API tokens |
| Execution / CAPABILITY | `SKILL.md` plus tested local stdlib tools, declared capability requirements | tool mapping, runtime availability, credentials, user authorizations |
| Verification / KNOWLEDGE | source-bound SHA/commit, job logs, axiom checks, CI and signed receipts | provider-specific retrieval tools, exact-head identity |

**Never** promote a chat conversation, automated answer, GitHub PR body, or data export into verified knowledge just because it was hashed. A hash checks identity/integrity, not truth.

## Canonical neutral contracts

1. `aegis.provider_neutral_intake.v1` records **what data was locally indexed**, whether complete, archived SHA-256s and coarse topic counts. It contains no user message content, private filenames, bearer export URLs or plaintext secrets. Provider adapters: `claude` export manifest + local category ZIP files; `chatgpt` local ZIP; `generic`, `codex`, `other` local ZIP; `github` already reviewed metadata snapshot. Only **observed** adapters are executed; the others remain input formats, not guaranteed provider API integrations.
2. `aegis.provider_agnostic_handoff.v1` combines the neutral intake receipts and AEGIS GitHub source snapshot into one digest-bound *historical* handoff. It explicitly denies execution authority and never claims any external CI/build is green.
3. `aegis.skillpack.v2` (existing package manifest) remains the portable output. Generic `SKILL.md` and references can be read by compatible Skill hosts. The host may have different import/install requirements; an archive is not evidence of installation.

## Capability negotiation, not assumed equivalence

- Host adapter discovers available operations at runtime (read file, inspect repo, inspect CI, run local tests, manage issues, deploy, send message).
- If a named action is missing, record `UNKNOWN/UNAVAILABLE` and preserve state, never invent success or switch to privileged action.
- `read-only` is the default; credentials, network and writes are **not** implied by presence of a Skill.
- Match source identities (exact commit, workflow run, job and artifact) across host boundaries. A stale PR description cannot silently override current HEAD.
- Retain current AEGIS coordinator/Optimus/issue graph and governance approval system. Portability does not create a parallel scheduler or approval issuer.

## Example offline sequence

```bash
python3 tools/provider_intake.py --provider claude --manifest /path/to/manifest.json --archives /path/to/downloaded --out private/claude-index.json --require-complete
python3 tools/provider_intake.py --provider chatgpt --archive /path/to/chatgpt-export.zip --out private/chatgpt-index.json
python3 tools/provider_intake.py --provider github --snapshot evidence/source_snapshot.json --out private/github-index.json
python3 tools/compose_handoff.py --snapshot evidence/source_snapshot.json --intake private/claude-index.json --intake private/chatgpt-index.json --intake private/github-index.json --out private/aeGIS-handoff.json
python3 -m unittest discover -s tests -v
python3 tools/build_skillpack.py
python3 tools/validate_pack.py
```

`private/` is **not included in the distributed Skills ZIP**. No URL-fetching is done by the intake script. ZIP files and exports must be obtained with the user's account access and stored separately. Inspect current external evidence before promoting any task or proof result.

## Current intake boundary, 2026-10-24

The supplied Claude manifest references eight category archives and contains expiring authenticated download URLs. DNS for `claude.ai` was unavailable in the execution environment; archive contents are **NOT_OBSERVED**. There is no false claim that memories or conversations were imported. The local intake receipt marks missing archives as `MISSING` and preserves only the manifest SHA plus categories.

## Optional private content transfer (recognized formats only)

`tools/normalize_export_context.py` is the opt-in semantic normalizer. It recognizes common Claude `conversations.json` with `chat_messages`, ChatGPT `conversations.json` with `mapping`, and a generic `conversations` / `messages` JSON structure. Actual export layouts can change and **were not inspected** from the manifest alone. Unknown layouts report `NO_RECOGNIZED_MESSAGES`, not fake success. It produces the common `aegis.portable_context_record.v1` format (role, parent reference, hashed source IDs, timestamps and text) behind explicit `--include-private-content`. Outputs are private, permissions 0600, created without overwriting, redacted for a few common credential forms but **not guaranteed to remove all sensitive data**. Do not distribute these files publicly.

```bash
python3 tools/normalize_export_context.py --provider claude --manifest /path/to/manifest.json --archives /path/to/downloaded --out private/claude-context.jsonl --include-private-content
python3 tools/normalize_export_context.py --provider chatgpt --archive /path/to/export.zip --out private/chatgpt-context.jsonl --include-private-content
```

**These records are private historical context, not proof evidence.** Actual capability transfer still requires repo-source/replay checks and authorized connector bindings.

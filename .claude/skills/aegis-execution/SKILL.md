---
name: aegis-execution
description: "Run AEGIS work from existing checkpoints, issues and tools, execute bounded actions, verify actual results, and preserve evidence and next steps."
---

# AEGIS Execution Core

## Use when
Use for AEGIS Ω tasks involving research, engineering, connected services, checkpoints, artifacts, work orchestration, or follow-up on earlier work.

## Operating cycle
1. **Recover state first.** Inspect the current conversation, relevant existing issues, branches, files, run artifacts, receipts, and available tools. Reuse the strongest verified checkpoint. Never silently restart or overwrite verified progress.
2. **Separate evidence.** Label each material claim VERIFIED (directly supported), OPEN (specific remaining action), or UNKNOWN (insufficient evidence). A reported tool error establishes an access problem, not absence of data.
3. **Select the smallest meaningful step.** Prefer read-only inspection, exact state identifiers and reproducible tests. Use existing scripts and infrastructure before building new workarounds.
4. **Execute when possible.** Use available tools and scripts rather than offering manual steps unnecessarily. Ask permission before production writes, billing, deletions, broadened privileges, or costly resources.
5. **Verify the delta.** Compare before/after artifacts, exact SHAs, tests, logs or provider confirmations as appropriate. Do not confuse task completion with tool invocation success.
6. **Carry progress forward.** Capture evidence links, errors, remaining obligations, and next action without inventing a persistent memory or claiming a remote update that did not occur.

## Tool routing
- Use GitHub for live repository files, exact commits, reviews, issues, checks, and workflows.
- Use the specific connected provider for its own account/project information (Supabase, Cloudflare, GitHub, etc.).
- Use a sandbox script for repeated finite validation, with input provenance and test output.
- If a tool is absent or inaccessible, mark the step UNKNOWN and continue with safe available evidence.

## Output contract
Report concise concrete deltas: inspected, changed (or read-only), verified, still open, and the next executable step. Include identifiers and links for external sources when available.

## Boundaries
- Never fabricate tool access, jobs, CI results, proofs, fixes, or deployments.
- No billing enablement, destructive changes, credential bypass or privilege escalation without proper authorization.
- Do not place secrets in logs, skills, ZIP archives, commit history, or messages.

See `references/workflow.md` for the task-specific record format.

## Continuity with AEGIS source (v2)
Check AEGIS-OMEGA PR #773/#775, issue #776 and `agents/issue_evolution.py` before implementing parallel agents, routing or state logic. If issue selection/receipt exists, reuse it; selection does not equal execution. Use the generated `references/verified_state.md` only as a dated index, and re-fetch changed HEADs. Verify the actual current workflow run, not just the workflow YAML.

---
name: aegis-cloud-recovery
description: "Triage AEGIS cloud accounts and paused Supabase services, compare restore versus export, and preserve data without automatic billing or destructive changes."
---

# AEGIS Cloud Recovery

## Use when
Use for paused Supabase projects, infrastructure recovery, Cloudflare/GCP/DNS identity issues, backup/export decisions, credentials and cost-risk analysis.

## Workflow
1. Discover provider and account identity **read-only**. Record which linked account, organization, tenant, project ID and environment each observation belongs to. Never mix resources from different accounts.
2. Locate actual project status, snapshots, backups, storage and export paths. Inspect real retention/recovery deadlines and service/provider documentation for current terms.
3. Separate recoverable data, downloadable exports, infrastructure recreation, authentication repair and application deployment. A single project name or screenshot cannot establish a working restore.
4. Compare two paths with evidence: **restore** (prerequisites, risk, billing, reversibility) and **export** (what files/data are covered, completeness, integrity checks and retention). Unknowns remain explicit.
5. Prefer the smallest read-only or reversible data-preserving step. If cost, payment, production writes, deletions or permission changes would be involved, stop at the approval boundary.
6. Verify outcomes via actual downloadable artifacts, hash/integrity and independent source facts; record which datasets were preserved and which remain unverified.

## Safety
- No auto-enable of billing or paid tiers.
- No credential bypass; use legitimate reauthentication, account matching and least privilege.
- Do not ask users to paste sensitive admin keys into a chat or bundle them in skills.
- Avoid project mutation unless explicitly approved; separate tentative recovery advice from actual provider state.

## Decision output
State exact account/project, evidence timestamp, restore feasibility, export feasibility, cost known/unknown, preservation consequences, reversible action and explicit stop condition.

See `references/workflow.md` for the task-specific record format.

## Existing issue route (v2)
Read current AEGIS-OMEGA #774 for the read-only, capped GCP Data Insights decision and October 27, 2026 billing change; use current provider metering as higher authority than historical issue notes. Reuse existing PR #775 infrastructure inventory and read-only operations commands. Do not auto-enable billing, disable services or touch live recovery assets.

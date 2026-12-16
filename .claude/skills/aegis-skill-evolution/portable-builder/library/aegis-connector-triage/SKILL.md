---
name: aegis-connector-triage
description: "Diagnose AEGIS MCP connector errors and multi-account authentication mismatches using safe provider probes and explicit evidence, without bypassing access controls."
---

# AEGIS Connector Triage

## Use when
Use when MCP, OAuth, project/tenant routing, linked providers or alias/account mismatch produces misleading errors, missing resources or repeated reconnects.

## Diagnostic loop
1. Read the exact error, connector name, authorized scope, account identity, target resource and timestamp. Do not treat an empty response as proof that data is absent.
2. Inventory the smallest set of available connector read methods. Check connection/capability first, then issue a harmless fetch/list of a known authorized object.
3. Compare identities separately: signed-in user, provider organization, owner, account aliases, deployment environment, project and OAuth scopes. Distinguish similarly named accounts or domains.
4. Isolate failure layer: discovery / authentication / authorization / resource identity / API errors / rate limits / stale binding / runtime.
5. Try a reversible correction using tools only when authorized, such as selecting the correct existing connection or remapping the intended resource. Never bypass authentication or forge identity.
6. Re-run the same probe. Save response code and objective pass/fail, with redacted logs and a clear next action if still blocked.

## Reproducibility
For recurring issues, generate an evidence table or script. Store nonsecret identifiers, provider links and timestamp. Never store access tokens, private keys or passwords.

## Status language
VERIFIED = probe returned the expected authorized resource.
OPEN = a concrete attempted check failed or another approval is needed.
UNKNOWN = no access or insufficient evidence to decide.

Never claim an integration is repaired merely because a reconnect attempt was accepted.

See `references/workflow.md` for the task-specific record format.

## Existing integration route (v2)
Inspect AEGIS-OMEGA PR #775 before building a duplicate MCP launcher or changing account aliases. Its existing runtime, MCP and deployment bindings may be a candidate, not an admitted production implementation. Separately track each provider/tenant identity and reproduce the smallest read-only probe. Governance issue #776 blocks any synthetic approval grant even when its hash format looks valid.

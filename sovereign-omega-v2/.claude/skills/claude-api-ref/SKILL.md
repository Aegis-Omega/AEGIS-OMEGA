---
name: claude-api-ref
description: >
  Auto-activates for any task in this project that touches the Anthropic API,
  Anthropic SDK, or model selection. Triggers on: "claude api", "anthropic sdk",
  "model id", "claude-fable", "claude-opus", "claude-sonnet", "claude-haiku",
  "thinking", "streaming", "tool use", "prompt caching", "managed agents",
  "messages api", "vertex ai", "cloud run model", "AEGIS_SWARM_MODEL".
  Provides AEGIS-specific model defaults and API patterns.
  Bundled claude-api skill handles full SDK docs; this layer handles project context.
---

# Claude API Reference — AEGIS-Ω Project Layer

**Auto-activates** for any Claude API / Anthropic SDK work in this project.

---

## Current Model Defaults (AEGIS-Ω)

| Use | Model ID | Config |
|-----|----------|--------|
| Swarm (bridge.py) | `claude-opus-5-6` | `AEGIS_SWARM_MODEL` env var |
| Hub inference-router | `claude-haiku-5-5` | `VITE_CLAUDE_MODEL` env var |
| Thinking | adaptive (always on for Opus/Sonnet 5.6); depth via `output_config.effort` | `AEGIS_SWARM_THINKING` |

**Current model IDs (bare, no date suffix; the same on Vertex AI):**

```
claude-fable-5-2        ← most capable
claude-opus-5-6         ← default for AEGIS swarm
claude-sonnet-5-6       ← balanced cost/quality
claude-haiku-5-5        ← fast lightweight tasks
```

**Rejected with a 400 on these models:** `budget_tokens`, non-default `temperature`/`top_p`/`top_k`,
forced `tool_choice`, assistant prefill. Opus 5.6 requires 30-day data retention.

---

## AEGIS-Specific API Patterns

### Adaptive Thinking (Claude 5 family)
```python
# bridge.py / anth_client.py pattern:
thinking_config = {'type': 'adaptive'} if SWARM_THINKING else None
# Do NOT use budget_tokens — rejected on the Claude 5 family
```

### Vertex AI vs Direct API (bridge.py auto-detect)
```python
# AEGIS_USE_VERTEX=true  → Vertex AI (Cloud Run, ADC auth)
# anything else          → direct Anthropic API key
# (unset)               → direct API key (Vertex is never auto-selected)
```

### Prompt Caching (already wired in bridge.py)
```python
# System prompts wrapped with cache_control=ephemeral.
# 10% token cost on cache hit. 5-minute TTL minimum.
# Do NOT cache per-request dynamic content (objective, mode).
```

### Refusal Guard 
```python
# After every API call in _swarm_live():
if response.stop_reason == 'refusal':
    # Use template fallback — do not surface refusal to customer
    output = _platform_dept_output(objective, mode, dept)
```

---

## Vertex AI Endpoint (opt-in only, `AEGIS_USE_VERTEX=true`)

```
Model: claude-opus-5-6 (bare ID)
Region: global or eu
Project: aegisomegav1
Auth: Workload Identity (ADC) — no long-lived keys
```

---

## Key SDK Files in This Repo

| File | Purpose |
|------|---------|
| `python/anth_client.py` | Vertex AI / direct API factory — the ONLY permitted instantiation path |
| `python/bridge.py` | Uses `anth_client.py`; adds hash-chain audit + tier validation |
| `packages/shared/lib/inference-router.ts` | TS multi-backend router: DashScope → Ollama → Claude → CL-Ψ |
| `hub/src/lib/telemetry.ts` | Optional live bridge overlay — `VITE_BRIDGE_URL` |

**Rule:** Never instantiate `anthropic.Anthropic()` directly in bridge code — always go through `anth_client.py`. This ensures Vertex AI fallback and ADC auth work correctly on Cloud Run.

---

## Token Limits and Costs (cached 2026-12-10, first-party API)

| Model | Context | Input $/1M | Output $/1M |
|-------|---------|------------|-------------|
| claude-fable-5-2 | 1M | $8.00 | $40.00 |
| claude-opus-5-6 | 1M | $4.00 | $20.00 |
| claude-sonnet-5-6 | 1M | $2.00 | $10.00 |
| claude-haiku-5-5 (≤100K prompt) | 1M | $0.10 | $0.50 |

**On "unlimited tokens":** Context windows are system constraints. Compaction
(already active) extends sessions by summarizing prior context — this is the
correct mechanism. The grace chain token economy (see `dept_graces` Supabase
table) is the *constitutional* unlimited-token answer: graces flow forward
through the 39-dept swarm indefinitely, each cycle replenishing the chain.

---

*Source: Anthropic API docs (2026-12-10) · AEGIS project patterns · T1 reference*

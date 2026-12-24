"""
AEGIS-Ω Anthropic client factory — EPISTEMIC TIER: T1

Two transport tiers:
  1. Vertex AI (AnthropicVertex) — preferred on Cloud Run / GCP.
     Auth via Application Default Credentials (service account, no key needed).
     GCP-billed quotas are separate from direct-API limits and significantly higher.
     Set AEGIS_VERTEX_PROJECT (default: aegisomegav1) and
         AEGIS_VERTEX_REGION  (default: eu — EU multi-region for data residency).
     Force Vertex with AEGIS_USE_VERTEX=true; disable with AEGIS_USE_VERTEX=false.

  2. Direct Anthropic API (Anthropic) — local dev / non-GCP fallback.
     Requires ANTHROPIC_API_KEY in environment.

Prompt caching (make_cached_system):
  Wraps a system-prompt string as a cache_control=ephemeral content block.
  The Anthropic API caches it for 5 minutes; subsequent calls with the same
  text hit the cache, paying 10% of normal input-token cost and bypassing
  the input-token rate limit bucket for cached tokens.
  Net effect: ~90% reduction in input-token consumption on repeated swarm calls.
"""

from __future__ import annotations

import os
from typing import Union

_VERTEX_PROJECT = os.environ.get('AEGIS_VERTEX_PROJECT', 'aegisomegav1')
_VERTEX_REGION  = os.environ.get('AEGIS_VERTEX_REGION', 'eu')
_USE_VERTEX_ENV = os.environ.get('AEGIS_USE_VERTEX', '').lower()


def get_client():
    """
    Return the best available Anthropic client.

    Priority:
      AEGIS_USE_VERTEX=true  → Vertex AI (raises if ADC unavailable)
      (anything else)        → Direct API key (ANTHROPIC_API_KEY)

    Vertex is opt-in ONLY and is never auto-selected. On Cloud Run, Application
    Default Credentials are always present, and auto-selecting Vertex silently
    routed paid inference through Vertex AI billed to the GCP card. The default
    is now the direct API key; set AEGIS_USE_VERTEX=true to deliberately use
    Vertex.
    """
    if _USE_VERTEX_ENV == 'true':
        from anthropic import AnthropicVertex
        return AnthropicVertex(project_id=_VERTEX_PROJECT, region=_VERTEX_REGION)

    return _direct_client()


def _direct_client():
    """Return a direct Anthropic client using ANTHROPIC_API_KEY."""
    import anthropic
    api_key = os.environ.get('ANTHROPIC_API_KEY', '')
    if not api_key:
        raise RuntimeError(
            'No Anthropic client available: set ANTHROPIC_API_KEY for local dev '
            'or run on Cloud Run with ADC for Vertex AI auth.'
        )
    return anthropic.Anthropic(api_key=api_key)


REFUSAL_FALLBACK_BETA = 'server-side-fallback-2026-07-01'
# Models that accept server-side `fallbacks` (Haiku has none).
_FALLBACK_MODEL_PREFIXES = ('claude-fable-5', 'claude-mythos-5', 'claude-opus-5', 'claude-sonnet-5')


def create_message(client, **kwargs):
    """messages.create with server-side refusal fallbacks on the direct API.

    When a safety classifier declines a request (HTTP 200, stop_reason
    'refusal'), the API re-runs it on a fallback model inside the same call,
    routed by refusal category. A response only ends in 'refusal' when the
    whole chain declined, so callers keep their own refusal handling.
    Vertex AI has no server-side fallbacks, and models outside
    _FALLBACK_MODEL_PREFIXES do not take the parameter: both get a plain call.
    """
    model = str(kwargs.get('model', ''))
    if is_vertex(client) or not model.startswith(_FALLBACK_MODEL_PREFIXES):
        return client.messages.create(**kwargs)
    return client.beta.messages.create(
        betas=[REFUSAL_FALLBACK_BETA], fallbacks='default', **kwargs
    )


def is_vertex(client) -> bool:
    """True if client is an AnthropicVertex instance."""
    try:
        from anthropic import AnthropicVertex
        return isinstance(client, AnthropicVertex)
    except ImportError:
        return False


def make_cached_system(text: str, dynamic_suffix: str = '', ttl: str = '') -> list[dict]:
    """
    Wrap a system prompt for prompt caching.

    `text` becomes the cached block (cache_control=ephemeral). Put the STABLE,
    unchanging part here: the cached prefix only hits when its bytes are identical
    across calls, so anything that varies per request must NOT go in it. Mixing
    live state into the cached block makes every call a cache miss.

    `dynamic_suffix`, if given, is appended as a SEPARATE, uncached block. Put
    per-request content (live telemetry, recent context, caller system text) here
    so it does not bust the cache on the stable prefix.

    `ttl`: '' for the default 5-minute cache, or '1h' for the 1-hour cache.

    NOTE: a block only actually caches if it exceeds the model's minimum cacheable
    length — 512 tokens for Fable/Mythos, 1024 for Opus 4.8. A prefix shorter than
    that is sent normally and pays full input price. Confirm with the response's
    cache_read_input_tokens (should be > 0 on the second identical call).

    Compatible with both Anthropic and AnthropicVertex clients.
    """
    cache_control: dict = {'type': 'ephemeral'}
    if ttl:
        cache_control['ttl'] = ttl
    blocks = [{'type': 'text', 'text': text, 'cache_control': cache_control}]
    if dynamic_suffix:
        blocks.append({'type': 'text', 'text': dynamic_suffix})
    return blocks


# Convenience: pre-built client for module-level import
# (evaluated lazily to avoid startup failures in environments without ADC or API key)
_client_cache: Union[object, None] = None


def client():
    """Lazy singleton — re-used across requests in the same process."""
    global _client_cache
    if _client_cache is None:
        _client_cache = get_client()
    return _client_cache

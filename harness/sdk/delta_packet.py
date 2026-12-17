"""AEGIS delta packet v1 — evidence-bound exchange between assistants.

Claude, ChatGPT and Codex hand work to each other as compact packets, never as
free prose. A packet is a hash-chained, float-free record of what one work unit
claimed, bound to the exact repository head it was resolved against.

Rules enforced here (each one is a failure mode seen in earlier sessions):

* A claim is VERIFIED only if it carries evidence of the SAME kind, bound to the
  packet's exact head. HOSTED_CI never verifies DEPLOYMENT; COMPILATION never
  verifies MATHEMATICAL_CLOSURE. Evidence kinds are never promoted.
* AGI and the Riemann Hypothesis are reserved topics: a packet can never mark
  them VERIFIED.
* A packet resolved against a different head is STALE, never PASS.
* Conflicting positions from different assistants are surfaced as CONFLICT.
  They are never voted away.

The hash chain gives integrity and ordering. It does NOT establish who wrote a
packet: origin authentication is out of scope here and is NOT_ESTABLISHED.

Dependency-free (stdlib only). Hashed bodies are float-free and carry no
wall-clock value except the declared `resolved_at` string, which is data, not
an input to any decision other than `freshness()`.
"""
from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Iterable, Mapping, Optional, Sequence

SCHEMA = "AEGIS_DELTA_PACKET_V1"
GENESIS = "0" * 64

STATUS_RANK = {"UNKNOWN": 0, "OPEN": 1, "REPORTED": 2, "VERIFIED": 3}
EVIDENCE_KINDS = frozenset({
    "COMPILATION", "LOCAL_REPLAY", "KERNEL", "HOSTED_CI",
    "DEPLOYMENT", "MERGE", "MATHEMATICAL_CLOSURE",
})
CLAIM_KINDS = EVIDENCE_KINDS | {"OBSERVATION"}
RESERVED_TOPICS = frozenset({"AGI", "RIEMANN_HYPOTHESIS"})
ASSISTANTS = frozenset({"claude", "chatgpt", "codex", "other"})

MAX_CLAIMS = 256
MAX_TEXT = 500

_SHA256 = re.compile(r"^[0-9a-f]{64}$")
_GIT_SHA = re.compile(r"^[0-9a-f]{40}$")
_REPO = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$")
_KEY = re.compile(r"^[A-Za-z0-9_.:/-]{1,128}$")


def canon(value: Any) -> bytes:
    """Sorted keys, no whitespace, UTF-8, no Unicode normalization, float-free.

    Byte-identical to sovereign-omega-v2/python/canonical_envelope.canon
    (asserted by harness/tests/test_delta_packet.py)."""
    def check(v: Any) -> None:
        if isinstance(v, float):
            raise TypeError("float in hashed state is forbidden")
        if isinstance(v, dict):
            for k, x in v.items():
                if not isinstance(k, str):
                    raise TypeError("non-string key in hashed state")
                check(x)
        elif isinstance(v, (list, tuple)):
            for x in v:
                check(x)
    check(value)
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def sha256_hex(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def body_hash(packet: Mapping[str, Any]) -> str:
    return sha256_hex(canon({k: v for k, v in packet.items() if k != "body_hash"}))


def _parse_time(s: str) -> datetime:
    """An instant, never a wall-clock reading: a time without an explicit zone would be read in the
    host's local zone, so two hosts could disagree on whether the same packet has expired."""
    t = datetime.fromisoformat(s.replace("Z", "+00:00"))
    if t.tzinfo is None or t.utcoffset() is None:
        raise ValueError(f"time without an explicit zone: {s!r}")
    try:
        return t.astimezone(timezone.utc)
    except OverflowError as e:  # e.g. 0001-01-01T00:00:00+01:00 lies before datetime.min in UTC
        raise ValueError(f"time out of range: {s!r}") from e


def build_packet(*, seq: int, prev_hash: str, sender: Mapping[str, Any],
                 work_unit: Mapping[str, Any], head: Mapping[str, Any],
                 claims: Iterable[Mapping[str, Any]],
                 open_items: Iterable[str] = ()) -> dict:
    """Assemble a packet and seal it. Does not validate: call verify_packet."""
    packet = {
        "schema": SCHEMA,
        "seq": seq,
        "prev_hash": prev_hash,
        "sender": dict(sender),
        "work_unit": dict(work_unit),
        "head": dict(head),
        "claims": [dict(c) for c in claims],
        "open_items": list(open_items),
    }
    packet["body_hash"] = body_hash(packet)
    return packet


@dataclass(frozen=True)
class Verification:
    ok: bool
    reasons: tuple[str, ...]

    def as_dict(self) -> dict:
        return {"ok": self.ok, "reasons": list(self.reasons)}


def _is_text(v: Any, limit: int = MAX_TEXT) -> bool:
    return isinstance(v, str) and 0 < len(v) <= limit


def verify_packet(packet: Any) -> Verification:
    """Structural and evidential validation of one packet. Pure."""
    r: list[str] = []
    if not isinstance(packet, dict):
        return Verification(False, ("NOT_AN_OBJECT",))
    if packet.get("schema") != SCHEMA:
        r.append("BAD_SCHEMA")
    try:
        canon(packet)
    except TypeError:
        return Verification(False, tuple(r) + ("NON_CANONICAL",))
    seq = packet.get("seq")
    if not (isinstance(seq, int) and not isinstance(seq, bool) and seq >= 0):
        r.append("BAD_SEQ")
    if not (isinstance(packet.get("prev_hash"), str) and _SHA256.match(packet["prev_hash"])):
        r.append("BAD_PREV_HASH")

    sender = packet.get("sender")
    if not (isinstance(sender, dict) and isinstance(sender.get("assistant"), str) and sender["assistant"] in ASSISTANTS and _is_text(sender.get("session"), 200)):
        r.append("BAD_SENDER")
    wu = packet.get("work_unit")
    if not (isinstance(wu, dict) and _is_text(wu.get("id"), 128) and _is_text(wu.get("summary"))):
        r.append("BAD_WORK_UNIT")

    head = packet.get("head")
    head_sha = None
    if not (isinstance(head, dict) and isinstance(head.get("repo"), str) and _REPO.match(head["repo"])
            and _is_text(head.get("ref"), 200)
            and isinstance(head.get("sha"), str) and _GIT_SHA.match(head["sha"])):
        r.append("BAD_HEAD")
    else:
        head_sha = head["sha"]
        try:
            _parse_time(head["resolved_at"])
            if "valid_until" in head:
                _parse_time(head["valid_until"])
        except (KeyError, ValueError, TypeError, AttributeError):
            r.append("BAD_HEAD_TIME")

    items = packet.get("open_items")
    if not (isinstance(items, list) and all(_is_text(i) for i in items)):
        r.append("BAD_OPEN_ITEMS")

    claims = packet.get("claims")
    if not (isinstance(claims, list) and len(claims) <= MAX_CLAIMS):
        r.append("BAD_CLAIMS")
        claims = []
    seen: set[str] = set()
    for c in claims:
        if not isinstance(c, dict):
            r.append("BAD_CLAIM")
            continue
        key = c.get("claim_key")
        if not (isinstance(key, str) and _KEY.match(key)):
            r.append("BAD_CLAIM_KEY")
            continue
        if key in seen:
            r.append(f"DUPLICATE_CLAIM:{key}")
        seen.add(key)
        # Untrusted input: a list or dict here must give a reason, not a TypeError.
        if not (isinstance(c.get("kind"), str) and c["kind"] in CLAIM_KINDS):
            r.append(f"BAD_CLAIM_KIND:{key}")
        if not (isinstance(c.get("status"), str) and c["status"] in STATUS_RANK):
            r.append(f"BAD_STATUS:{key}")
            continue
        if not (c.get("value") is None or isinstance(c["value"], (str, int, bool))):
            r.append(f"BAD_VALUE:{key}")
        if c["status"] == "VERIFIED":
            if isinstance(c.get("topic"), str) and c["topic"] in RESERVED_TOPICS:
                r.append(f"RESERVED_TOPIC_CANNOT_BE_VERIFIED:{key}")
            if c.get("kind") == "OBSERVATION":
                r.append(f"OBSERVATION_CANNOT_BE_VERIFIED:{key}")
            elif not isinstance(c.get("evidence", []), list):
                r.append(f"BAD_EVIDENCE:{key}")
            elif not any(_evidence_binds(e, c.get("kind"), head_sha) for e in c.get("evidence") or []):
                r.append(f"VERIFIED_WITHOUT_MATCHING_EVIDENCE:{key}")

    bh = packet.get("body_hash")
    if not (isinstance(bh, str) and _SHA256.match(bh)):
        r.append("BAD_BODY_HASH")
    elif bh != body_hash(packet):
        r.append("BODY_HASH_MISMATCH")
    return Verification(not r, tuple(r))


def _evidence_binds(e: Any, kind: Any, head_sha: Optional[str]) -> bool:
    return (isinstance(e, dict) and e.get("kind") == kind and head_sha is not None
            and e.get("head_sha") == head_sha
            and isinstance(e.get("artifact_sha256"), str) and bool(_SHA256.match(e["artifact_sha256"])))


def verify_chain(packets: Sequence[Any], anchor: str = GENESIS) -> Verification:
    """Each packet valid, seq contiguous, prev_hash links to the previous body_hash."""
    reasons: list[str] = []
    prev = anchor
    expect: Optional[int] = None
    for i, p in enumerate(packets):
        v = verify_packet(p)
        reasons += [f"[{i}]{x}" for x in v.reasons]
        if not isinstance(p, dict):
            continue
        if p.get("prev_hash") != prev:
            reasons.append(f"[{i}]CHAIN_BROKEN")
        if expect is not None and p.get("seq") != expect:
            reasons.append(f"[{i}]SEQ_GAP")
        prev = p.get("body_hash", "")
        expect = p["seq"] + 1 if isinstance(p.get("seq"), int) else None
    return Verification(not reasons, tuple(reasons))


def freshness(packet: Mapping[str, Any], live_sha: str, *, is_ancestor: Optional[bool] = None,
              now: Optional[str] = None) -> str:
    """FRESH | STALE_SUPERSEDED | STALE_DIVERGENT | STALE_UNKNOWN | EXPIRED.

    `is_ancestor`: whether the packet's head is an ancestor of `live_sha`, as
    resolved by the caller (git merge-base). None means the caller could not tell."""
    head = packet["head"]
    if now and "valid_until" in head and _parse_time(now) > _parse_time(head["valid_until"]):
        return "EXPIRED"
    if head["sha"] == live_sha:
        return "FRESH"
    if is_ancestor is True:
        return "STALE_SUPERSEDED"
    if is_ancestor is False:
        return "STALE_DIVERGENT"
    return "STALE_UNKNOWN"


def _merge_positions(pos: list[dict]) -> dict:
    live = [x for x in pos if x["status"] != "UNKNOWN"]
    values = {json.dumps([x["kind"], x["value"]], sort_keys=True) for x in live}
    if len(values) > 1:
        return {"status": "CONFLICT", "value": None, "positions": pos}
    top = max(pos, key=lambda x: STATUS_RANK[x["status"]])
    return {"status": top["status"], "value": top["value"], "kind": top["kind"],
            "confirmations": len({x["assistant"] for x in live}),
            "heads": sorted({x["head"] for x in live})}


def reconcile(packets: Sequence[Any]) -> dict:
    """Merge claims across packets. Only valid packets contribute.

    Per claim_key: if non-UNKNOWN positions disagree on `value` or on evidence
    `kind` the result is CONFLICT and every position is listed (one kind of
    evidence never counts as a confirmation of another). Otherwise the highest status wins and
    `confirmations` counts distinct assistants that hold the same position.
    Positions about different heads never confirm each other. A head is the
    pair repo@sha, so a fork sharing a commit is a separate head. When a key
    spans several heads the result is SPLIT_BY_HEAD with one merge per head."""
    rejected: list[dict] = []
    positions: dict[str, list[dict]] = {}
    for i, p in enumerate(packets):
        v = verify_packet(p)
        if not v.ok:
            rejected.append({"index": i, "reasons": list(v.reasons)})
            continue
        for c in p["claims"]:
            positions.setdefault(c["claim_key"], []).append({
                "assistant": p["sender"]["assistant"], "seq": p["seq"], "head": p["head"]["repo"] + "@" + p["head"]["sha"],
                "status": c["status"], "kind": c["kind"], "value": c.get("value"),
            })
    claims: dict[str, dict] = {}
    for key, pos in sorted(positions.items()):
        heads = sorted({x["head"] for x in pos})
        if len(heads) > 1:
            claims[key] = {"status": "SPLIT_BY_HEAD", "value": None,
                           "by_head": {h: _merge_positions([x for x in pos if x["head"] == h])
                                       for h in heads}}
        else:
            claims[key] = _merge_positions(pos)
    return {"schema": "AEGIS_DELTA_RECONCILIATION_V1", "claims": claims, "rejected": rejected}

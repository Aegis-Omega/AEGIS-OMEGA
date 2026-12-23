from __future__ import annotations

import copy
import importlib.util
from pathlib import Path

import pytest

from harness.sdk import delta_packet as dp

HEAD = "a" * 40
OTHER = "b" * 40
ART = "c" * 64
REPO = "Aegis-Omega/AEGIS-OMEGA"


def _head(sha=HEAD):
    return {"repo": "Aegis-Omega/AEGIS-OMEGA", "ref": "refs/pull/1/head", "sha": sha,
            "resolved_at": "2026-11-24T00:00:00Z", "valid_until": "2026-11-25T00:00:00Z"}


def _claim(key="ci", kind="HOSTED_CI", status="VERIFIED", value="green", evidence=None, **extra):
    c = {"claim_key": key, "kind": kind, "status": status, "value": value}
    if evidence is None and status == "VERIFIED":
        evidence = [{"kind": kind, "head_sha": HEAD, "artifact_sha256": ART}]
    if evidence is not None:
        c["evidence"] = evidence
    c.update(extra)
    return c


def _packet(claims=None, seq=0, prev=dp.GENESIS, assistant="claude", head=None):
    return dp.build_packet(
        seq=seq, prev_hash=prev,
        sender={"assistant": assistant, "session": "s-1"},
        work_unit={"id": "wu-1", "summary": "unit"},
        head=head or _head(),
        claims=claims if claims is not None else [_claim()],
    )


def test_valid_packet_verifies():
    assert dp.verify_packet(_packet()).ok


def test_canon_matches_canonical_envelope_byte_for_byte():
    path = Path(__file__).resolve().parents[2] / "sovereign-omega-v2" / "python" / "canonical_envelope.py"
    spec = importlib.util.spec_from_file_location("canonical_envelope", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    sample = {"b": [1, "é", {"z": None, "a": True}], "a": "x́"}
    assert dp.canon(sample) == mod.canon(sample)


def test_float_is_rejected():
    p = _packet()
    p["claims"][0]["value"] = 0.5
    assert "NON_CANONICAL" in dp.verify_packet(p).reasons


def test_tamper_is_detected():
    p = _packet()
    p["claims"][0]["value"] = "red"
    assert "BODY_HASH_MISMATCH" in dp.verify_packet(p).reasons


def test_verified_needs_evidence_of_the_same_kind():
    ev = [{"kind": "HOSTED_CI", "head_sha": HEAD, "artifact_sha256": ART}]
    p = _packet([_claim(kind="DEPLOYMENT", evidence=ev)])
    assert "VERIFIED_WITHOUT_MATCHING_EVIDENCE:ci" in dp.verify_packet(p).reasons


def test_verified_needs_evidence_bound_to_packet_head():
    ev = [{"kind": "HOSTED_CI", "head_sha": OTHER, "artifact_sha256": ART}]
    p = _packet([_claim(evidence=ev)])
    assert not dp.verify_packet(p).ok


def test_observation_can_never_be_verified():
    p = _packet([_claim(kind="OBSERVATION", evidence=[])])
    assert "OBSERVATION_CANNOT_BE_VERIFIED:ci" in dp.verify_packet(p).reasons


@pytest.mark.parametrize("topic", ["AGI", "RIEMANN_HYPOTHESIS"])
def test_reserved_topics_cannot_be_verified(topic):
    p = _packet([_claim(kind="MATHEMATICAL_CLOSURE", topic=topic)])
    assert f"RESERVED_TOPIC_CANNOT_BE_VERIFIED:ci" in dp.verify_packet(p).reasons


def test_reserved_topic_may_be_open():
    p = _packet([_claim(kind="MATHEMATICAL_CLOSURE", status="OPEN", value="open", topic="RIEMANN_HYPOTHESIS")])
    assert dp.verify_packet(p).ok


def test_duplicate_claim_key_rejected():
    p = _packet([_claim(), _claim()])
    assert "DUPLICATE_CLAIM:ci" in dp.verify_packet(p).reasons


def test_chain_links_and_detects_break_and_gap():
    a = _packet()
    b = _packet(seq=1, prev=a["body_hash"])
    assert dp.verify_chain([a, b]).ok
    bad = _packet(seq=1, prev=dp.GENESIS)
    assert any("CHAIN_BROKEN" in r for r in dp.verify_chain([a, bad]).reasons)
    gap = _packet(seq=5, prev=a["body_hash"])
    assert any("SEQ_GAP" in r for r in dp.verify_chain([a, gap]).reasons)


def test_freshness_stale_is_never_fresh():
    p = _packet()
    assert dp.freshness(p, HEAD) == "FRESH"
    assert dp.freshness(p, OTHER, is_ancestor=True) == "STALE_SUPERSEDED"
    assert dp.freshness(p, OTHER, is_ancestor=False) == "STALE_DIVERGENT"
    assert dp.freshness(p, OTHER) == "STALE_UNKNOWN"
    assert dp.freshness(p, HEAD, now="2026-12-01T00:00:00Z") == "EXPIRED"


def test_reconcile_surfaces_conflict_instead_of_voting():
    a = _packet([_claim(key="rh", kind="OBSERVATION", status="REPORTED", value="open")], assistant="claude")
    b = _packet([_claim(key="rh", kind="OBSERVATION", status="REPORTED", value="closed")], assistant="chatgpt")
    c = _packet([_claim(key="rh", kind="OBSERVATION", status="REPORTED", value="closed")], assistant="codex")
    out = dp.reconcile([a, b, c])
    assert out["claims"]["rh"]["status"] == "CONFLICT"
    assert len(out["claims"]["rh"]["positions"]) == 3


def test_reconcile_counts_independent_confirmations_and_rejects_invalid():
    a = _packet(assistant="claude")
    b = _packet(assistant="codex")
    bad = copy.deepcopy(_packet(assistant="chatgpt"))
    bad["claims"][0]["value"] = "tampered"
    out = dp.reconcile([a, b, bad])
    assert out["claims"]["ci"]["status"] == "VERIFIED"
    assert out["claims"]["ci"]["confirmations"] == 2
    assert out["rejected"][0]["index"] == 2


def test_unknown_does_not_create_conflict():
    a = _packet([_claim(key="x", kind="OBSERVATION", status="REPORTED", value="1")], assistant="claude")
    b = _packet([_claim(key="x", kind="OBSERVATION", status="UNKNOWN", value=None)], assistant="codex")
    assert dp.reconcile([a, b])["claims"]["x"]["status"] == "REPORTED"


@pytest.mark.parametrize("path,bad", [(("sender", "assistant"), []), (("claims", 0, "kind"), ["HOSTED_CI"]),
                                      (("claims", 0, "status"), {"x": 1}), (("claims", 0, "topic"), [])])
def test_non_string_fields_give_reasons_not_type_errors(path, bad):
    p = copy.deepcopy(_packet())
    target = p
    for k in path[:-1]:
        target = target[k]
    target[path[-1]] = bad
    v = dp.verify_packet(p)
    assert not v.ok and v.reasons


def test_reconcile_does_not_count_another_evidence_kind_as_confirmation():
    a = _packet([_claim(key="build", kind="COMPILATION")], assistant="claude")
    b = _packet([_claim(key="build", kind="DEPLOYMENT")], assistant="codex")
    for order in ([a, b], [b, a]):
        out = dp.reconcile(order)
        assert out["claims"]["build"]["status"] == "CONFLICT"


def test_non_list_evidence_is_rejected_not_raised():
    r = dp.verify_packet(_packet(claims=[_claim(evidence=1)]))
    assert not r.ok and "BAD_EVIDENCE:ci" in r.reasons


def test_claims_about_different_heads_never_confirm_each_other():
    a = _packet(assistant="claude")
    b = _packet([_claim(status="OPEN", value="green")], assistant="codex", head=_head(OTHER))
    out = dp.reconcile([a, b])["claims"]["ci"]
    assert out["status"] == "SPLIT_BY_HEAD"
    assert out["by_head"][REPO + "@" + HEAD]["status"] == "VERIFIED"
    assert out["by_head"][REPO + "@" + HEAD]["confirmations"] == 1
    assert out["by_head"][REPO + "@" + OTHER]["status"] == "OPEN"


def test_same_sha_in_another_repo_is_another_head():
    a = _packet(assistant="claude")
    fork = dict(_head(), repo="someone/AEGIS-OMEGA")
    b = _packet([_claim(status="OPEN", value="green")], assistant="codex", head=fork)
    out = dp.reconcile([a, b])["claims"]["ci"]
    assert out["status"] == "SPLIT_BY_HEAD"
    assert out["by_head"][REPO + "@" + HEAD]["status"] == "VERIFIED"
    assert out["by_head"]["someone/AEGIS-OMEGA@" + HEAD]["status"] == "OPEN"


@pytest.mark.parametrize("field", ["resolved_at", "valid_until"])
def test_time_without_explicit_zone_is_rejected(field):
    """A zone-less time is read in the host's zone: two hosts could disagree on expiry."""
    head = _head()
    head[field] = "2026-11-25T00:00:00"
    v = dp.verify_packet(_packet(head=head))
    assert not v.ok and "BAD_HEAD_TIME" in v.reasons


@pytest.mark.parametrize("field", ["resolved_at", "valid_until"])
@pytest.mark.parametrize("value", ["0001-01-01T00:00:00+01:00", "9999-12-31T23:59:59-01:00"])
def test_time_outside_the_utc_range_is_rejected_not_raised(field, value):
    """An untrusted packet must get a structured refusal, never an exception from UTC conversion."""
    head = _head()
    head[field] = value
    v = dp.verify_packet(_packet(head=head))
    assert not v.ok and "BAD_HEAD_TIME" in v.reasons


def test_expiry_does_not_depend_on_the_host_zone(monkeypatch):
    import time
    p = _packet()
    seen = set()
    for tz in ("UTC", "America/Los_Angeles", "Asia/Tokyo"):
        monkeypatch.setenv("TZ", tz)
        time.tzset()
        seen.add(dp.freshness(p, HEAD, now="2026-11-25T04:00:00Z"))
    monkeypatch.delenv("TZ")
    time.tzset()
    assert seen == {"EXPIRED"}
    with pytest.raises(ValueError):
        dp.freshness(p, HEAD, now="2026-11-25T04:00:00")

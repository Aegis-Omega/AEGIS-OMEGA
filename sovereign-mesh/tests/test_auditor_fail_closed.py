from __future__ import annotations

import hashlib
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from nodes.auditor.evaluator import GenesisVerifier, PlaywrightMCP, Verdict, VerdictEmitter  # noqa: E402

GOOD = "def add(a, b):\n    return a + b\n"


def _sha(s: str) -> str:
    return hashlib.sha256(s.encode()).hexdigest()


def test_artifact_must_declare_matching_full_digest():
    v = GenesisVerifier()
    assert v.verify_artifact(GOOD, _sha(GOOD)) == (True, "ARTIFACT_DIGEST_VERIFIED")
    assert v.verify_artifact(GOOD, None)[1] == "ARTIFACT_DIGEST_MISSING_OR_MALFORMED"
    assert v.verify_artifact(GOOD, _sha(GOOD)[:8])[1] == "ARTIFACT_DIGEST_MISSING_OR_MALFORMED"
    assert v.verify_artifact(GOOD + " ", _sha(GOOD))[1] == "ARTIFACT_DIGEST_MISMATCH"


def test_old_behavior_regression_any_long_content_used_to_pass():
    assert GenesisVerifier().verify_artifact("anything at all, long enough", "deadbeef")[0] is False


def test_placeholder_code_is_rejected_even_with_correct_digest():
    stub = "pub fn run() {\n    // TODO: Implement according to sprint contract\n}\n"
    ok, why = GenesisVerifier().verify_artifact(stub, _sha(stub))
    assert not ok and why.startswith("PLACEHOLDER_CONTENT")


def test_sprint_result_needs_full_seal():
    v = GenesisVerifier()
    data = {"a": 1}
    import json
    full = hashlib.sha256(json.dumps(data, sort_keys=True).encode()).hexdigest()
    assert v.verify_sprint_result(data, full)
    assert not v.verify_sprint_result(data, full[:8])


def test_playwright_never_fabricates_results():
    r = PlaywrightMCP().run_tests([{"content": GOOD}] * 5)
    assert r["executed"] is False and r["tests_run"] == 0 and r["coverage"] == 0.0


def test_no_executed_tests_can_never_pass():
    results = PlaywrightMCP().run_tests([{"content": GOOD}])
    verdict, _ = VerdictEmitter().determine_verdict(
        genesis_verified=True, nla_findings=[], playwright_results=results,
        alignment_scores={"x": True}, score=1.0)
    assert verdict is Verdict.FAIL

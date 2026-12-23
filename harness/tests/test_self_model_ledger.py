from __future__ import annotations

import copy

import pytest

from harness.sdk.self_model_ledger import SelfModelLedger, verify_ledger


def _ledger():
    L = SelfModelLedger()
    L.prediction_error("t1", 9000, 6000)      # error 3000
    L.prediction_error("t2", 5000, 5000)      # error 0
    L.calibration("t1", 9000, True)           # brier 1_000_000
    L.calibration("t2", 9000, False)          # brier 81_000_000
    L.model_class_error("t1", "opus", "opus")
    L.model_class_error("t2", "opus", "fable")
    L.claim_status_delta("t1", "VERIFIED", "REPORTED")   # +1
    L.claim_status_delta("t2", "REPORTED", "REPORTED")   # 0
    return L


def test_chain_verifies_and_summary_is_exact_integers():
    L = _ledger()
    ok, why = verify_ledger(L.entries)
    assert ok, why
    s = L.summary()
    assert s["authority"] == "NONE"
    assert s["mean_prediction_error_bp"] == 1500
    assert s["mean_brier_bp2"] == 41_000_000
    assert s["model_class_error_rate_bp"] == 5000
    assert s["overclaim_rate_bp"] == 5000
    assert s["max_overclaim_delta"] == 1
    assert all(isinstance(v, int) for k, v in s.items() if k.endswith(("_bp", "_bp2", "delta")))


def test_ece_of_overconfident_system():
    L = SelfModelLedger()
    for held in (True, False, False, False):   # 90% confident, 25% right
        L.calibration("x", 9000, held)
    assert L.summary()["expected_calibration_error_bp"] == 6500


def test_floats_and_out_of_range_are_rejected():
    L = SelfModelLedger()
    for bad in (0.5, -1, 10_001, True):
        with pytest.raises(ValueError):
            L.prediction_error("t", bad, 0)
    with pytest.raises(ValueError):
        L.claim_status_delta("t", "PROVEN", "OPEN")


def test_calibration_is_never_authority_or_effect_evidence():
    L = _ledger()
    with pytest.raises(PermissionError):
        L.as_effect_evidence()
    forged = copy.deepcopy(L.entries)
    forged[0]["admissible_as_effect_evidence"] = True
    ok, why = verify_ledger(forged)
    assert not ok and any("SELF_PREDICTION_ADMITTED" in r for r in why)
    forged = copy.deepcopy(L.entries)
    forged[1]["authority"] = "ADMIT"
    assert any("CALIBRATION_CLAIMS_AUTHORITY" in r for r in verify_ledger(forged)[1])


def test_tamper_breaks_hash():
    L = _ledger()
    forged = copy.deepcopy(L.entries)
    forged[2]["data"]["held"] = False
    assert any("ENTRY_HASH_MISMATCH" in r for r in verify_ledger(forged)[1])

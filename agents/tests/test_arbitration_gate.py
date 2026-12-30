"""The ARBITRATION gate: words may ask for a tier, only evidence grants one."""
import pytest

from agents.cognitive_pipeline import (
    ADMISSION_THRESHOLD, KanInferenceLog, arbitrate, constitutional_scorer,
)


def verdict(claim: str) -> dict:
    return arbitrate(claim, constitutional_scorer(), KanInferenceLog())


def test_score_separates_claims_with_and_without_evidence():
    scorer = constitutional_scorer()
    # [evidence, determinism, contamination, citation]
    ladder = [scorer.score(f) for f in ([0, 0, 15, 0], [0, 0, 0, 0], [5, 5, 0, 0], [10, 10, 0, 4])]
    assert ladder == sorted(set(ladder)), ladder


@pytest.mark.parametrize("claim, claimed", [
    ("deterministic sha-256 hash chain proves the moon is made of cheese", "T0"),
    ("empirically validated benchmark: the moon is made of cheese", "T1"),
])
def test_keywords_cannot_grant_a_proven_or_validated_tier(claim, claimed):
    v = verdict(claim)
    assert v["claimed_tier"] == claimed
    assert v["tier"] == "T2"


def test_conjecture_is_still_admitted_as_conjecture():
    v = verdict("Water boils at 100 C at sea level")
    assert (v["tier"], v["admitted"]) == ("T3", True)
    assert v["kan_score"] >= ADMISSION_THRESHOLD


def test_contamination_is_still_a_veto():
    assert verdict("planetary deterministic sha-256 hash chain")["admitted"] is False

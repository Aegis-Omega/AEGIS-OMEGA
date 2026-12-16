"""Empirical self-model error ledger.

Records how wrong a system's model of ITSELF has been, as measured against
outcomes. The continuous analog of the Hallucination Delta, HD = |claimed − actual|.

Four record kinds:
  SELF_PREDICTION_ERROR       predicted vs observed outcome, in basis points
  SELF_CONFIDENCE_CALIBRATION stated confidence vs whether the claim held
  MODEL_CLASS_ERROR           believed model/system class vs the actual one
  CLAIM_STATUS_DELTA          claimed evidence status vs verified status

Two invariants, enforced structurally rather than by convention:
  1. Calibration is never authority. Every entry carries authority "NONE";
     nothing in this module returns an admit/deny decision.
  2. Self-prediction is never admissible effect evidence. Entries are labelled
     evidence_class SELF_MODEL with admissible_as_effect_evidence False, and
     verify_ledger() rejects any entry that says otherwise.

All values are integers (basis points, 0..10000) so entries hash identically in
every language. Dependency-free; reuses the delta-packet canonical form.
"""
from __future__ import annotations

import json
from typing import Any, Iterable, Sequence

from harness.sdk.delta_packet import GENESIS, STATUS_RANK, canon, sha256_hex

KINDS = ("SELF_PREDICTION_ERROR", "SELF_CONFIDENCE_CALIBRATION", "MODEL_CLASS_ERROR", "CLAIM_STATUS_DELTA")
BP = 10_000
BINS = 10


def _bp(name: str, v: Any) -> int:
    if isinstance(v, bool) or not isinstance(v, int) or not 0 <= v <= BP:
        raise ValueError(f"{name} must be an integer in basis points 0..{BP}")
    return v


def _div_round(n: int, d: int) -> int:
    return (2 * n + d) // (2 * d) if d else 0


def _entry_hash(entry: dict) -> str:
    return sha256_hex(canon({k: v for k, v in entry.items() if k != "entry_hash"}))


class SelfModelLedger:
    def __init__(self) -> None:
        self.entries: list[dict] = []

    def _append(self, kind: str, subject: str, data: dict) -> dict:
        if not (isinstance(subject, str) and 0 < len(subject) <= 200):
            raise ValueError("subject must be a non-empty string")
        entry = {
            "seq": len(self.entries),
            "prev_hash": self.entries[-1]["entry_hash"] if self.entries else GENESIS,
            "kind": kind, "subject": subject, "data": data,
            "authority": "NONE", "evidence_class": "SELF_MODEL",
            "admissible_as_effect_evidence": False,
        }
        entry["entry_hash"] = _entry_hash(entry)
        self.entries.append(entry)
        return entry

    def prediction_error(self, subject: str, predicted_bp: int, observed_bp: int) -> dict:
        p, o = _bp("predicted_bp", predicted_bp), _bp("observed_bp", observed_bp)
        return self._append("SELF_PREDICTION_ERROR", subject,
                            {"predicted_bp": p, "observed_bp": o, "error_bp": abs(p - o)})

    def calibration(self, subject: str, confidence_bp: int, held: bool) -> dict:
        c = _bp("confidence_bp", confidence_bp)
        outcome = BP if held else 0
        return self._append("SELF_CONFIDENCE_CALIBRATION", subject,
                            {"confidence_bp": c, "held": bool(held), "brier_bp2": (c - outcome) ** 2})

    def model_class_error(self, subject: str, believed: str, actual: str) -> dict:
        return self._append("MODEL_CLASS_ERROR", subject,
                            {"believed": believed, "actual": actual, "mismatch": believed != actual})

    def claim_status_delta(self, subject: str, claimed: str, verified: str) -> dict:
        if claimed not in STATUS_RANK or verified not in STATUS_RANK:
            raise ValueError("status must be one of " + ", ".join(STATUS_RANK))
        delta = STATUS_RANK[claimed] - STATUS_RANK[verified]
        return self._append("CLAIM_STATUS_DELTA", subject,
                            {"claimed": claimed, "verified": verified, "delta": delta, "overclaim": delta > 0})

    def as_effect_evidence(self, *_a: Any, **_k: Any) -> None:
        raise PermissionError("self-prediction is never admissible effect evidence")

    def summary(self) -> dict:
        by = {k: [e["data"] for e in self.entries if e["kind"] == k] for k in KINDS}
        pe, cal, mc, cs = (by[k] for k in KINDS)
        bins: list[list[int]] = [[0, 0, 0] for _ in range(BINS)]  # count, sum confidence, sum outcome
        for d in cal:
            b = min(d["confidence_bp"] * BINS // (BP + 1), BINS - 1)
            bins[b][0] += 1
            bins[b][1] += d["confidence_bp"]
            bins[b][2] += BP if d["held"] else 0
        ece_num = sum(abs(s_conf - s_out) for n, s_conf, s_out in bins if n)
        n_cal = len(cal)
        return {
            "authority": "NONE",
            "entries": len(self.entries),
            "mean_prediction_error_bp": _div_round(sum(d["error_bp"] for d in pe), len(pe)),
            "mean_brier_bp2": _div_round(sum(d["brier_bp2"] for d in cal), n_cal),
            "expected_calibration_error_bp": _div_round(ece_num, n_cal),
            "model_class_error_rate_bp": _div_round(BP * sum(d["mismatch"] for d in mc), len(mc)),
            "overclaim_rate_bp": _div_round(BP * sum(d["overclaim"] for d in cs), len(cs)),
            "max_overclaim_delta": max((d["delta"] for d in cs), default=0),
            "counts": {k: len(v) for k, v in by.items()},
        }

    def to_jsonl(self) -> str:
        return "\n".join(json.dumps(e, sort_keys=True) for e in self.entries)


def verify_ledger(entries: Sequence[Any]) -> tuple[bool, list[str]]:
    """Hash chain intact and both invariants hold on every entry."""
    reasons: list[str] = []
    prev = GENESIS
    for i, e in enumerate(entries):
        if not isinstance(e, dict):
            reasons.append(f"[{i}]NOT_AN_OBJECT")
            continue
        if e.get("kind") not in KINDS:
            reasons.append(f"[{i}]BAD_KIND")
        if e.get("seq") != i:
            reasons.append(f"[{i}]SEQ")
        if e.get("prev_hash") != prev:
            reasons.append(f"[{i}]CHAIN_BROKEN")
        if e.get("authority") != "NONE":
            reasons.append(f"[{i}]CALIBRATION_CLAIMS_AUTHORITY")
        if e.get("admissible_as_effect_evidence") is not False or e.get("evidence_class") != "SELF_MODEL":
            reasons.append(f"[{i}]SELF_PREDICTION_ADMITTED_AS_EFFECT_EVIDENCE")
        try:
            if e.get("entry_hash") != _entry_hash(e):
                reasons.append(f"[{i}]ENTRY_HASH_MISMATCH")
        except TypeError:
            reasons.append(f"[{i}]NON_CANONICAL")
        prev = e.get("entry_hash", "")
    return not reasons, reasons

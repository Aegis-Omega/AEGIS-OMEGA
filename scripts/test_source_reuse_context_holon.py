"""Offline TAR-12 caller regression; real main() and exact #773 evaluator.

The task/tenant/timestamps and remote board responses are synthetic fixtures.
The three retained #766 Git blob pins are the independently read-back values.
"""
import contextlib
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import agent_context as ctx

PINS = {
    "gh:766:scripts/research_intelligence.py": "137b3f9268bb41bc4af09a81729711adaa3424e3",
    "gh:766:scripts/research_collector.py": "0e5841a7cb04ba827fa57cb3df2bbb5941cb8ec8",
    "gh:766:scripts/research_attestation.py": "b4e4548816e7da69c4ba8a5a1e6aeff59078f2d2",
}
SURFACES = ["github-pr766-tree", "github-main-tree", "github-pr773-tree", "github-pr795-tree"]
NOW = 1796695200  # 2026-12-08T02:00:00Z, fixed offline clock.
STAMP = "2026-12-08T00:00:00Z"
HEAD = "85ba426baf18f5f0a5803cbb0a1a60bb587281fc"
BLOCK = "HOLD_SOURCE_REUSE_PREFLIGHT"


def fixture():
    return {"task_id": "UWP13-765-prior-art", "source_head": HEAD,
            "tenant": "aegis-synthetic", "intent": "USE_EXISTING", "as_of": STAMP,
            "max_age_hours": 24, "required_surfaces": list(SURFACES),
            "surfaces": [{"name": name, "state": "SEARCHED_COMPLETE", "observed_at": STAMP}
                         for name in SURFACES],
            "assets": [{"asset_id": key, "surface": SURFACES[0], "revision": sha,
                        "evidence": "CONTENT_READ", "disposition": "REUSE",
                        "reason": "Retained exact-head research source; candidate reuse only",
                        "access": "PUBLIC", "tenant": "aegis-synthetic"}
                       for key, sha in PINS.items()]}


def run_caller(module, argv, *, now=NOW, head=HEAD, pr_source="github",
               issue_source="github", labels=(), query_issue=765, policy_ok=True,
               main_ok=True, extra_issues=()):
    """Replace external IO, not main(), the new gate, or evaluator."""
    pr = {"n": 773, "s": head, "t": "dendritic information mesh", "h": "mesh",
          "b": "main", "closing_issue_ids": []}
    issue = {"n": query_issue, "t": "research intelligence", "labels": list(labels)}
    out, err = io.StringIO(), io.StringIO()
    with contextlib.ExitStack() as stack:
        for key, value in {
            "verify_main_freshness": {"state": "FRESH", "sha": "a" * 40}
                                     if main_ok else {"state": "FETCH_FAILED", "sha": None},
            "sh": "", "open_prs": ([pr], pr_source),
            "open_issue_board": ([issue, *extra_issues], issue_source),
            "read_optimus_policy": {"state": "VERIFIED_SOURCE",
                                    "observed_sha256": module.OPTIMUS_POLICY_SHA256}
                                   if policy_ok else {"state": "SOURCE_UNAVAILABLE"},
            "billing_locked": False, "existing_code": [],
        }.items():
            stack.enter_context(patch.object(module, key, return_value=value))
        stack.enter_context(patch.object(module.time, "time", return_value=now))
        stack.enter_context(patch.object(sys, "argv", ["agent_context.py", *argv]))
        stack.enter_context(patch.object(module.subprocess, "run", side_effect=AssertionError("network/process forbidden")))
        stack.enter_context(contextlib.redirect_stdout(out))
        stack.enter_context(contextlib.redirect_stderr(err))
        rc = 0
        try:
            module.main()
        except SystemExit as exc:
            rc = exc.code
    return rc, out.getvalue(), err.getvalue()


class SourceReuseContextTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.manifest = Path(self.tmp.name, "manifest.json")
        self.pins = Path(self.tmp.name, "pins.json")
        self.write(self.manifest, fixture())
        self.write(self.pins, PINS)

    @staticmethod
    def write(path, value):
        path.write_text(json.dumps(value), encoding="utf-8")

    def args(self, query="#765", *extra):
        return ["--json", "--source-reuse-manifest", str(self.manifest),
                "--required-asset-pins", str(self.pins), *extra, query]

    def report(self, argv=None, **kw):
        rc, out, err = run_caller(ctx, self.args() if argv is None else argv, **kw)
        self.assertEqual(rc, 0)
        self.assertEqual(err, "")
        return json.loads(out)

    def hold(self, report, reason=None, code=None):
        self.assertEqual(report["source_reuse"]["outcome"], "HOLD")
        self.assertIn(BLOCK, report["holon_blockers"])
        self.assertIn(BLOCK, report["coordination_blockers"])
        self.assertNotEqual(report["holon_disposition"], "ISSUE_ASSIGNMENT_AND_REVIEW_REQUIRED")
        self.assertEqual(report["source_reuse"]["authority_effect"], "NONE")
        if reason:
            self.assertEqual(report["source_reuse"]["reason"], reason)
        if code:
            self.assertIn(code, report["source_reuse"]["blocker_codes"])

    def test_complete_pinned_fixture_is_review_only(self):
        r = self.report()
        self.assertEqual(r["source_reuse"]["outcome"], "READY_FOR_AUTHORITY_REVIEW")
        self.assertEqual(r["source_reuse"]["authority_effect"], "NONE")
        self.assertEqual(r["source_reuse"]["required_asset_pins_sha256"], ctx.REUSE_PILOT_PINS_SHA256)
        self.assertNotIn(BLOCK, r["holon_blockers"])
        self.assertEqual(r["optimus_policy"]["execution_authority"], "NOT_GRANTED")

    def test_omission_through_actual_caller(self):
        m = fixture(); m["assets"].pop(0); self.write(self.manifest, m)
        self.hold(self.report(), code="REQUIRED_PRIOR_ART_MISSING")

    def test_no_contract_and_one_sided_contract(self):
        for argv in [["--json", "#765"], ["--json", "--source-reuse-manifest", str(self.manifest), "#765"],
                     ["--json", "--required-asset-pins", str(self.pins), "#765"]]:
            with self.subTest(argv=argv):
                self.hold(self.report(argv), "REQUIRED_CONTRACT_OR_MANIFEST_MISSING")

    def test_empty_reduced_or_replaced_pin_contract(self):
        for pins in [{}, dict(list(PINS.items())[1:]), {**PINS, next(iter(PINS)): "0" * 40}]:
            with self.subTest(pins=pins):
                self.write(self.pins, pins)
                self.hold(self.report(), "REQUIRED_PIN_CONTRACT_MISMATCH")

    def test_caller_cannot_supply_replacement_digest(self):
        rc, out, err = run_caller(ctx, self.args("#765", "--required-asset-pins-sha256", "PRIVATE_SENTINEL"))
        self.assertEqual(rc, 2)
        self.hold(json.loads(out), "INVALID_ARGUMENTS")
        self.assertNotIn("PRIVATE_SENTINEL", out + err)

    def test_wrong_revision(self):
        m = fixture(); m["assets"][0]["revision"] = "0" * 40; self.write(self.manifest, m)
        self.hold(self.report(), code="REQUIRED_PRIOR_ART_REVISION_MISMATCH")

    def test_title_only_is_not_read(self):
        m = fixture(); m["assets"][0]["evidence"] = "SOURCE_SEEN"; self.write(self.manifest, m)
        self.hold(self.report(), code="REQUIRED_PRIOR_ART_CONTENT_UNREAD")

    def test_rejection_for_new_work_cannot_bypass(self):
        m = fixture(); m["intent"] = "PROPOSE_NEW"
        for a in m["assets"]:
            a["disposition"] = "REJECT"
        self.write(self.manifest, m)
        self.hold(self.report(), code="PRIOR_ART_REJECTION_NEEDS_INDEPENDENT_REVIEW")

    def test_cross_tenant_untrusted_asset_id_not_logged(self):
        m = fixture(); m["assets"].append({**m["assets"][0], "asset_id": "PRIVATE_SENTINEL",
                                          "access": "TENANT", "tenant": "other-tenant"})
        self.write(self.manifest, m); r = self.report()
        self.hold(r, code="CROSS_TENANT_REUSE_DENIED")
        self.assertNotIn("PRIVATE_SENTINEL", json.dumps(r))

    def test_wrong_scope_or_reduced_surfaces(self):
        for field, val in [("task_id", "other-task"), ("source_head", "0" * 40),
                           ("tenant", "other"), ("required_surfaces", SURFACES[:1]), ("max_age_hours", 48)]:
            with self.subTest(field=field):
                m = fixture(); m[field] = val; self.write(self.manifest, m)
                self.hold(self.report(), "MANIFEST_SCOPE_MISMATCH")

    def test_incomplete_surface(self):
        m = fixture(); m["surfaces"][0]["state"] = "SEARCHED_PARTIAL"; self.write(self.manifest, m)
        self.hold(self.report(), code="SURFACE_NOT_COMPLETE")

    def test_backdated_and_future_manifest(self):
        for stamp in ("2026-12-06T00:00:00Z", "2026-12-08T04:00:00Z"):
            with self.subTest(stamp=stamp):
                m = fixture(); m["as_of"] = stamp
                for s in m["surfaces"]:
                    s["observed_at"] = stamp
                self.write(self.manifest, m)
                self.hold(self.report(), "MANIFEST_STALE_OR_FUTURE")

    def test_stale_independently_reviewed_contract(self):
        self.hold(self.report(now=NOW + 86400), "REVIEWED_CONTRACT_STALE")

    def test_source_head_mismatch_partial_or_cached(self):
        for kw in [{"head": "0" * 40}, {"pr_source": "partial"}, {"pr_source": "cache"}]:
            with self.subTest(kw=kw):
                self.hold(self.report(**kw), "SOURCE_HEAD_UNVERIFIED_OR_CHANGED")

    def test_issue_scope_unknown_or_ambiguous(self):
        for argv, kw in [(self.args("#764"), {"query_issue": 764}),
                         (self.args("#765 #999"), {}),
                         (self.args("research intelligence"), {}),
                         (self.args(), {"issue_source": "partial"})]:
            with self.subTest(argv=argv, kw=kw):
                self.hold(self.report(argv, **kw), "TASK_SCOPE_UNVERIFIED")

    def test_quick_never_reads_files(self):
        with patch.object(ctx, "_read_reuse_json", side_effect=AssertionError("must not read")) as read:
            self.hold(self.report(self.args("#765", "--quick")), "UNKNOWN_QUICK")
            read.assert_not_called()

    def test_invalid_missing_duplicate_and_symlink_input(self):
        for raw in ["{broken", '{"asset_id":"one","asset_id":"two"}', " " * 512001]:
            with self.subTest(raw_length=len(raw)):
                self.manifest.write_text(raw, encoding="utf-8")
                self.hold(self.report(), "SOURCE_REUSE_INPUT_OR_EVALUATOR_UNAVAILABLE")
        self.manifest.unlink()
        self.hold(self.report(), "SOURCE_REUSE_INPUT_OR_EVALUATOR_UNAVAILABLE")
        self.manifest.symlink_to(self.pins)
        self.hold(self.report(), "SOURCE_REUSE_INPUT_OR_EVALUATOR_UNAVAILABLE")

    def test_existing_policy_and_main_blockers_never_removed(self):
        m = fixture(); m["assets"].pop(); self.write(self.manifest, m)
        r = self.report(policy_ok=False, main_ok=False, labels=["needs-operator", "claimed"])
        self.hold(r, code="REQUIRED_PRIOR_ART_MISSING")
        self.assertIn("HOLD_UNVERIFIED_MAIN", r["holon_blockers"])
        self.assertIn("HOLD_OPTIMUS_POLICY_READBACK", r["holon_blockers"])
        self.assertIn("OPERATOR_ACTION_REQUIRED", r["holon_blockers"])
        self.assertIn("HOLD_CLAIMED_WORK_COORDINATE", r["holon_blockers"])

    def test_unrelated_task_never_claims_source_reuse_ready(self):
        r = self.report(["--json", "#764"], query_issue=764)
        self.assertEqual(r["source_reuse"]["outcome"], "NOT_EVALUATED")
        self.assertNotIn(BLOCK, r["holon_blockers"])

    def test_human_receipt_also_reports_hold(self):
        m = fixture(); m["assets"].pop(); self.write(self.manifest, m)
        rc, out, err = run_caller(ctx, self.args()[1:])
        self.assertEqual(rc, 0)
        self.assertEqual(err, "")
        self.assertIn("LEARN-FIRST: HOLD", out)
        self.assertIn(BLOCK, out)


if __name__ == "__main__":
    unittest.main()

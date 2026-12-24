"""Cross-task offline falsifiers: existing agent_context -> holon_contract.

The pin values are separately read back from the retained GitHub source refs.
No actual provider search, ACL, kernel proof, reviewer signature or dispatch.
"""
import copy
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from test_source_reuse_context_holon import run_caller, ctx, NOW, STAMP, HEAD, BLOCK, PINS
from holon_contract import assess, canonical_hash, VERSION

# Deliberately do NOT derive the fixture pin maps from the producer's digest.
CASE_PINS = {
    749: {
        "gh:762:sovereign-omega-v2/src/event/work-contract.ts": "7f4e98442db44c5bd044830d721f995632a6bc13",
        "gh:762:sovereign-omega-v2/test/unit/work-contract.test.ts": "1b8ff79c7540a3745510ac3b7c0ed8310e6be261",
    },
    753: {
        "gh:773:agents/source_reuse_preflight.py": "08d3e9b119508ad66a54525737c9ce66a97a7bc2",
        "gh:773:agents/dendrite_workplane.py": "e3e34bdc07d8c09d2bdb075f7312c79da19b1edc",
        "gh:773:agents/evolution_checkpoint_store.py": "5b3c684f19f8c487627d929c4c2447dae324ab0e",
    },
    758: {
        "github:formal-conjectures:AEGISOverlay/RHDetectingPacketV1.lean": "6fcdae47dd965b546dd4757178892b80fa4a79f2",
        "github:formal-conjectures:AEGISOverlay/RHFixedPacketDenseShiftV1.lean": "33586b0f3a7f7cc764c78f370870924c6082d2ef",
        "github:formal-conjectures:AEGISOverlay/RHNarrowDetectingTrigramDenseV1.lean": "3adb4d70fc6b4bb8002aa38221ec176b9c75f40a",
    },
    765: PINS,
}
CASE_IDS = {749: "UWP01-749-retained-compiler", 753: "UWP05-753-existing-memory",
            758: "UWP10-758-rh-prior-art", 765: "UWP13-765-prior-art"}
CASE_SURFACES = {749: ["github-pr762-tree"], 753: ["github-pr773-tree"],
                 758: ["github-fc42-tree", "github-fc88-tree"],
                 765: ["github-pr766-tree", "github-main-tree", "github-pr773-tree", "github-pr795-tree"]}


def fixture(issue):
    surfaces = CASE_SURFACES[issue]
    return {"task_id": CASE_IDS[issue], "source_head": HEAD, "tenant": "aegis-synthetic",
            "intent": "USE_EXISTING", "as_of": STAMP, "max_age_hours": 24,
            "required_surfaces": list(surfaces),
            "surfaces": [{"name": s, "state": "SEARCHED_COMPLETE", "observed_at": STAMP} for s in surfaces],
            "assets": [{"asset_id": k, "revision": v,
                        "surface": surfaces[1] if issue == 758 and "Trigram" in k else surfaces[0],
                        "evidence": "CONTENT_READ", "disposition": "REUSE", "reason": "Existing retained source",
                        "access": "PUBLIC", "tenant": "aegis-synthetic"} for k, v in CASE_PINS[issue].items()]}


def task(issue, mode="contribute"):
    return {"schema": VERSION, "id": CASE_IDS.get(issue, "unknown-case"),
            "issue": issue, "mode": mode, "domain": "research",
            "operator_goal": "Synthetic prior-art replay, no real effects",
            "acceptance": [{"id": "a1", "criterion": "Do not lose known prior art"}]}


class MultitaskTests(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory(); self.addCleanup(d.cleanup)
        self.manifest, self.pins = Path(d.name, "manifest.json"), Path(d.name, "pins.json")

    def run_report(self, issue, m=None, pins=None, *, query=None, no_files=False, **kw):
        if not no_files:
            self.manifest.write_text(json.dumps(fixture(issue) if m is None else m))
            self.pins.write_text(json.dumps(CASE_PINS[issue] if pins is None else pins))
        args = ["--json"]
        if not no_files:
            args += ["--source-reuse-manifest", str(self.manifest), "--required-asset-pins", str(self.pins)]
        args += [query if query is not None else f"#{issue}"]
        rc, out, err = run_caller(ctx, args, query_issue=issue, **kw)
        self.assertEqual((rc, err), (0, "")); return json.loads(out)

    def assess_at(self, t, r, when=NOW):
        with patch("holon_contract.time.time", return_value=when):
            return assess(t, r)

    def assert_hold(self, issue, r):
        self.assertEqual(r["source_reuse"]["outcome"], "HOLD")
        self.assertIn(BLOCK, r["holon_blockers"])
        self.assertIn(BLOCK, r["coordination_blockers"])
        self.assertEqual(self.assess_at(task(issue), r)["disposition"], "HOLD")

    def test_complete_each_known_case_review_only(self):
        for issue in CASE_PINS:
            with self.subTest(issue=issue):
                r = self.run_report(issue)
                self.assertEqual(r["source_reuse"]["outcome"], "READY_FOR_AUTHORITY_REVIEW")
                self.assertEqual(r["source_reuse"]["task_sha256"], canonical_hash(task(issue)))
                a = self.assess_at(task(issue), r)
                self.assertEqual(a["disposition"], "READY_FOR_ASSIGNMENT_REVIEW")
                self.assertEqual((a["admission"], a["authorization"]), ("NOT_ADMITTED", "NOT_VERIFIED"))

    def test_omit_each_required_asset_individually(self):
        for issue in CASE_PINS:
            for i in range(len(CASE_PINS[issue])):
                with self.subTest(issue=issue, index=i):
                    m = fixture(issue); m["assets"].pop(i)
                    r = self.run_report(issue, m)
                    self.assert_hold(issue, r)
                    self.assertIn("REQUIRED_PRIOR_ART_MISSING", r["source_reuse"]["blocker_codes"])

    def test_no_contract_for_unknown_tasks(self):
        for issue in (734, 750, 754, 757, 794, 999):
            with self.subTest(issue=issue):
                self.assert_hold(issue, self.run_report(issue, no_files=True))

    def test_missing_files_all_known_cases(self):
        for issue in CASE_PINS:
            with self.subTest(issue=issue): self.assert_hold(issue, self.run_report(issue, no_files=True))

    def test_all_cross_task_pin_swaps_hold(self):
        for a in CASE_PINS:
            for b in CASE_PINS:
                if a != b:
                    with self.subTest(task=a, contract=b): self.assert_hold(a, self.run_report(a, pins=CASE_PINS[b]))

    def test_same_task_reduced_digest_never_valid(self):
        for issue, p in CASE_PINS.items():
            with self.subTest(issue=issue): self.assert_hold(issue, self.run_report(issue, pins=dict(list(p.items())[1:])))

    def test_same_prior_art_reject_in_research_or_reuse_holds(self):
        for issue in CASE_PINS:
            for intent in ("RESEARCH", "USE_EXISTING"):
                with self.subTest(issue=issue, intent=intent):
                    m=fixture(issue);m["intent"]=intent;m["assets"][0]["disposition"]="REJECT"
                    self.assert_hold(issue, self.run_report(issue,m))

    def test_prior_art_relabel_to_unchecked_partial_surface_holds(self):
        for issue in CASE_PINS:
            with self.subTest(issue=issue):
                m=fixture(issue);m["assets"][0]["surface"]="other-tree"
                m["surfaces"].append({"name":"other-tree","state":"SEARCHED_PARTIAL","observed_at":STAMP})
                r=self.run_report(issue,m);self.assert_hold(issue,r)
                self.assertEqual(r["source_reuse"]["reason"],"REQUIRED_PRIOR_ART_SURFACE_MISMATCH")

    def test_cross_task_manifest_hold(self):
        for issue in CASE_PINS:
            m=fixture(issue);m["task_id"]="unreviewed-alternate-task"
            self.assert_hold(issue,self.run_report(issue,m))

    def test_legacy_missing_receipt_cannot_clear_consumer(self):
        r=self.run_report(758);del r["source_reuse"]
        self.assertIn("SOURCE_REUSE_RECEIPT_NOT_VERIFIED",self.assess_at(task(758),r)["blockers"])

    def test_consumer_rejects_forged_digest_or_source_head(self):
        r=self.run_report(758)
        for k,v in [("required_asset_pins_sha256","a"*64),("source_head","b"*40),("issue",749),
                    ("task_id",CASE_IDS[749]),("basis_head","c"*40),("authority_effect","GRANTED"),
                    ("valid_until",NOW+86400),("outcome","NOT_EVALUATED")]:
            with self.subTest(field=k):
                bad=copy.deepcopy(r);bad["source_reuse"][k]=v
                self.assertIn("SOURCE_REUSE_RECEIPT_NOT_VERIFIED",self.assess_at(task(758),bad)["blockers"])

    def test_consumer_rejects_expired_receipt(self):
        r=self.run_report(749)
        self.assertEqual(self.assess_at(task(749),r,r["source_reuse"]["valid_until"]+1)["disposition"],"HOLD")

    def test_consumer_rejects_receipt_with_different_task_id(self):
        r=self.run_report(753);t=task(753);t["id"]="other-memory-case"
        self.assertEqual(self.assess_at(t,r)["disposition"],"HOLD")

    def test_readonly_recovery_stays_available(self):
        for issue in (749, 758, 999):
            self.assertEqual(self.assess_at(task(issue,"inspect"),{})["disposition"],"READ_ONLY_INSPECTION")

    def test_unscoped_keyword_and_multiple_ids_cannot_clear(self):
        for q in ("research intelligence", "#758 #765", "758", ""):
            self.assert_hold(758,self.run_report(758,query=q))

    def test_all_cases_expire_or_source_changes_fail_closed(self):
        for issue in CASE_PINS:
            with self.subTest(issue=issue):
                self.assert_hold(issue,self.run_report(issue,now=NOW+86400))
                self.assert_hold(issue,self.run_report(issue,head="0"*40))

    def test_cleared_blocker_vectors_cannot_override_source_hold(self):
        m=fixture(758);m["assets"].pop();r=self.run_report(758,m)
        r.update(holon_disposition="ISSUE_ASSIGNMENT_AND_REVIEW_REQUIRED",holon_blockers=[],coordination_blockers=[])
        self.assertIn("SOURCE_REUSE_RECEIPT_NOT_VERIFIED",self.assess_at(task(758),r)["blockers"])


    def test_same_id_changed_goal_domain_acceptance_never_reuses_review(self):
        for issue in CASE_PINS:
            r = self.run_report(issue)
            for field, value in (("operator_goal", "Different goal"),
                                 ("domain", "finance"),
                                 ("acceptance", [{"id": "b1", "criterion": "Different criterion"}]),
                                 ("mode", "release"),
                                 ("dependencies", [])):
                with self.subTest(issue=issue, field=field):
                    t = task(issue); t[field] = value
                    self.assertIn("SOURCE_REUSE_RECEIPT_NOT_VERIFIED", self.assess_at(t, r)["blockers"])

    def test_changed_task_and_self_supplied_digest_still_hold(self):
        r = self.run_report(758); t = task(758); t["operator_goal"] = "Different goal"
        r["source_reuse"]["task_sha256"] = canonical_hash(t)
        self.assertIn("SOURCE_REUSE_RECEIPT_NOT_VERIFIED", self.assess_at(t, r)["blockers"])

    def test_missing_or_changed_task_digest_holds_but_key_order_is_inert(self):
        r = self.run_report(753); t = task(753)
        self.assertEqual(self.assess_at(dict(reversed(list(t.items()))), r)["disposition"], "READY_FOR_ASSIGNMENT_REVIEW")
        for digest in (None, "a" * 64):
            bad = copy.deepcopy(r)
            if digest is None: del bad["source_reuse"]["task_sha256"]
            else: bad["source_reuse"]["task_sha256"] = digest
            self.assertIn("SOURCE_REUSE_RECEIPT_NOT_VERIFIED", self.assess_at(t, bad)["blockers"])


    def test_public_receipt_rebuild_redacts_unknown_fields_and_values(self):
        marker = "PRIVATE_CANARY_DO_NOT_LOG_991"
        r = self.run_report(758)["source_reuse"]
        self.assertEqual(r["outcome"], "READY_FOR_AUTHORITY_REVIEW")
        bad = copy.deepcopy(r)
        bad.update(task_id=marker, task_sha256=marker, source_head=marker,
                   required_asset_pins_sha256=marker, reason=marker,
                   blocker_codes=[marker], arbitrary_private_field=marker,
                   valid_until=marker, authority_effect=marker, provenance=marker)
        with patch.object(ctx, "read_source_reuse", return_value=bad):
            out = self.run_report(758)
        self.assert_hold(758, out)
        self.assertNotIn(marker, json.dumps(out))
        self.assertNotIn("arbitrary_private_field", out["source_reuse"])
        self.assertEqual(out["source_reuse"]["reason"], "SOURCE_REUSE_RECEIPT_INVALID")

    def test_redaction_downgrade_applies_to_both_output_modes(self):
        marker = "PRIVATE_RECEIPT_CANARY_992"
        for raw in (None, {}, {"outcome": "READY_FOR_AUTHORITY_REVIEW", "reason": marker,
                              "blocker_codes": marker}):
            with self.subTest(raw=raw), patch.object(ctx, "read_source_reuse", return_value=raw):
                r = self.run_report(758, no_files=True)
                self.assert_hold(758, r)
                rc, out, err = run_caller(ctx, ["#758"], query_issue=758)
                self.assertEqual((rc, err), (0, ""))
                self.assertIn("LEARN-FIRST: HOLD", out)
                self.assertNotIn(marker, out + json.dumps(r))

    def test_invalid_ready_numeric_fields_hold(self):
        r = self.run_report(753)["source_reuse"]
        for field, val in (("issue", True), ("valid_until", True),
                           ("valid_until", NOW - 1), ("valid_until", NOW + 86400),
                           ("blocker_codes", None), ("authority_effect", "GRANTED")):
            with self.subTest(field=field, val=val):
                bad = copy.deepcopy(r); bad[field] = val
                with patch.object(ctx, "read_source_reuse", return_value=bad):
                    self.assert_hold(753, self.run_report(753, no_files=True))


if __name__ == "__main__": unittest.main()

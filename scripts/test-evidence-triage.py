#!/usr/bin/env python3
"""Offline PR849 containment regressions; Node + PyYAML, no GitHub/model calls.

Run: python3 scripts/test-evidence-triage.py
These tests execute the actual generated preflight script with mocked read APIs.
They prove containment, not E3/E5 idempotency, budget reservation, or hosted admission.
"""
import argparse
import copy
import json
from pathlib import Path
import subprocess
import unittest

import yaml

ROOT = Path(__file__).resolve().parents[1]
JSON_RESULTS = None
WORKFLOW = "aegis-evidence-triage"
REPOSITORY = "Aegis-Omega/AEGIS-OMEGA"
TARGET_HEAD = "806131f7513c4cd52437e0fa3e3c3e90254eef50"
WORKFLOW_SHA = "b" * 40

HARNESS = r"""
const fs = require('node:fs');
const vm = require('node:vm');
const input = JSON.parse(fs.readFileSync(0, 'utf8'));
const calls = [], failures = [], outputs = {};
const github = {rest: {
  repos: {getCollaboratorPermissionLevel: async args => {
    calls.push({method: 'permission', args});
    if (input.permission_error) throw new Error('mock read failure');
    return input.permission;
  }},
  pulls: {get: async args => {
    calls.push({method: 'pr', args});
    if (input.pr_error) throw new Error('mock read failure');
    return input.pr;
  }}
}};
const core = {
  setFailed: reason => failures.push(reason),
  setOutput: (key, value) => {outputs[key] = value;}
};
(async () => {
  await vm.runInNewContext('(async () => {\n' + input.script + '\n})()',
    {github, core, process: {env: input.env}}, {timeout: 1000});
  process.stdout.write(JSON.stringify({calls, failures, outputs,
    outcome: failures.length ? 'failure' : 'success'}));
})().catch(error => {console.error(error); process.exitCode = 1;});
"""


def fixture():
    return {
        "env": {
            "GITHUB_EVENT_NAME": "workflow_dispatch",
            "GITHUB_REPOSITORY": REPOSITORY,
            "GITHUB_REF": "refs/heads/main",
            "GITHUB_WORKFLOW_REF": f"{REPOSITORY}/.github/workflows/{WORKFLOW}.lock.yml@refs/heads/main",
            "GITHUB_WORKFLOW_SHA": WORKFLOW_SHA,
            "AEGIS_APPROVED_WORKFLOW_SHA": WORKFLOW_SHA,
            "GITHUB_ACTOR": "operator",
            "GITHUB_TRIGGERING_ACTOR": "operator",
            "GITHUB_RUN_ID": "100",
            "GITHUB_RUN_ATTEMPT": "1",
            "AEGIS_PR": "849",
            "AEGIS_EXPECTED_HEAD": TARGET_HEAD,
            "AEGIS_AW_CONTEXT": "",
        },
        "permission": {"status": 200, "data": {"role_name": "admin", "permission": "admin"}},
        "pr": {"status": 200, "data": {
            "number": 849, "state": "open",
            "base": {"repo": {"full_name": REPOSITORY}},
            "head": {"sha": TARGET_HEAD},
        }},
    }


class EvidenceTriageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        folder = ROOT / ".github" / "workflows"
        markdown = (folder / f"{WORKFLOW}.md").read_text()
        cls.source = yaml.load(markdown.split("---", 2)[1], Loader=yaml.BaseLoader)
        cls.lock_text = (folder / f"{WORKFLOW}.lock.yml").read_text()
        cls.lock = yaml.load(cls.lock_text, Loader=yaml.BaseLoader)
        cls.step = next(s for s in cls.lock["jobs"]["aegis_preflight"]["steps"]
                        if s.get("id") == "aegis_preflight")
        cls.script = cls.step["with"]["script"]

    def execute(self, data=None):
        data = copy.deepcopy(data if data is not None else fixture())
        data["script"] = self.script
        result = subprocess.run(["node", "-e", HARNESS], input=json.dumps(data),
                                text=True, capture_output=True, timeout=5, check=True)
        return json.loads(result.stdout)

    def check_stop(self, data, reason, calls):
        result = self.execute(data)
        self.assertEqual(result["failures"], [reason])
        self.assertEqual(result["outcome"], "failure")
        self.assertEqual(len(result["calls"]), calls)
        return result

    def test_valid_metadata_is_hold_not_admission(self):
        result = self.check_stop(fixture(), "HOLD_E3_E5_NOT_ADMITTED", 2)
        self.assertEqual(result["calls"][0]["args"], {
            "owner": "Aegis-Omega", "repo": "AEGIS-OMEGA", "username": "operator"})
        self.assertEqual(result["calls"][1]["args"], {
            "owner": "Aegis-Omega", "repo": "AEGIS-OMEGA", "pull_number": 849})
        self.assertIn("operation_key", result["outputs"])

    def test_maintain_role_still_requires_admission(self):
        data = fixture()
        data["permission"]["data"] = {"role_name": "maintain", "permission": "write"}
        self.check_stop(data, "HOLD_E3_E5_NOT_ADMITTED", 2)

    def test_forged_admission_variables_do_not_authorize(self):
        data = fixture()
        data["env"].update({"GH_AW_ADMISSION_RESULT": "admitted",
                            "GH_AW_ADMISSION_MAX_AI_CREDITS": "9999",
                            "AEGIS_GH_AW_PILOT": "enabled"})
        self.check_stop(data, "HOLD_E3_E5_NOT_ADMITTED", 2)

    def test_separate_dispatches_and_later_replay_remain_held(self):
        results = []
        for run_id in ("100", "101", "900"):
            data = fixture()
            data["env"]["GITHUB_RUN_ID"] = run_id
            results.append(self.check_stop(data, "HOLD_E3_E5_NOT_ADMITTED", 2))
        self.assertEqual(len({r["outputs"]["operation_key"] for r in results}), 1)

    def test_operation_identity_changes_with_target_or_workflow(self):
        first = self.execute()["outputs"]["operation_key"]
        data = fixture()
        data["env"]["AEGIS_EXPECTED_HEAD"] = "c" * 40
        data["pr"]["data"]["head"]["sha"] = "c" * 40
        second = self.execute(data)["outputs"]["operation_key"]
        data["env"]["GITHUB_WORKFLOW_SHA"] = "d" * 40
        data["env"]["AEGIS_APPROVED_WORKFLOW_SHA"] = "d" * 40
        third = self.execute(data)["outputs"]["operation_key"]
        self.assertEqual(len({first, second, third}), 3)

    def test_source_and_compiled_preflight_are_identical(self):
        source_step = self.source["jobs"]["aegis_preflight"]["steps"][0]
        self.assertEqual(source_step["with"]["script"], self.script)
        self.assertEqual(source_step["env"], self.step["env"])

    def test_compiled_graph_blocks_failed_or_skipped_preflight(self):
        jobs = self.lock["jobs"]
        self.assertIn("vars.AEGIS_GH_AW_PILOT == 'enabled'", jobs["aegis_preflight"]["if"])
        self.assertIn("github.repository == 'Aegis-Omega/AEGIS-OMEGA'", jobs["aegis_preflight"]["if"])
        for name in ("activation", "agent"):
            needs = jobs[name]["needs"]
            self.assertIn("aegis_preflight", needs if isinstance(needs, list) else [needs])
            self.assertIn("needs.aegis_preflight.result == 'success'", jobs[name]["if"])
            self.assertNotIn("always()", jobs[name]["if"])
            self.assertNotIn("continue-on-error", jobs[name])
        self.assertEqual(jobs["pre_activation"]["needs"], "aegis_preflight")
        self.assertNotIn("if", jobs["pre_activation"])  # implicit success dependency
        self.assertNotIn("continue-on-error", self.step)
        self.assertNotIn("continue-on-error", jobs["aegis_preflight"])
        self.assertTrue(all("checkout" not in s.get("uses", "")
                            for s in jobs["aegis_preflight"]["steps"]))

    def test_limits_and_token_scope_are_in_compiled_lock(self):
        jobs = self.lock["jobs"]
        step = next(s for s in jobs["agent"]["steps"] if s.get("id") == "agentic_execution")
        self.assertEqual(jobs["aegis_preflight"]["timeout-minutes"], "2")
        self.assertEqual(jobs["agent"]["timeout-minutes"], "12")
        self.assertEqual(step["timeout-minutes"], "8")
        self.assertEqual(step["env"]["GH_AW_MAX_TURNS"], "4")
        self.assertEqual(step["env"]["GITHUB_MCP_SERVER_TOKEN"], "${{ secrets.GITHUB_TOKEN }}")
        self.assertEqual(step["env"]["COPILOT_GITHUB_TOKEN"], "${{ secrets.COPILOT_GITHUB_TOKEN }}")
        self.assertNotIn("secrets.GH_AW_GITHUB_TOKEN ||", self.lock_text)
        self.assertNotIn("secrets.GH_AW_GITHUB_MCP_SERVER_TOKEN ||", self.lock_text)
        self.assertEqual(self.source["max-ai-credits"], "1")
        self.assertEqual(self.source["max-daily-ai-credits"], "1")
        self.assertIn('GH_AW_MAX_AI_CREDITS="1"', step["run"])
        for name in ("aegis_preflight", "agent"):
            self.assertTrue(all(v == "read" for v in jobs[name]["permissions"].values()))
        self.assertEqual(self.source["on"]["roles"], ["admin", "maintain"])

    def test_live_gate_has_no_success_return_or_remote_mutation(self):
        self.assertTrue(self.script.rstrip().endswith("stop('HOLD_E3_E5_NOT_ADMITTED');"))
        self.assertEqual(self.script.count("await github.rest."), 2)
        self.assertNotIn("fetch(", self.script)
        self.assertNotIn("exec(", self.script)
        self.assertEqual(self.source["on"]["needs"], ["aegis_preflight"])


ENV_CASES = [
    ("wrong_event", "GITHUB_EVENT_NAME", "pull_request", "DENY_DISPATCH_SCOPE"),
    ("wrong_repo", "GITHUB_REPOSITORY", "Elsewhere/repo", "DENY_DISPATCH_SCOPE"),
    ("branch_ref", "GITHUB_REF", "refs/heads/feature", "HOLD_WORKFLOW_IDENTITY"),
    ("tag_ref", "GITHUB_REF", "refs/tags/main", "HOLD_WORKFLOW_IDENTITY"),
    ("wrong_workflow_path", "GITHUB_WORKFLOW_REF", "Elsewhere/repo/ci.yml@refs/heads/main", "HOLD_WORKFLOW_IDENTITY"),
    ("missing_workflow_pin", "AEGIS_APPROVED_WORKFLOW_SHA", "", "HOLD_WORKFLOW_IDENTITY"),
    ("abbreviated_workflow_pin", "AEGIS_APPROVED_WORKFLOW_SHA", "b" * 7, "HOLD_WORKFLOW_IDENTITY"),
    ("newline_workflow_pin", "AEGIS_APPROVED_WORKFLOW_SHA", WORKFLOW_SHA + "\n", "HOLD_WORKFLOW_IDENTITY"),
    ("stale_workflow", "GITHUB_WORKFLOW_SHA", "e" * 40, "HOLD_WORKFLOW_IDENTITY"),
    ("rerun", "GITHUB_RUN_ATTEMPT", "2", "DENY_RERUN_OR_ACTOR"),
    ("missing_attempt", "GITHUB_RUN_ATTEMPT", "", "DENY_RERUN_OR_ACTOR"),
    ("changed_actor", "GITHUB_TRIGGERING_ACTOR", "other", "DENY_RERUN_OR_ACTOR"),
    ("missing_actor", "GITHUB_ACTOR", "", "DENY_RERUN_OR_ACTOR"),
    ("missing_triggering_actor", "GITHUB_TRIGGERING_ACTOR", "", "DENY_RERUN_OR_ACTOR"),
    ("caller_context", "AEGIS_AW_CONTEXT", '{"event_type":"approved"}', "DENY_CALLER_CONTEXT"),
]
for i, value in enumerate(("", "0", "-1", "1.5", "1e3", "0849", " 849", "849\n", "9007199254740992", "$(touch forbidden)")):
    ENV_CASES.append((f"invalid_pr_{i:02d}", "AEGIS_PR", value, "DENY_INPUT"))
for i, value in enumerate(("", TARGET_HEAD[:7], TARGET_HEAD.upper(), "g" * 40, TARGET_HEAD + "\n", " " + TARGET_HEAD)):
    ENV_CASES.append((f"invalid_head_{i:02d}", "AEGIS_EXPECTED_HEAD", value, "DENY_INPUT"))


def env_case(key, value, reason):
    def test(self):
        data = fixture()
        data["env"][key] = value
        self.check_stop(data, reason, 0)
    return test


for name, key, value, reason in ENV_CASES:
    setattr(EvidenceTriageTests, f"test_{name}", env_case(key, value, reason))


def permission_case(role):
    def test(self):
        data = fixture()
        data["permission"]["data"] = {"role_name": role, "permission": role}
        self.check_stop(data, "DENY_ACTOR_PERMISSION", 1)
    return test


for role in ("write", "read", "triage", "unknown", ""):
    setattr(EvidenceTriageTests, f"test_denied_role_{role or 'missing'}", permission_case(role))


def response_case(kind):
    def test(self):
        data = fixture()
        if kind == "head":
            data["pr"]["data"]["head"]["sha"] = "f" * 40
        elif kind == "repo":
            data["pr"]["data"]["base"]["repo"]["full_name"] = "Elsewhere/repo"
        elif kind == "number":
            data["pr"]["data"]["number"] = 850
        elif kind == "closed":
            data["pr"]["data"]["state"] = "closed"
        elif kind == "missing":
            data["pr"]["data"] = {}
        elif kind == "status":
            data["pr"]["status"] = 403
        self.check_stop(data, "HOLD_TARGET_HEAD", 2)
    return test


for kind in ("head", "repo", "number", "closed", "missing", "status"):
    setattr(EvidenceTriageTests, f"test_bad_pr_response_{kind}", response_case(kind))


def read_error_case(kind, count):
    def test(self):
        data = fixture()
        data[kind + "_error"] = True
        self.check_stop(data, "HOLD_GITHUB_READ", count)
    return test


for kind, count in (("permission", 1), ("pr", 2)):
    setattr(EvidenceTriageTests, f"test_{kind}_api_unavailable", read_error_case(kind, count))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, default=ROOT)
    parser.add_argument("--json-results", type=Path)
    args = parser.parse_args()
    ROOT = args.repo.resolve()
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(EvidenceTriageTests)
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    if args.json_results:
        args.json_results.write_text(json.dumps({
            "schema": "aegis.pr849.offline-tests.v1", "tests": result.testsRun,
            "failures": [{"test": str(t), "detail": detail} for t, detail in result.failures],
            "errors": [{"test": str(t), "detail": detail} for t, detail in result.errors],
            "success": result.wasSuccessful(), "network_calls": 0,
            "evidence_kind": "offline compiled-script mocks and structural assertions",
            "not_proven": ["durable deduplication", "E3/E5 budget reservation", "hosted execution", "production admission"],
        }, indent=2) + "\n")
    raise SystemExit(0 if result.wasSuccessful() else 1)

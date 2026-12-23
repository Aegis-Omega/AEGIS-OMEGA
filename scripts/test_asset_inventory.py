"""Negative and positive falsifiers for the bounded read-only Git census."""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from asset_inventory import ANCHORS, SCHEMA, classify, inventory


def cmd(root, *args):
    subprocess.run(["git", "-C", str(root), *args], check=True,
                   capture_output=True, timeout=10)


class AssetInventoryTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        cmd(self.root, "init", "-q")
        cmd(self.root, "config", "user.name", "AEGIS test")
        cmd(self.root, "config", "user.email", "test@example.invalid")
        for name, data in {
            "ASSETS.md": "# inventory\n", "agents/agent_registry.json": json.dumps({"research": "a1", "finance": "a2"}),
            "research/graph.jsonl": "{}\n", "genomics/sequence.py": "print(1)\n",
            "studio/mockup.svg": "<svg/>\n", "supabase/migrations/001.sql": "select 1;\n",
            "harness/skill_tree.json": "{}\n", "FormalConjectures/Proof.lean": "theorem t : True := trivial\n",
            "hub/sales.csv": "a,b\n", "security/threat.md": "safety\n",
            "agents/tests/test_agent.py": "pass\n", "sovereign-omega-v2/AGENTS.md": "docs\n",
        }.items():
            path = self.root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(data)
        cmd(self.root, "add", ".")
        cmd(self.root, "commit", "-qm", "fixture")

    def test_schema_and_identity(self):
        out = inventory(self.root, "agent finance")
        self.assertEqual(out["schema"], SCHEMA)
        self.assertEqual(len(out["source"]["head"]), 40)
        self.assertEqual(out["source"]["tracked_files"], 12)

    def test_registry_declaration_not_execution(self):
        reg = inventory(self.root, "agent")["agent_registry"]
        self.assertEqual(reg["declared_roles"], 2)
        self.assertFalse(reg["runtime_tested"])

    def test_anchors_present_absent_explicit(self):
        anchors = inventory(self.root, "research")["anchors"]
        self.assertEqual(anchors["ASSETS.md"]["state"], "PRESENT_IN_GIT_HEAD")
        self.assertEqual(anchors["AGENTS.md"]["state"], "ABSENT_FROM_GIT_HEAD")
        self.assertEqual(set(anchors), set(ANCHORS))

    def test_sha_matches_committed_not_worktree(self):
        before = inventory(self.root, "assets")
        original_sha = before["anchors"]["ASSETS.md"]["sha256"]
        (self.root / "ASSETS.md").write_text("modified\n")
        after = inventory(self.root, "assets")
        self.assertEqual(after["anchors"]["ASSETS.md"]["sha256"], original_sha)
        self.assertTrue(after["source"]["dirty_worktree_excluded"])

    def test_untracked_file_not_in_inventory(self):
        (self.root / "research" / "secret.csv").write_text("private")
        result = inventory(self.root, "secret")
        self.assertEqual(result["candidate_paths"], [])
        self.assertEqual(result["source"]["tracked_files"], 12)

    def test_cross_domain_categories(self):
        out = inventory(self.root, "system")
        for name in ("code", "proofs", "datasets", "media_design", "science",
                     "business", "security", "agents", "operations", "tests", "documentation"):
            self.assertGreater(out["modalities"].get(name, 0), 0, name)

    def test_finance_candidates(self):
        out = inventory(self.root, "hub sales")
        self.assertEqual(out["candidate_paths"][0]["path"], "hub/sales.csv")
        self.assertEqual(out["candidate_paths"][0]["state"], "NAME_MATCH_NOT_CONTENT_REVIEWED")

    def test_ambiguous_task_is_not_semantic_validation(self):
        out = inventory(self.root, "unknown enterprise")
        self.assertEqual(out["candidate_search"], "PATH_TOKENS_ONLY_NOT_SEMANTIC_RECALL")
        self.assertEqual(out["reuse_status"], "NOT_VERIFIED")

    def test_external_unchecked(self):
        out = inventory(self.root, "all resources")
        self.assertTrue(all(v == "NOT_INSPECTED" for v in out["external_coverage"].values()))
        self.assertEqual(out["world_best"], "NOT_ESTABLISHED")
        self.assertEqual(out["external_benchmark"], "NOT_RUN")
        self.assertEqual(out["authority_effect"], "NONE")

    def test_deterministic(self):
        a = inventory(self.root, "research")
        b = inventory(self.root, "research")
        self.assertEqual(a, b)

    def test_invalid_task(self):
        for task in ("", "  ", "x" * 1001):
            with self.subTest(task=task[:10]):
                with self.assertRaises(ValueError):
                    inventory(self.root, task)

    def test_bad_limit(self):
        for n in (-1, 0, 101):
            with self.assertRaises(ValueError):
                inventory(self.root, "test", n)

    def test_no_git_repo_fails(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(ValueError):
                inventory(Path(d), "test")

    def test_corrupt_agent_registry_reports_invalid(self):
        p = self.root / "agents/agent_registry.json"
        p.write_text("{invalid")
        cmd(self.root, "add", ".")
        cmd(self.root, "commit", "-qm", "corrupt registry")
        self.assertEqual(inventory(self.root, "agents")["agent_registry"]["state"], "INVALID_REGISTRY_JSON")

    def test_absent_roles_are_not_zero(self):
        p = self.root / "agents/agent_registry.json"
        p.unlink()
        cmd(self.root, "add", "-u")
        cmd(self.root, "commit", "-qm", "remove registry")
        self.assertIsNone(inventory(self.root, "agents")["agent_registry"]["declared_roles"])

    def test_classification_does_not_overwrite_modalities(self):
        self.assertIn("media_design", classify("studio/picture.svg"))
        self.assertIn("user_experience", classify("studio/picture.svg"))
        self.assertIn("proofs", classify("FormalConjectures/Proof.lean"))

    def test_cli_failure_is_json_and_nonzero(self):
        script = str(Path(__file__).with_name("asset_inventory.py"))
        with tempfile.TemporaryDirectory() as d:
            proc = subprocess.run([sys.executable, script, "--root", d, "foo"],
                                  capture_output=True, text=True, timeout=10)
            self.assertEqual(proc.returncode, 2)
            self.assertEqual(json.loads(proc.stdout)["disposition"], "INVENTORY_FAILED")

    def test_cli_success(self):
        script = str(Path(__file__).with_name("asset_inventory.py"))
        proc = subprocess.run([sys.executable, script, "--root", str(self.root), "research"],
                              capture_output=True, text=True, timeout=10)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(json.loads(proc.stdout)["disposition"], "LOCAL_GIT_HEAD_ONLY")

class ResearchContextTests(unittest.TestCase):
    def setUp(self):
        import hashlib
        module = sys.modules[inventory.__module__]
        self.module = module
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.paths = {key: self.root / name for key, name in module.CONTEXT_FILES.items()}
        self.paths["atlas"].write_bytes(b"example atlas bytes")
        self.paths["checkpoint"].write_text("# private checkpoint CANARY_DO_NOT_EMIT\n")
        self.root.joinpath("SHA256SUMS").write_text(
            hashlib.sha256(self.paths["checkpoint"].read_bytes()).hexdigest() + "  PROBOJ.md\n")
        self.handoff = {"schema": "AEGIS_QUANTUM_CLAUDE_HANDOFF_V1", "files": [{
            "file": self.paths["atlas"].name,
            "sha256": hashlib.sha256(self.paths["atlas"].read_bytes()).hexdigest()}]}
        self.ledger = {"schema": "AEGIS_QUANTUM_RAW_BYTES_VERIFIED_LEDGER_V1",
            "policy": {"simulation_is_physical_evidence": False, "hardware_qpu_claimed": False},
            "verified": [{"id": "CANARY_DO_NOT_EMIT", "ceiling": "RESEARCH_ONLY"}]}
        self.dag = {"schema_version": "AEGIS_QUANTUM_DAG_V1", "document_status": "CANDIDATE",
            "authority_effect": "NONE", "nodes": [{"id": "A"}, {"id": "B"}],
            "edges": [{"id": "ab", "source": "A", "target": "B"}]}
        for key in ("handoff", "ledger", "dag"):
            self.write_doc(key, getattr(self, key))

    def write_doc(self, key, value):
        self.paths[key].write_text(json.dumps(value))

    def inspect(self):
        return self.module.research_context(self.root)

    def assert_unknown(self, key):
        r = self.inspect()
        self.assertEqual(r["artifacts"][key], "UNKNOWN_OR_INVALID")
        self.assertEqual(r["disposition"], "HOLD_RESEARCH_CONTEXT_UNKNOWN")
        self.assertEqual(r["authority_effect"], "NONE")

    def test_complete_local_context_is_never_admission(self):
        r = self.inspect()
        self.assertEqual(r["disposition"], "LOCAL_LOCATORS_CONSISTENT_REVIEW_REQUIRED")
        self.assertEqual((r["dag_nodes"], r["dag_edges"], r["ledger_reported_entries"]), (2, 1, 1))
        self.assertEqual(r["admission"], "NOT_VERIFIED")
        self.assertEqual(r["authority_effect"], "NONE")
        self.assertEqual(r["live_source_freshness"], "NOT_VERIFIED")
        self.assertEqual(r["external_coverage"], "NOT_INSPECTED")

    def test_unmounted_context_is_unknown(self):
        r = self.module.research_context(None)
        self.assertEqual(r["disposition"], "HOLD_RESEARCH_CONTEXT_UNKNOWN")
        self.assertIsNone(r["dag_nodes"])
        self.assertTrue(all(s == "UNKNOWN" for s in r["artifacts"].values()))

    def test_missing_ledger_is_unknown(self):
        self.paths["ledger"].unlink()
        self.assert_unknown("ledger")

    def test_atlas_hash_mismatch_is_unknown(self):
        self.paths["atlas"].write_bytes(b"substituted")
        self.assert_unknown("atlas")

    def test_checkpoint_hash_mismatch_is_unknown(self):
        self.paths["checkpoint"].write_text("stale or modified")
        self.assert_unknown("checkpoint")

    def test_duplicate_manifest_entry_is_unknown(self):
        p = self.root / "SHA256SUMS"
        p.write_text(p.read_text() * 2)
        self.assert_unknown("checkpoint")

    def test_duplicate_json_key_is_unknown(self):
        self.paths["handoff"].write_text('{"schema":"x","schema":"AEGIS_QUANTUM_CLAUDE_HANDOFF_V1","files":[]}')
        self.assert_unknown("handoff")

    def test_duplicate_handoff_artifact_is_unknown(self):
        self.handoff["files"] *= 2
        self.write_doc("handoff", self.handoff)
        self.assert_unknown("handoff")

    def test_simulation_cannot_promote_empirical_authority(self):
        self.ledger["policy"]["simulation_is_physical_evidence"] = True
        self.write_doc("ledger", self.ledger)
        self.assert_unknown("ledger")

    def test_dag_with_authority_is_unknown(self):
        self.dag["authority_effect"] = "GRANTED"
        self.write_doc("dag", self.dag)
        self.assert_unknown("dag")

    def test_dag_with_dangling_edge_is_unknown(self):
        self.dag["edges"][0]["target"] = "MISSING"
        self.write_doc("dag", self.dag)
        self.assert_unknown("dag")

    def test_cyclic_dag_is_unknown(self):
        self.dag["edges"].append({"id": "ba", "source": "B", "target": "A"})
        self.write_doc("dag", self.dag)
        self.assert_unknown("dag")

    def test_symlink_is_unknown(self):
        target = self.root / "unrelated-private.txt"
        target.write_bytes(self.paths["ledger"].read_bytes())
        self.paths["ledger"].unlink()
        self.paths["ledger"].symlink_to(target)
        self.assert_unknown("ledger")

    def test_size_bound_is_unknown(self):
        self.paths["dag"].write_bytes(b"x" * (self.module.CONTEXT_LIMIT + 1))
        self.assert_unknown("dag")

    def test_restart_rereads_bytes_without_cache_or_writes(self):
        before = {p.name: p.read_bytes() for p in self.root.iterdir()}
        a, b = self.inspect(), self.inspect()
        self.assertEqual(a, b)
        self.assertEqual(before, {p.name: p.read_bytes() for p in self.root.iterdir()})
        self.paths["checkpoint"].write_text("changed after first session")
        self.assert_unknown("checkpoint")

    def test_session_start_subprocess_injects_only_bounded_status(self):
        import os
        env = dict(os.environ, AEGIS_RESEARCH_CONTEXT_DIR=str(self.root))
        script = str(Path(__file__).with_name("asset_inventory.py"))
        p = subprocess.run([sys.executable, script, "--session-start"], env=env,
                           capture_output=True, text=True, timeout=10, check=True)
        hook = json.loads(p.stdout)["hookSpecificOutput"]
        self.assertEqual(hook["hookEventName"], "SessionStart")
        self.assertIn("LOCAL_LOCATORS_CONSISTENT_REVIEW_REQUIRED", hook["additionalContext"])
        self.assertNotIn("CANARY_DO_NOT_EMIT", p.stdout)
        self.assertNotIn(str(self.root), p.stdout)
        self.assertLess(len(p.stdout), 4096)
        self.assertEqual(p.stderr, "")

    def test_session_start_without_mount_has_explicit_hold(self):
        import os
        env = dict(os.environ)
        env.pop("AEGIS_RESEARCH_CONTEXT_DIR", None)
        script = str(Path(__file__).with_name("asset_inventory.py"))
        p = subprocess.run([sys.executable, script, "--session-start"], env=env,
                           capture_output=True, text=True, timeout=10, check=True)
        self.assertIn("HOLD_RESEARCH_CONTEXT_UNKNOWN", json.loads(p.stdout)["hookSpecificOutput"]["additionalContext"])



if __name__ == "__main__":
    unittest.main()

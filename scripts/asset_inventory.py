#!/usr/bin/env python3
"""Advisory, offline AEGIS estate census at a pinned local Git HEAD.

The result proves Git-tree membership only. It does NOT execute/read external
connectors, prove deployed capabilities, prove that an agent reused an asset,
or establish superiority. No network, shell, file writes, or elevated authority.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
from pathlib import Path

SCHEMA = "aegis.asset-inventory/1"
MAX_FILES = 200_000
MAX_TREE_BYTES = 24_000_000
ANCHORS = (
    "AGENTS.md", "ASSETS.md", "REPO_MAP.md", "INDEX.md",
    "sovereign-omega-v2/ARTIFACT_REGISTRY.md",
    "sovereign-omega-v2/AGENTS.md", "agents/agent_registry.json",
    "harness/skill_tree.json", "scripts/agent_context.py",
)
EXTERNAL = ("google_drive", "library", "private_repositories", "other_branches",
            "datasets_not_in_git", "live_deployments", "research_publishers",
            "human_expertise")
TOKENS = re.compile(r"[a-z0-9]{3,}")
SUFFIXES = {
    "code": (".py", ".rs", ".ts", ".tsx", ".js", ".go", ".swift", ".sh"),
    "proofs": (".lean", ".v", ".rocq"),
    "datasets": (".csv", ".parquet", ".jsonl", ".arrow", ".sqlite"),
    "media_design": (".png", ".jpg", ".jpeg", ".svg", ".fig", ".mp4", ".webp", ".blend"),
    "documentation": (".md", ".pdf", ".docx", ".pptx", ".txt"),
}
PATH_GROUPS = {
    "agents": ("agents/", "harness/", "paperclip/"),
    "memory": ("memory/", "knowledge/", "research/", "sovereign-omega-v2/research/"),
    "security": ("security/", "alignment/", "sovereign-guard/"),
    "operations": (".github/workflows/", "supabase/", "terraform/", "vertex/"),
    "business": ("hub/", "content-calendar/", "enterprise/"),
    "science": ("genomics/", "formal/", "AegisRH/"),
    "user_experience": ("studio/", "cockpit/", "tactical/", "clients/"),
    "tests": ("test/", "tests/", "sovereign-omega-v2/test/", "agents/tests/"),
}


def git(root: Path, *args: str, timeout: int = 20) -> bytes:
    p = subprocess.run(["git", "-C", str(root), *args], stdout=subprocess.PIPE,
                       stderr=subprocess.PIPE, timeout=timeout, check=False)
    if p.returncode:
        raise ValueError("git " + args[0] + " failed: " +
                         p.stderr.decode("utf-8", "replace")[:160])
    return p.stdout


def classify(path: str) -> list[str]:
    p = path.lower()
    labels = [category for category, suffixes in SUFFIXES.items()
              if p.endswith(suffixes)]
    labels += [category for category, prefixes in PATH_GROUPS.items()
               if p.startswith(prefixes) or "/" + category + "/" in p]
    if "/test" in p or p.startswith("test"):
        labels.append("tests")
    return sorted(set(labels or ["other"]))


def inventory(root: Path, task: str, limit: int = 20) -> dict:
    if not isinstance(task, str) or not task.strip() or len(task) > 1000:
        raise ValueError("task must contain 1..1000 nonblank characters")
    if not 1 <= limit <= 100:
        raise ValueError("limit must be between 1 and 100")
    head = git(root, "rev-parse", "--verify", "HEAD^{commit}").decode().strip()
    if not re.fullmatch(r"[0-9a-f]{40}|[0-9a-f]{64}", head):
        raise ValueError("Git HEAD identity unverified")
    raw = git(root, "ls-tree", "-r", "-z", "--name-only", head)
    if len(raw) > MAX_TREE_BYTES:
        raise ValueError("Git tree exceeds inventory byte bound")
    names = raw.split(b"\0")
    if names[-1] != b"":
        raise ValueError("Git inventory truncated")
    paths = [p.decode("utf-8", "strict") for p in names[:-1]]
    if len(paths) > MAX_FILES or len(paths) != len(set(paths)):
        raise ValueError("Invalid or oversized Git inventory")
    present = set(paths)
    counts: dict[str, int] = {}
    for path in paths:
        for label in classify(path):
            counts[label] = counts.get(label, 0) + 1
    anchors = {key: {"state": "PRESENT_IN_GIT_HEAD" if key in present else "ABSENT_FROM_GIT_HEAD"}
               for key in ANCHORS}
    for key in ANCHORS:
        if key in present:
            payload = git(root, "show", f"{head}:{key}", timeout=10)
            anchors[key]["sha256"] = hashlib.sha256(payload).hexdigest()
    registry = {"state": "UNKNOWN", "declared_roles": None, "runtime_tested": False}
    if "agents/agent_registry.json" in present:
        try:
            data = json.loads(git(root, "show", f"{head}:agents/agent_registry.json"))
            if isinstance(data, dict) and all(isinstance(k, str) and isinstance(v, str)
                                              for k, v in data.items()):
                registry = {"state": "DECLARED_ONLY", "declared_roles": len(data),
                            "runtime_tested": False}
            else:
                registry["state"] = "INVALID_REGISTRY_SCHEMA"
        except (ValueError, UnicodeError):
            registry["state"] = "INVALID_REGISTRY_JSON"
    words = set(TOKENS.findall(task.lower()))
    candidates = []
    for path in paths:
        segments = set(TOKENS.findall(path.lower()))
        overlap = len(words & segments)
        if overlap:
            candidates.append((-overlap, path))
    candidates.sort()
    dirty = bool(git(root, "status", "--porcelain", "--untracked-files=no"))
    return {
        "schema": SCHEMA, "source": {"kind": "LOCAL_GIT_TREE", "head": head,
                                      "tracked_files": len(paths), "dirty_worktree_excluded": dirty},
        "task": task, "modalities": dict(sorted(counts.items())), "anchors": anchors,
        "agent_registry": registry,
        "candidate_paths": [{"path": p, "labels": classify(p),
                             "state": "NAME_MATCH_NOT_CONTENT_REVIEWED"}
                            for _, p in candidates[:limit]],
        "candidate_search": "PATH_TOKENS_ONLY_NOT_SEMANTIC_RECALL",
        "external_coverage": {kind: "NOT_INSPECTED" for kind in EXTERNAL},
        "reuse_status": "NOT_VERIFIED", "standard_conformance": "NOT_VERIFIED",
        "external_benchmark": "NOT_RUN", "world_best": "NOT_ESTABLISHED",
        "authority_effect": "NONE", "disposition": "LOCAL_GIT_HEAD_ONLY",
    }


# These are existing private handoff artifacts, not a second corpus registry.
# Only an explicitly mounted, authorized directory is read. Never emit its
# path, arbitrary strings, documents, identifiers, or raw hashes to hook logs.
CONTEXT_ENV = "AEGIS_RESEARCH_CONTEXT_DIR"
CONTEXT_FILES = {
    "handoff": "CLAUDE_HANDOFF.json",
    "ledger": "AEGIS_QUANTUM_RAW_BYTES_VERIFIED_LEDGER_V1.json",
    "dag": "AEGIS_QUANTUM_DAG_V1.json",
    "atlas": "AEGIS_QUANTUM_FRONTIER_EVIDENCE_ATLAS_V1.zip",
    "checkpoint": "PROBOJ.md",
}
CONTEXT_LIMIT = 2 * 1024 * 1024
CONTEXT_ROUTE = (
    "Research continuity: use the existing CORPUS_MINDMAP, Canonical Timeline, "
    "Unified Enterprise Control Index, Claims and Evidence Verification Registry, "
    "Secure Cross-Provider Handoff, Quantum Frontier RAW VERIFIED handoff and "
    "current PROBOJ before proposing new research. The shared handoff locates "
    "the authorized Drive/Library sources. When the private "
    "AEGIS_RESEARCH_CONTEXT_DIR is mounted, read its PROBOJ.md and relevant "
    "handoff records; otherwise use the authorized connector by source title. "
    "Check exact current source/receipt identity; preserve prior falsifiers. "
    "Missing access is UNKNOWN, not proof of absence. No automatic admission, "
    "scientific promotion, permission or action authority."
)


def _context_bytes(root: Path, name: str) -> bytes:
    # Fixed basenames only. Non-regular files (including FIFO and symlinks)
    # cannot block startup or redirect the read to unrelated private files.
    import os
    import stat
    if name not in (*CONTEXT_FILES.values(), "SHA256SUMS"):
        raise ValueError("unknown context artifact")
    path = root / name
    if path.is_symlink() or not path.is_file():
        raise ValueError("context artifact unavailable")
    fd = os.open(path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)
                 | getattr(os, "O_NONBLOCK", 0))
    with os.fdopen(fd, "rb") as stream:
        info = os.fstat(stream.fileno())
        if not stat.S_ISREG(info.st_mode) or not 0 < info.st_size <= CONTEXT_LIMIT:
            raise ValueError("context artifact outside bounds")
        raw = stream.read(CONTEXT_LIMIT + 1)
    if len(raw) != info.st_size or len(raw) > CONTEXT_LIMIT:
        raise ValueError("context artifact changed or exceeds bound")
    return raw


def _context_json(raw: bytes, schema_key: str, schema: str) -> dict:
    # The existing shared-state audit has the same strict JSON policy.
    from shared_state_audit import _reject_duplicate_keys, _reject_constant
    doc = json.loads(raw, object_pairs_hook=_reject_duplicate_keys,
                     parse_constant=_reject_constant)
    if not isinstance(doc, dict) or doc.get(schema_key) != schema:
        raise ValueError("unknown context schema")
    return doc


def research_context(root: Path | None) -> dict:
    """Inspect local locator bytes; never interpret stored claims as verified.

    The handoff/manifest hashes are consistency checks, not trusted signatures.
    No external connector was searched, no document was admitted to memory,
    and no action is authorized by this receipt. An unmounted directory is
    UNKNOWN. Keep the entire raw corpus out of automatically injected context.
    """
    out = {"authority_effect": "NONE", "admission": "NOT_VERIFIED",
           "live_source_freshness": "NOT_VERIFIED", "external_coverage": "NOT_INSPECTED",
           "disposition": "HOLD_RESEARCH_CONTEXT_UNKNOWN",
           "artifacts": {name: "UNKNOWN" for name in CONTEXT_FILES},
           "handoff_entries": None, "ledger_reported_entries": None,
           "dag_nodes": None, "dag_edges": None}
    if root is None:
        return out
    errors = (OSError, ValueError, TypeError, KeyError, UnicodeError, RecursionError)
    handoff = None
    try:
        h = _context_json(_context_bytes(root, CONTEXT_FILES["handoff"]),
                          "schema", "AEGIS_QUANTUM_CLAUDE_HANDOFF_V1")
        rows = h["files"]
        if (not isinstance(rows, list) or not 0 < len(rows) <= 1000
                or not all(isinstance(r, dict) and isinstance(r.get("file"), str)
                           and re.fullmatch(r"[0-9a-f]{64}", r.get("sha256", ""))
                           for r in rows)
                or len({r["file"] for r in rows}) != len(rows)):
            raise ValueError("invalid handoff entries")
        handoff = {r["file"]: r["sha256"] for r in rows}
        out["handoff_entries"] = len(rows)
        out["artifacts"]["handoff"] = "HISTORICAL_LOCATOR_PARSED"
    except errors:
        out["artifacts"]["handoff"] = "UNKNOWN_OR_INVALID"
    try:
        if handoff is None:
            raise ValueError("missing handoff")
        name = CONTEXT_FILES["atlas"]
        if hashlib.sha256(_context_bytes(root, name)).hexdigest() != handoff[name]:
            raise ValueError("atlas mismatch")
        out["artifacts"]["atlas"] = "LOCAL_HASH_MATCH_TO_HANDOFF"
    except errors:
        out["artifacts"]["atlas"] = "UNKNOWN_OR_INVALID"
    try:
        ledger = _context_json(_context_bytes(root, CONTEXT_FILES["ledger"]),
                               "schema", "AEGIS_QUANTUM_RAW_BYTES_VERIFIED_LEDGER_V1")
        policy, rows = ledger["policy"], ledger["verified"]
        if (policy["simulation_is_physical_evidence"] is not False
                or policy["hardware_qpu_claimed"] is not False
                or not isinstance(rows, list) or not 0 < len(rows) <= 1000
                or not all(isinstance(r, dict) and isinstance(r.get("id"), str)
                           and isinstance(r.get("ceiling"), str) for r in rows)
                or len({r["id"] for r in rows}) != len(rows)):
            raise ValueError("invalid ledger")
        out["ledger_reported_entries"] = len(rows)
        out["artifacts"]["ledger"] = "HISTORICAL_CLAIM_LOCATOR_PARSED"
    except errors:
        out["artifacts"]["ledger"] = "UNKNOWN_OR_INVALID"
    try:
        dag = _context_json(_context_bytes(root, CONTEXT_FILES["dag"]),
                            "schema_version", "AEGIS_QUANTUM_DAG_V1")
        nodes, edges = dag["nodes"], dag["edges"]
        if (dag["document_status"] != "CANDIDATE" or dag["authority_effect"] != "NONE"
                or not isinstance(nodes, list) or not isinstance(edges, list)
                or not 0 < len(nodes) <= 10000 or len(edges) > 20000):
            raise ValueError("invalid DAG")
        ids = {n["id"] for n in nodes}
        edge_ids = {e["id"] for e in edges}
        if (not all(isinstance(n, str) for n in ids | edge_ids)
                or len(ids) != len(nodes) or len(edge_ids) != len(edges)):
            raise ValueError("duplicate DAG identity")
        successors = {n: [] for n in ids}
        indegree = dict.fromkeys(ids, 0)
        for e in edges:
            a, b = e["source"], e["target"]
            if a not in ids or b not in ids:
                raise ValueError("missing DAG endpoint")
            successors[a].append(b)
            indegree[b] += 1
        ready = [n for n in ids if indegree[n] == 0]
        visited = 0
        while ready:
            n = ready.pop()
            visited += 1
            for b in successors[n]:
                indegree[b] -= 1
                if indegree[b] == 0:
                    ready.append(b)
        if visited != len(ids):
            raise ValueError("cyclic DAG")
        out["dag_nodes"], out["dag_edges"] = len(nodes), len(edges)
        out["artifacts"]["dag"] = "HISTORICAL_CANDIDATE_DAG_PARSED"
    except errors:
        out["artifacts"]["dag"] = "UNKNOWN_OR_INVALID"
    try:
        manifest = _context_bytes(root, "SHA256SUMS").decode("utf-8")
        hashes = re.findall(r"(?m)^([0-9a-f]{64}) [ *]PROBOJ\.md$", manifest)
        payload = _context_bytes(root, CONTEXT_FILES["checkpoint"])
        payload.decode("utf-8")  # Reject malformed text, never inject its contents.
        if len(hashes) != 1 or hashlib.sha256(payload).hexdigest() != hashes[0]:
            raise ValueError("checkpoint mismatch")
        out["artifacts"]["checkpoint"] = "LOCAL_HASH_MATCH_TO_MANIFEST"
    except errors:
        out["artifacts"]["checkpoint"] = "UNKNOWN_OR_INVALID"
    if all(not state.startswith("UNKNOWN") for state in out["artifacts"].values()):
        out["disposition"] = "LOCAL_LOCATORS_CONSISTENT_REVIEW_REQUIRED"
    return out


def research_context_output(*, hook: bool = False) -> dict:
    import os
    path = os.environ.get(CONTEXT_ENV)
    receipt = research_context(Path(path) if path else None)
    if not hook:
        return receipt
    return {"hookSpecificOutput": {"hookEventName": "SessionStart",
            "additionalContext": CONTEXT_ROUTE + "\nLocal orientation: " +
            json.dumps(receipt, sort_keys=True)}}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("task", nargs="?")
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--research-context", action="store_true")
    modes.add_argument("--session-start", action="store_true")
    parser.add_argument("--root", type=Path, default=Path("."))
    parser.add_argument("--limit", type=int, default=20)
    args = parser.parse_args()
    if args.research_context or args.session_start:
        if args.task is not None:
            parser.error("research orientation does not accept a task")
        print(json.dumps(research_context_output(hook=args.session_start), sort_keys=True))
        return 0
    if args.task is None:
        parser.error("task is required for inventory")
    try:
        receipt = inventory(args.root.resolve(), args.task, args.limit)
    except (ValueError, OSError, subprocess.TimeoutExpired) as exc:
        print(json.dumps({"schema": SCHEMA, "disposition": "INVENTORY_FAILED",
                          "reason": str(exc), "authority_effect": "NONE"}, sort_keys=True))
        return 2
    print(json.dumps(receipt, ensure_ascii=False, sort_keys=True, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

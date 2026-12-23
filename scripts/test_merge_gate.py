from __future__ import annotations

import copy
import json
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import merge_gate as mg  # noqa: E402

H = "a" * 40
BASE = {
    "repo": "Aegis-Omega/AEGIS-OMEGA", "number": 7, "base": "main", "draft": False,
    "head_sha": H, "live_head_sha": H, "mergeable": True, "unresolved_threads": 0,
    "changes_requested": 0, "statuses": [{"context": "ci/x", "state": "success"}],
    "files": ["docs/notes.md", "packages/aegis-py/aegis/x.py"],
    "checks": [{"name": n, "head_sha": H, "conclusion": "success", "app_id": 15368} for n in
               ("aegis / automaton-3", "aegis / automaton-2", "Body cites current head", "aegis / kernel-one",
                "scan-pr / osv-scan", "Main branch enforcement")],
}


def ev(**over):
    pr = copy.deepcopy(BASE)
    pr.update(over)
    return mg.evaluate(pr)


def test_clean_pr_is_admitted():
    assert ev()["outcome"] == "ADMIT"


def test_stale_check_is_not_a_pass():
    r = ev(checks=[{**c, "head_sha": "b" * 40} for c in BASE["checks"]])
    assert r["outcome"] == "DENY" and "NO_CHECKS_ON_EXACT_HEAD" in r["reasons"]


def test_failing_check_denies_even_next_to_a_green_one():
    r = ev(checks=BASE["checks"] + [{"name": "lint", "head_sha": H, "conclusion": "failure"}])
    assert r["outcome"] == "DENY" and "CHECK_NOT_PASSING:lint:failure" in r["reasons"]


def test_head_moved_denies():
    assert "HEAD_MOVED_SINCE_SNAPSHOT" in ev(live_head_sha="c" * 40)["reasons"]


def test_unknowns_fail_closed():
    for key in ("draft", "mergeable", "unresolved_threads", "changes_requested", "statuses"):
        r = ev(**{key: None})
        assert r["outcome"] == "DENY", key


def test_never_merge_lane_and_frozen_paths():
    assert ev(repo="Aegis-Omega/formal-conjectures", number=92)["outcome"] == "DENY"
    # GitHub repo names are case-insensitive: another spelling must not bypass the lane.
    assert ev(repo="aegis-omega/FORMAL-conjectures", number=92)["outcome"] == "DENY"
    r = ev(files=["sovereign-omega-v2/python/gate.py"])
    assert r["outcome"] == "DENY" and r["reasons"][0].startswith("FROZEN_PATH")


def test_authority_surfaces_need_the_operator_not_a_keyword():
    for path in (".github/workflows/ci.yml", "supabase/migrations/001.sql", "AGENTS.md",
                 "harness/policies/merge-policy.v1.json", "packages/shared/lib/access.ts",
                 "supabase/functions/verify-stripe/index.ts", "supabase/functions/github-sponsors/index.ts",
                 "supabase/functions/_shared/jwt.ts", "supabase/functions/verify-paypal/index.ts"):
        r = ev(files=["docs/a.md", path])
        assert r["outcome"] == "NEEDS_OPERATOR", path


def test_required_check_missing_denies():
    r = ev(checks=BASE["checks"][:3])
    assert r["outcome"] == "DENY" and "REQUIRED_CHECK_MISSING:Main branch enforcement" in r["reasons"]


def test_deny_beats_needs_operator():
    r = ev(files=[".github/workflows/ci.yml"], draft=True)
    assert r["outcome"] == "DENY"


def test_cli_exit_codes():
    def run(snap):
        return subprocess.run([sys.executable, str(Path(mg.__file__))], input=json.dumps(snap),
                              capture_output=True, text=True).returncode
    assert run(BASE) == 0
    assert run({**BASE, "files": ["AGENTS.md"]}) == 10
    assert run({**BASE, "draft": True}) == 11
    assert subprocess.run([sys.executable, str(Path(mg.__file__))], input="not json",
                          capture_output=True, text=True).returncode == 2


def test_gate_cannot_admit_a_change_to_itself():
    for f in ("scripts/merge_gate.py", "harness/policies/merge-policy.v1.json", ".claude/settings.json"):
        r = ev(files=["docs/notes.md", f])
        assert r["outcome"] == "NEEDS_OPERATOR" and f"OPERATOR_SURFACE:{f}" in r["reasons"]


def test_snapshot_reads_every_page_of_check_runs(monkeypatch):
    calls = []

    def fake(*args):
        calls.append(args)
        url = args[-1]
        if url.endswith("/files?per_page=100"):
            return [[{"filename": "docs/a.md"}], [{"filename": "docs/b.md"}]]
        if "/status?" in url:
            return [{"total_count": 0, "statuses": []}]
        if "/reviews?" in url:
            return [[]]
        if "/check-runs" in url:
            run = {"name": "lint", "head_sha": H, "conclusion": "failure"}
            ok = {"name": "x", "head_sha": H, "conclusion": "success"}
            return [{"total_count": 31, "check_runs": [ok] * 30}, {"total_count": 31, "check_runs": [run]}]
        if url.endswith("/pulls/7"):
            return {"base": {"ref": "main", "sha": "b" * 40, "repo": {"full_name": "Aegis-Omega/AEGIS-OMEGA"}}, "draft": False, "head": {"sha": H}, "mergeable": True, "changed_files": 2}
        raise RuntimeError("no threads in this test")

    monkeypatch.setattr(mg, "_gh", fake)
    snap = mg.snapshot_from_gh("Aegis-Omega/AEGIS-OMEGA", 7)
    assert snap["files"] == ["docs/a.md", "docs/b.md"] and len(snap["checks"]) == 31
    assert "CHECK_NOT_PASSING:lint:failure" in mg.evaluate(snap)["reasons"]


def test_failing_or_pending_commit_status_denies():
    for state in ("failure", "error", "pending"):
        r = ev(statuses=[{"context": "ci/x", "state": state}])
        assert r["outcome"] == "DENY" and f"STATUS_NOT_PASSING:ci/x:{state}" in r["reasons"]


def test_requested_changes_deny():
    assert "CHANGES_REQUESTED:1" in ev(changes_requested=1)["reasons"]


def test_package_manifests_need_the_operator():
    for path in ("package.json", "package-lock.json", "backend/package.json"):
        assert ev(files=[path])["outcome"] == "NEEDS_OPERATOR", path


def test_snapshot_reads_statuses_and_the_latest_review_verdicts(monkeypatch):
    base = _fake_gh([{"filename": "docs/a.md"}], {None: {"nodes": [], "pageInfo": {"hasNextPage": False}}})
    reviews = [{"user": {"login": u}, "state": s} for u, s in (
        ("a", "CHANGES_REQUESTED"), ("a", "COMMENTED"), ("b", "CHANGES_REQUESTED"), ("b", "APPROVED"))]

    def fake(*args):
        if "/reviews" in args[-1]:
            return [reviews]
        if "/status?" in args[-1]:
            return [{"total_count": 1, "statuses": [{"context": "ci/x", "state": "failure"}]}]
        return base(*args)

    monkeypatch.setattr(mg, "_gh", fake)
    snap = mg.snapshot_from_gh("Aegis-Omega/AEGIS-OMEGA", 7)
    assert snap["changes_requested"] == 1 and snap["statuses"] == [{"context": "ci/x", "state": "failure"}]


def _fake_gh(files, threads_pages):
    def fake(*args):
        url = args[-1]
        if args[:2] == ("api", "graphql"):
            cursor = next((a[2:] for a in args if a.startswith("c=")), None)
            return {"data": {"repository": {"pullRequest": {"reviewThreads": threads_pages[cursor]}}}}
        if url.endswith("/files?per_page=100"):
            return [files]
        if "/status?" in url:
            return [{"total_count": 0, "statuses": []}]
        if "/reviews?" in url:
            return [[]]
        if "/check-runs" in url:
            return [{"total_count": 0, "check_runs": []}]
        if url.endswith("/pulls/7"):
            return {"base": {"ref": "main", "sha": "b" * 40, "repo": {"full_name": "Aegis-Omega/AEGIS-OMEGA"}}, "draft": False, "head": {"sha": H}, "mergeable": True, "changed_files": len(files)}
        raise RuntimeError(url)
    return fake


def test_snapshot_counts_unresolved_threads_on_every_page(monkeypatch):
    pages = {None: {"nodes": [{"isResolved": True}] * 100, "pageInfo": {"hasNextPage": True, "endCursor": "p2"}},
             "p2": {"nodes": [{"isResolved": False}], "pageInfo": {"hasNextPage": False, "endCursor": None}}}
    monkeypatch.setattr(mg, "_gh", _fake_gh([{"filename": "docs/a.md"}], pages))
    assert mg.snapshot_from_gh("Aegis-Omega/AEGIS-OMEGA", 7)["unresolved_threads"] == 1


def test_rename_away_from_frozen_path_is_still_gated(monkeypatch):
    done = {None: {"nodes": [], "pageInfo": {"hasNextPage": False, "endCursor": None}}}
    files = [{"filename": "sovereign-omega-v2/python/gate_old.py",
              "previous_filename": "sovereign-omega-v2/python/gate.py", "status": "renamed"}]
    monkeypatch.setattr(mg, "_gh", _fake_gh(files, done))
    snap = mg.snapshot_from_gh("Aegis-Omega/AEGIS-OMEGA", 7)
    assert "sovereign-omega-v2/python/gate.py" in snap["files"]
    assert "FROZEN_PATH:sovereign-omega-v2/python/gate.py" in mg.evaluate(snap)["reasons"]


def test_snapshot_uses_the_canonical_repo_name(monkeypatch):
    done = {None: {"nodes": [], "pageInfo": {"hasNextPage": False, "endCursor": None}}}
    monkeypatch.setattr(mg, "_gh", _fake_gh([{"filename": "docs/a.md"}], done))
    assert mg.snapshot_from_gh("aegis-omega/aegis-omega", 7)["repo"] == "Aegis-Omega/AEGIS-OMEGA"


def test_skipped_or_neutral_required_check_is_not_a_pass():
    for verdict in ("skipped", "neutral"):
        checks = [dict(c, conclusion=verdict) for c in BASE["checks"]]
        out = ev(checks=checks)
        assert out["outcome"] == "DENY" and "REQUIRED_CHECK_MISSING:aegis / automaton-3" in out["reasons"]


def test_optional_skipped_check_does_not_deny():
    extra = {"name": "optional", "head_sha": H, "conclusion": "skipped"}
    assert ev(checks=BASE["checks"] + [extra])["outcome"] == "ADMIT"


def test_truncated_file_list_is_refused(monkeypatch):
    fake = _fake_gh([{"filename": "docs/a.md"}], {None: {"nodes": [], "pageInfo": {"hasNextPage": False}}})

    def short(*args):
        out = fake(*args)
        if args[-1].endswith("/pulls/7"):
            out["changed_files"] = 3001
        return out
    monkeypatch.setattr(mg, "_gh", short)
    with pytest.raises(RuntimeError, match="file list incomplete"):
        mg.snapshot_from_gh("Aegis-Omega/AEGIS-OMEGA", 7)


def test_cloud_build_configs_need_the_operator():
    for f in ("sovereign-omega-v2/cloudbuild.yaml", "hub/cloudbuild.yaml"):
        assert ev(files=[f])["outcome"] == "NEEDS_OPERATOR"


def test_nested_claude_configs_need_the_operator():
    for f in ("sovereign-omega-v2/.claude/settings.json",
              "sovereign-omega-v2/.claude/hooks/block-frozen-writes.sh"):
        assert ev(files=[f])["outcome"] == "NEEDS_OPERATOR"


def test_deploy_build_inputs_need_the_operator():
    for f in ("sovereign-omega-v2/Dockerfile", "sovereign-omega-v2/Dockerfile.repro",
              "vertex/hub.Dockerfile", ".dockerignore", "hub/vercel.json",
              "docker-compose.yml"):
        assert ev(files=[f])["outcome"] == "NEEDS_OPERATOR", f


def test_authority_evaluator_needs_the_operator():
    assert ev(files=["harness/sdk/sovereign_execution.py"])["outcome"] == "NEEDS_OPERATOR"


def test_every_script_a_workflow_runs_needs_the_operator():
    import glob
    import re
    root = Path(__file__).resolve().parent.parent
    refs = set()
    for f in glob.glob(str(root / ".github" / "workflows" / "*.y*ml")):
        refs |= set(re.findall(r"scripts/[A-Za-z0-9_./-]+\.(?:py|sh|mjs|js|ts)", Path(f).read_text()))
    assert refs
    loose = sorted(r for r in refs if ev(files=[r])["outcome"] != "NEEDS_OPERATOR")
    assert loose == []


def test_every_caller_of_the_authority_client_needs_the_operator():
    import re
    root = Path(__file__).resolve().parent.parent
    callers = {"harness/sdk/authority_client.py", "harness/sdk/skill_authority.py"}
    for f in root.rglob("*.py"):
        rel = f.relative_to(root).as_posix()
        if "/tests/" in rel or f.name.startswith("test_") or "node_modules" in rel:
            continue
        if re.search(r"^\s*(from|import)\s+harness\.sdk\.authority_client\b", f.read_text(errors="ignore"), re.M):
            callers.add(rel)
    assert "agents/coordinator.py" in callers
    loose = sorted(c for c in callers if ev(files=[c])["outcome"] != "NEEDS_OPERATOR")
    assert loose == []


def test_every_script_the_deploy_runbooks_run_needs_the_operator():
    import re
    root = Path(__file__).resolve().parent.parent
    refs = set()
    for doc in ("DEPLOY.md", "SECURITY.md"):
        refs |= set(re.findall(r"scripts/[A-Za-z0-9_./-]+\.(?:sh|py|mjs|js|ts)", (root / doc).read_text()))
    deploy_cli = re.compile(r"^(?!\s*(#|echo\b)).*\b(vercel\b.*--prod|wrangler\s+(deploy|publish)|gcloud\s+.*\bdeploy\b)", re.M)
    for f in (root / "scripts").glob("*.sh"):
        if deploy_cli.search(f.read_text(errors="ignore")):
            refs.add(f.relative_to(root).as_posix())
    assert {"scripts/deploy-products.sh", "scripts/prepare-deployment.sh"} <= refs
    loose = sorted(r for r in refs if ev(files=[r])["outcome"] != "NEEDS_OPERATOR")
    assert loose == []


def test_retired_domain_guard_needs_the_operator():
    assert ev(files=["scripts/wire-custom-domain.sh"])["outcome"] == "NEEDS_OPERATOR"


def test_repository_enforcement_policy_needs_the_operator():
    assert ev(files=["security/repository-enforcement-policy.json"])["outcome"] == "NEEDS_OPERATOR"


def test_policy_is_read_from_the_base_commit(monkeypatch):
    import base64
    relaxed = dict(mg.load_policy(), operator_paths=[])
    seen = []

    def fake(*args):
        seen.append(args[-1])
        return {"content": base64.b64encode(json.dumps(relaxed).encode()).decode()}
    monkeypatch.setattr(mg, "_gh", fake)
    assert mg.policy_from_base("Aegis-Omega/AEGIS-OMEGA", "b" * 40)["operator_paths"] == []
    assert seen == ["repos/Aegis-Omega/AEGIS-OMEGA/contents/harness/policies/merge-policy.v1.json?ref=" + "b" * 40]


def test_service_tool_boundary_needs_the_operator():
    """Code in the public service image that runs processes or dispatches model tool calls holds secrets."""
    import re
    root = Path(__file__).resolve().parent.parent
    spawn = re.compile(r"\bsubprocess\b|create_subprocess_|\bos\.(system|exec\w*|spawn\w*)\b|\b(exec|eval)\(")
    tool_dispatch = re.compile(r"^\s*from\s+agents\.tools\s+import\b|^\s*import\s+agents\.tools\b", re.M)
    boundary = {"vertex/serve.py"}
    for top in ("agents", "vertex"):
        for f in (root / top).rglob("*.py"):
            rel = f.relative_to(root).as_posix()
            if "/tests/" in rel or f.name.startswith("test_"):
                continue
            text = f.read_text(errors="ignore")
            if spawn.search(text) or tool_dispatch.search(text):
                boundary.add(rel)
    assert {"agents/tools.py", "agents/tool_runner.py"} <= boundary
    loose = sorted(b for b in boundary if ev(files=[b])["outcome"] != "NEEDS_OPERATOR")
    assert loose == []


def _pr_mode(monkeypatch, base_gate):
    """Wire --pr mode to a fake gh: a clean PR whose base carries `base_gate` (None = no gate on base)."""
    import base64
    snap = copy.deepcopy(BASE)
    snap["base_sha"] = "b" * 40
    monkeypatch.setattr(mg, "snapshot_from_gh", lambda repo, n: snap)
    policy = base64.b64encode(json.dumps(mg.load_policy()).encode()).decode()

    def fake(*args):
        if "merge_gate.py" in args[-1]:
            if base_gate is None:
                raise RuntimeError("HTTP 404: Not Found")
            return {"content": base64.b64encode(base_gate).decode()}
        return {"content": policy}
    monkeypatch.setattr(mg, "_gh", fake)
    ran = []
    monkeypatch.setattr(mg, "run_base_evaluator", lambda code, argv: ran.append(code) or 0)
    return ran


def test_pr_mode_runs_the_base_evaluator_not_the_local_copy(monkeypatch, capsys):
    base_gate = b"# the base commit's gate\n"
    ran = _pr_mode(monkeypatch, base_gate)
    assert mg.main(["merge_gate.py", "--pr", "Aegis-Omega/AEGIS-OMEGA#7"]) == 0
    assert ran == [base_gate] and capsys.readouterr().out == ""


def test_pr_mode_evaluates_locally_only_when_identical_to_base(monkeypatch, capsys):
    ran = _pr_mode(monkeypatch, Path(mg.__file__).read_bytes())
    assert mg.main(["merge_gate.py", "--pr", "Aegis-Omega/AEGIS-OMEGA#7"]) == 0
    assert ran == [] and json.loads(capsys.readouterr().out)["outcome"] == "ADMIT"


def test_pr_mode_without_a_gate_on_base_cannot_admit(monkeypatch, capsys):
    ran = _pr_mode(monkeypatch, None)
    assert mg.main(["merge_gate.py", "--pr", "Aegis-Omega/AEGIS-OMEGA#7"]) == 10
    out = json.loads(capsys.readouterr().out)
    assert ran == [] and out["outcome"] == "NEEDS_OPERATOR" and "EVALUATOR_NOT_ON_BASE" in out["reasons"]


def test_base_evaluator_really_replaces_the_local_copy(tmp_path):
    stub = b"import sys\nprint('BASE', sys.argv[1:])\nraise SystemExit(11)\n"
    assert mg.run_base_evaluator(stub, ["merge_gate.py", "--pr", "o/r#1"]) == 11


def test_registries_the_authority_code_reads_need_the_operator():
    """Data an authority module decides from is authority too: a PR must not rewrite the evidence that admits it."""
    import re
    root = Path(__file__).resolve().parent.parent
    policy = mg.load_policy()
    authority = [p for p in policy["operator_paths"] if p.endswith(".py") and "*" not in p and (root / p).is_file()]
    harness_files = {f.name: f.relative_to(root).as_posix() for f in (root / "harness").rglob("*")
                     if f.suffix in (".json", ".yaml", ".yml")}
    data = set()
    for mod in authority:
        for lit in re.findall(r"[\"']([A-Za-z0-9_./-]+\.(?:json|ya?ml))[\"']", (root / mod).read_text(errors="ignore")):
            if lit.startswith("harness/"):
                data.add(lit)
            elif "/" not in lit and lit in harness_files:
                data.add(harness_files[lit])
    assert "harness/skill_tree.json" in data
    loose = sorted(d for d in data if ev(files=[d])["outcome"] != "NEEDS_OPERATOR")
    assert loose == []


def test_bootstrap_without_gate_or_policy_on_base_needs_the_operator(monkeypatch, capsys):
    snap = copy.deepcopy(BASE)
    snap["base_sha"] = "b" * 40
    monkeypatch.setattr(mg, "snapshot_from_gh", lambda repo, n: snap)

    def gh_404(*args):
        raise RuntimeError("gh: Not Found (HTTP 404)")
    monkeypatch.setattr(mg, "_gh", gh_404)
    assert mg.main(["merge_gate.py", "--pr", "Aegis-Omega/AEGIS-OMEGA#7"]) == 10
    out = json.loads(capsys.readouterr().out)
    assert out["outcome"] == "NEEDS_OPERATOR" and "EVALUATOR_NOT_ON_BASE" in out["reasons"]


def test_bootstrap_still_denies_a_failing_pr(monkeypatch, capsys):
    snap = copy.deepcopy(BASE)
    snap["base_sha"], snap["draft"] = "b" * 40, True
    monkeypatch.setattr(mg, "snapshot_from_gh", lambda repo, n: snap)
    monkeypatch.setattr(mg, "_gh", lambda *a: (_ for _ in ()).throw(RuntimeError("HTTP 404")))
    assert mg.main(["merge_gate.py", "--pr", "Aegis-Omega/AEGIS-OMEGA#7"]) == 11


def test_every_enforcer_of_an_authority_decision_needs_the_operator():
    """Any source, in any language, that calls an authority evaluator decides whether an effect runs."""
    import re
    root = Path(__file__).resolve().parent.parent
    calls = re.compile(r"automaton3-authority\.py|harness\.sdk\.authority_client|\bAuthorityEvaluator\b")
    skip = ("node_modules", "/tests/", "/test/", ".test.", "/test_", "/dist/", "/build/")
    enforcers = set()
    for f in root.rglob("*"):
        if f.suffix not in (".py", ".ts", ".tsx", ".js", ".mjs", ".cjs") or not f.is_file():
            continue
        rel = f.relative_to(root).as_posix()
        if any(s in "/" + rel for s in skip) or f.name.startswith("test"):
            continue
        if calls.search(f.read_text(errors="ignore")):
            enforcers.add(rel)
    assert "sovereign-omega-v2/mcp-server/src/index.ts" in enforcers
    loose = sorted(e for e in enforcers if ev(files=[e])["outcome"] != "NEEDS_OPERATOR")
    assert loose == []


def _secret_bearing_images(root):
    """(dockerfile, context) for every deploy config that hands the service server-side secrets."""
    import re
    images = []
    for cfg in sorted(root.rglob("*cloudbuild.yaml")):
        text = cfg.read_text()
        if "--set-secrets" not in text:
            continue
        build = text.split("- build", 1)[1].split("- name:", 1)[0]
        args = [a.strip("'\"") for a in re.findall(r"^\s*-\s+(\S+)\s*$", build, re.M)]
        context = args[-1].rstrip("/")
        dockerfile = args[args.index("-f") + 1] if "-f" in args else f"{context}/Dockerfile"
        images.append((dockerfile, context))
    render = root / "render.yaml"
    if render.exists() and "sync: false" in render.read_text():
        text = render.read_text()
        for df, ctx in zip(re.findall(r"dockerfilePath:\s*(\S+)", text), re.findall(r"dockerContext:\s*(\S+)", text)):
            images.append((df.removeprefix("./"), ctx.removeprefix("./").rstrip("/") or "."))
    return images


def test_code_shipped_into_a_secret_bearing_image_needs_the_operator():
    """Whatever a secret-bearing image COPYs runs with those secrets and enforces their auth."""
    import re
    root = Path(__file__).resolve().parent.parent
    images = _secret_bearing_images(root)
    assert ("sovereign-omega-v2/Dockerfile", "sovereign-omega-v2") in images
    assert ("vertex/Dockerfile", ".") in images
    tracked = subprocess.run(["git", "ls-files"], cwd=root, capture_output=True, text=True, check=True).stdout.split()
    shipped = set()
    for dockerfile, context in images:
        for line in (root / dockerfile).read_text().splitlines():
            m = re.match(r"\s*(?:COPY|ADD)\s+(?!--from)(.+)", line)
            if not m:
                continue
            for src in [s for s in m.group(1).split() if not s.startswith("--")][:-1]:
                base = src.rstrip("/").removeprefix("./")
                full = base if context == "." else (f"{context}/{base}" if base not in ("", ".") else context)
                shipped |= {f for f in tracked if f == full or f.startswith(full + "/")}
    assert "sovereign-omega-v2/python/bridge.py" in shipped
    assert "sovereign-omega-v2/python/platform_helpers.py" in shipped
    # Frozen constitutional files are stricter still: DENY.
    loose = sorted(f for f in shipped if ev(files=[f])["outcome"] not in ("NEEDS_OPERATOR", "DENY"))
    assert loose == []


def test_every_documented_gate_run_loads_the_gate_from_the_base_branch():
    """A gate run from the PR checkout is the candidate's code; only a copy from main can judge it."""
    import re
    root = Path(__file__).resolve().parent.parent
    tracked = subprocess.run(["git", "ls-files", "*.md"], cwd=root, capture_output=True, text=True, check=True).stdout.split()
    runs, untrusted = 0, []
    for rel in tracked:
        for n, line in enumerate((root / rel).read_text(errors="ignore").splitlines(), 1):
            if re.search(r"merge_gate\.py\"?\s+--pr\b", line):
                runs += 1
                if "git show origin/main:scripts/merge_gate.py" not in line:
                    untrusted.append(f"{rel}:{n}")
    assert runs >= 2  # AGENTS.md and WORKFLOW.md
    assert untrusted == []


def test_every_deployed_worker_source_tree_needs_the_operator():
    """A Cloudflare Worker's code runs server-side with its dashboard secrets (wrangler secret put)."""
    import re
    root = Path(__file__).resolve().parent.parent
    tracked = subprocess.run(["git", "ls-files"], cwd=root, capture_output=True, text=True, check=True).stdout.split()
    configs = [f for f in tracked if re.search(r"(^|/)wrangler\.(jsonc?|toml)$", f)]
    assert "wrangler.jsonc" in configs
    shipped = set()
    for cfg in configs:
        m = re.search(r"""^\s*"?main"?\s*[:=]\s*["']([^"']+)["']""", (root / cfg).read_text(), re.M)
        assert m, f"{cfg} names no Worker entry point"
        src_dir = str(Path(cfg).parent / Path(m.group(1)).parent).removeprefix("./")
        shipped |= {f for f in tracked if f.startswith(src_dir.rstrip("/") + "/")}
    assert "worker-src/index.ts" in shipped
    loose = sorted(f for f in shipped if ev(files=[f])["outcome"] != "NEEDS_OPERATOR")
    assert loose == []


def _python_dependencies(root, rel, tracked):
    """Repo files a module imports or loads by file name (importlib, runpy, subprocess paths)."""
    import ast
    import re
    here = Path(rel).parent
    found = set()

    def add(candidate):
        c = str(candidate).removeprefix("./")
        if c in tracked and c != rel:
            found.add(c)

    def add_module(name):
        p = name.replace(".", "/")
        for c in (here / f"{p}.py", f"{p}.py", f"{p}/__init__.py"):
            add(c)

    for node in ast.walk(ast.parse((root / rel).read_text(errors="ignore"))):
        if isinstance(node, ast.Constant) and isinstance(node.value, str) and re.fullmatch(r"[\w./-]+\.py", node.value):
            add(here / node.value)
            add(node.value)
        elif isinstance(node, ast.Import):
            for alias in node.names:
                add_module(alias.name)
        elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
            add_module(node.module)
            for alias in node.names:
                add_module(f"{node.module}.{alias.name}")
    return found


def test_whatever_gated_code_imports_or_loads_is_gated_too():
    """Authority code that runs a module delegates its decision to that module's author."""
    root = Path(__file__).resolve().parent.parent
    tracked = set(subprocess.run(["git", "ls-files"], cwd=root, capture_output=True, text=True, check=True).stdout.split())

    def gated(f):
        return ev(files=[f])["outcome"] in ("NEEDS_OPERATOR", "DENY")

    sources = [f for f in sorted(tracked) if f.endswith(".py") and "/tests/" not in "/" + f
               and not Path(f).name.startswith("test") and gated(f)]
    edges = {f: _python_dependencies(root, f, tracked) for f in sources}
    assert "scripts/trusted-cognitive-admission.py" in edges["scripts/trusted-cognitive-admission-v2.py"]
    loose = sorted({(dep, f) for f, ds in edges.items() for dep in ds if not gated(dep)})
    assert loose == []


def test_whatever_a_required_check_executes_needs_the_operator():
    """A required check is only as strong as the code and schemas it runs, wherever they live."""
    import re
    import yaml
    root = Path(__file__).resolve().parent.parent
    tracked = set(subprocess.run(["git", "ls-files"], cwd=root, capture_output=True, text=True, check=True).stdout.split())
    required = set(json.loads((root / "harness/policies/merge-policy.v1.json").read_text())["required_checks"])
    used, seen = set(), set()
    for wf in sorted((root / ".github" / "workflows").glob("*.y*ml")):
        for jid, job in (yaml.safe_load(wf.read_text()).get("jobs") or {}).items():
            if job.get("name", jid) not in required:
                continue
            seen.add(job.get("name", jid))
            job_wd = ((job.get("defaults") or {}).get("run") or {}).get("working-directory", ".")
            for step in job.get("steps") or []:
                wd = step.get("working-directory", job_wd)
                for tok in re.findall(r"[\w./-]+\.(?:py|sh|mjs|cjs|js|ts|schema\.json)\b", step.get("run", "")):
                    for c in (Path(wd) / tok, Path(tok)):
                        if str(c) in tracked:
                            used.add(str(c))
    assert seen == required - {"scan-pr / osv-scan"}  # osv-scan job is a reusable-workflow call
    assert "kernel-one/validator.py" in used
    loose = sorted(f for f in used if ev(files=[f])["outcome"] not in ("NEEDS_OPERATOR", "DENY"))
    assert loose == []


def test_every_file_a_hook_freezes_is_frozen_for_the_gate_too():
    """A write the agent hooks refuse must not reach main through a merge either."""
    import re
    root = Path(__file__).resolve().parent.parent
    tracked = subprocess.run(["git", "ls-files"], cwd=root, capture_output=True, text=True, check=True).stdout.split()
    frozen = set()
    for hook in (f for f in tracked if "/.claude/hooks/" in "/" + f and f.endswith(".sh")):
        project = hook.split(".claude/hooks/")[0]
        for body in re.findall(r"FROZEN_FILES=\(([^)]*)\)", (root / hook).read_text()):
            for entry in re.findall(r'"([^"]+)"', body):
                entry = entry.replace("$REPO/", "")
                frozen |= {f for f in tracked if f.startswith(project) and (f == entry or f.endswith("/" + entry))}
    assert "sovereign-omega-v2/docs/SOVEREIGN_OMEGA_INTEGRATED_SPEC_v2.md" in frozen
    loose = sorted(f for f in frozen if ev(files=[f])["outcome"] != "DENY")
    assert loose == []


def test_a_rerun_supersedes_the_cancelled_run_of_the_same_check():
    body = [{"name": "Body cites current head", "head_sha": H, "conclusion": "cancelled", "id": 1, "app": "github-actions", "app_id": 15368},
            {"name": "Body cites current head", "head_sha": H, "conclusion": "success", "id": 2, "app": "github-actions", "app_id": 15368}]
    checks = [c for c in BASE["checks"] if c["name"] != "Body cites current head"] + body
    assert ev(checks=checks)["outcome"] == "ADMIT"
    # The newest run decides: a later failure is not hidden by an earlier success.
    body[0]["id"], body[1]["id"] = 2, 1
    assert ev(checks=checks)["outcome"] == "DENY"
    # Another app's run of the same name supersedes nothing.
    body[0].update(id=3, app="other-app", app_id=1)
    assert ev(checks=checks)["outcome"] == "DENY"


def test_every_browser_app_that_receives_a_minted_credential_needs_the_operator():
    """Any module bundled next to a page that shows a freshly minted key can read and exfiltrate it."""
    import re
    root = Path(__file__).resolve().parent.parent
    tracked = subprocess.run(["git", "ls-files"], cwd=root, capture_output=True, text=True, check=True).stdout.split()
    receivers = [f for f in tracked if re.search(r"\.(tsx?|jsx?)$", f) and not f.startswith("supabase/")
                 and re.search(r"\.(api_key|tool_token)\b", (root / f).read_text(errors="ignore"))
                 and "fetch(" in (root / f).read_text(errors="ignore")]
    assert "hub/src/components/PricingPage.tsx" in receivers
    bundled = set()
    for f in receivers:
        app = Path(f).parent
        while str(app) != "." and not (root / app / "package.json").exists():
            app = app.parent
        dirs = [app]
        for cfg in (root / app).glob("vite.config.*"):
            dirs += [Path(app, d) for d in re.findall(r"resolve\(__dirname,\s*'([^']+)'\)", cfg.read_text())]
        for d in dirs:
            rel = (root / d).resolve().relative_to(root.resolve())
            bundled |= {t for t in tracked if t.startswith(f"{rel}/")}
    assert any(t.startswith("packages/shared/") for t in bundled)
    loose = sorted(t for t in bundled if ev(files=[t])["outcome"] not in ("NEEDS_OPERATOR", "DENY"))
    assert loose == []


def test_every_app_that_holds_an_access_token_needs_the_operator():
    """A page that renders AccessGate shares an origin with the signed token in localStorage."""
    import re
    root = Path(__file__).resolve().parent.parent
    tracked = subprocess.run(["git", "ls-files"], cwd=root, capture_output=True, text=True, check=True).stdout.split()
    holders = [f for f in tracked if re.search(r"\.(tsx?|jsx?)$", f) and not f.startswith("supabase/")
               and not re.search(r"(^|/)tests?/|\.test\.", f)
               and re.search(r"AccessGate|shared/lib/access", (root / f).read_text(errors="ignore"))]
    apps = set()
    for f in holders:
        app = Path(f).parent
        while str(app) != "." and not (root / app / "package.json").exists():
            app = app.parent
        apps.add(str(app))
    assert {"hook-generator", "platform-picker", "content-calendar", "hub", "packages/shared"} <= apps
    loose = sorted(t for t in tracked for a in apps if t.startswith(f"{a}/")
                   and ev(files=[t])["outcome"] not in ("NEEDS_OPERATOR", "DENY"))
    assert loose == []


def test_everything_a_session_runs_before_the_user_speaks_needs_the_operator():
    """Hooks, the environment setup script, what they execute, and what they install."""
    import re
    root = Path(__file__).resolve().parent.parent
    tracked = set(subprocess.run(["git", "ls-files"], cwd=root, capture_output=True, text=True,
                                 check=True).stdout.split())
    todo = ["scripts/agent-env-setup.sh"]
    for cfg in (f for f in tracked if re.fullmatch(r"(.+/)?\.claude/settings(\.local)?\.json", f)):
        project = cfg.split(".claude/")[0]
        for groups in json.loads((root / cfg).read_text()).get("hooks", {}).values():
            for group in groups:
                for hook in group.get("hooks", []):
                    for p in re.findall(r"\}/([\w./-]+\.(?:sh|py|mjs|cjs|js))", hook.get("command", "")):
                        todo.append(project + p)
    seen = set()
    while todo:
        f = todo.pop()
        if f in seen or f not in tracked:
            continue
        seen.add(f)
        text = (root / f).read_text(errors="ignore")
        bases = [""] + [d.rstrip("/") + "/" for d in re.findall(r"\bcd\s+\"?([\w./-]+)", text)]
        for p in re.findall(r"(?:\$\{[^}]*\}/|\$\w+/)?(\w[\w./-]*\.(?:sh|py|mjs|cjs|js))\b", text):
            todo += [b + p for b in bases]
        # npm install runs lifecycle scripts from these manifests; pip -e builds the named project.
        for line in re.findall(r"for dir in ((?:[^;\n]|\\\n)+);", text):
            for d in line.replace("\\\n", " ").split():
                seen |= {f"{d}/package.json", f"{d}/package-lock.json"} & tracked
        for d in re.findall(r"pip install[^\n]*-e \"\$REPO/([\w./-]+)\"", text):
            seen |= {f"{d}/{n}" for n in ("pyproject.toml", "setup.py", "setup.cfg")} & tracked
        for r in re.findall(r"REQ=\"\$REPO/([\w./-]+)\"", text):
            seen.add(r)
    assert {"scripts/ground-truth.sh", "sovereign-omega-v2/scripts/verify-hashes.mjs",
            "cockpit/package.json", "packages/aegis-py/pyproject.toml"} <= seen
    loose = sorted(t for t in seen if ev(files=[t])["outcome"] not in ("NEEDS_OPERATOR", "DENY"))
    assert loose == []


def test_every_project_mcp_server_launch_chain_needs_the_operator():
    """A session loads .mcp.json and runs its command: the config, and every tree the command builds and runs."""
    import re
    root = Path(__file__).resolve().parent.parent
    tracked = subprocess.run(["git", "ls-files"], cwd=root, capture_output=True, text=True, check=True).stdout.split()
    configs = [f for f in tracked if f == ".mcp.json" or f.endswith("/.mcp.json")]
    assert ".mcp.json" in configs
    chain = set(configs)
    for cfg in configs:
        project = cfg[: -len(".mcp.json")]
        for server in json.loads((root / cfg).read_text()).get("mcpServers", {}).values():
            line = " ".join([server.get("command", "")] + server.get("args", []))
            for d in re.findall(r"\bcd\s+\"?(?:\$\{[^}]*\}/|\$\w+/)?([\w./-]+)", line):
                chain |= {t for t in tracked if t.startswith(project + d.rstrip("/") + "/")}
    assert "sovereign-omega-v2/mcp-server/package.json" in chain
    loose = sorted(t for t in chain if ev(files=[t])["outcome"] not in ("NEEDS_OPERATOR", "DENY"))
    assert loose == []


def test_every_agent_instruction_file_at_any_depth_needs_the_operator():
    """Agents read AGENTS.md / CLAUDE.md (and peers) from every directory they work in, not just the root."""
    root = Path(__file__).resolve().parent.parent
    tracked = subprocess.run(["git", "ls-files"], cwd=root, capture_output=True, text=True, check=True).stdout.split()
    names = {"AGENTS.md", "CLAUDE.md", "CLAUDE.local.md", "GEMINI.md", ".cursorrules", ".clinerules", ".windsurfrules"}
    found = [t for t in tracked if t.rsplit("/", 1)[-1] in names]
    assert "sovereign-omega-v2/AGENTS.md" in found
    probes = found + [f"{d}{n}" for d in ("", "hub/", "aegis-cl-psi/src/") for n in sorted(names)]
    probes.append(".github/copilot-instructions.md")
    loose = sorted(t for t in probes if ev(files=[t])["outcome"] not in ("NEEDS_OPERATOR", "DENY"))
    assert loose == []


def test_a_required_check_counts_only_from_its_pinned_publisher():
    """Another GitHub app can post a successful check run with a required name on the same head."""
    spoof = [dict(c, app="unrelated-app", app_id=4242) for c in BASE["checks"]]
    r = ev(checks=spoof)
    assert r["outcome"] == "DENY" and all(f"REQUIRED_CHECK_MISSING:{n}" in r["reasons"] for n in mg.load_policy()["required_checks"])
    assert ev(checks=[{k: v for k, v in c.items() if k != "app_id"} for c in BASE["checks"]])["outcome"] == "DENY"
    # The pin matches the publisher the repository ruleset binds the required contexts to.
    root = Path(__file__).resolve().parent.parent
    enforced = json.loads((root / "security/repository-enforcement-policy.json").read_text())["policy"]
    assert mg.load_policy()["required_check_app_id"] == enforced["required_status_check_integration_id"]


def test_a_push_while_threads_are_read_is_seen(monkeypatch):
    """The live head is read after every piece of evidence, so a push during the thread read is caught."""
    base = _fake_gh([{"filename": "docs/a.md"}], {None: {"nodes": [], "pageInfo": {"hasNextPage": False}}})
    pushed = []

    def fake(*args):
        if args[:2] == ("api", "graphql"):
            pushed.append(True)
        out = base(*args)
        if pushed and args[-1].endswith("/pulls/7"):
            out = dict(out, head={"sha": "c" * 40})
        return out

    monkeypatch.setattr(mg, "_gh", fake)
    snap = mg.snapshot_from_gh("Aegis-Omega/AEGIS-OMEGA", 7)
    assert snap["head_sha"] == H and snap["live_head_sha"] == "c" * 40
    r = mg.evaluate(snap)
    assert r["outcome"] == "DENY" and "HEAD_MOVED_SINCE_SNAPSHOT" in r["reasons"]


def _ci_python_script_dirs(root):
    """Directories holding a Python script that a workflow step runs: Python puts that directory first on sys.path."""
    import os
    import re
    import yaml
    dirs = set()
    for wf in sorted((root / ".github/workflows").glob("*.y*ml")):
        for job in (yaml.safe_load(wf.read_text()).get("jobs") or {}).values():
            jwd = ((job.get("defaults") or {}).get("run") or {}).get("working-directory", "")
            for step in job.get("steps") or []:
                wd = step.get("working-directory", jwd) or ""
                for line in re.split(r"\n|&&|;", step.get("run") or ""):
                    cd = re.match(r"\s*cd\s+\"?([\w./${}-]+)", line)
                    if cd:
                        wd = os.path.normpath(os.path.join(wd, cd.group(1)))
                    for script in re.findall(r"python3?(?:\s+-[A-Za-z]+)*\s+\"?([\w./-]+\.py)", line):
                        d = os.path.dirname(os.path.normpath(os.path.join(wd, script)))
                        # head/ and trusted-source/ are checkouts of this repository at other refs.
                        dirs.add(re.sub(r"^(head|trusted-source)/", "", d))
    return dirs


def test_no_module_can_shadow_an_import_of_a_script_ci_runs():
    """A PR adding scripts/json.py runs inside every CI job that executes a script from scripts/."""
    root = Path(__file__).resolve().parent.parent
    tracked = subprocess.run(["git", "ls-files"], cwd=root, capture_output=True, text=True, check=True).stdout.split()
    dirs = _ci_python_script_dirs(root)
    assert {"scripts", "verifiable", "genomics"} <= dirs and "" not in dirs
    probes = [f"{d}/{n}" for d in sorted(dirs) for n in ("json.py", "json/__init__.py", "yaml.cpython-312-x86_64-linux-gnu.so", "os.pyc")]
    probes += [t for t in tracked if t.endswith(".py") and any(t.startswith(d + "/") for d in dirs)]
    loose = sorted(p for p in probes if ev(files=[p])["outcome"] not in ("NEEDS_OPERATOR", "DENY"))
    assert loose == []

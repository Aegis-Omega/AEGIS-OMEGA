from __future__ import annotations

import asyncio
import json
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

REPO_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO_ROOT))

from agents import coordinator  # noqa: E402
from harness.sdk import repository_knowledge  # noqa: E402


def router(tmp_path: Path, capability_map: dict[str, str] | None = None) -> coordinator.SkillRouter:
    path = tmp_path / "skill_tree.json"
    path.write_text(json.dumps({"schema_version": "2.0.0", "skills": []}), encoding="utf-8")
    return coordinator.SkillRouter(
        skill_tree_path=path,
        repo_root=tmp_path,
        capability_map=capability_map or {},
    )


def denied_decision(code: str, *, root: str = "1" * 64) -> dict[str, Any]:
    return {
        "outcome": "DENIED",
        "authority_score": "0.000000",
        "denial_codes": [code],
        "decision_root": root,
        "receipt_root": "2" * 64,
    }


def admitted_decision(score: str = "0.720000", *, root: str = "3" * 64) -> dict[str, Any]:
    return {
        "outcome": "ADMITTED",
        "authority_score": score,
        "denial_codes": [],
        "decision_root": root,
        "receipt_root": "4" * 64,
    }


def test_missing_execution_identity_fails_closed(tmp_path: Path, monkeypatch: Any) -> None:
    monkeypatch.delenv("AEGIS_EXECUTION_IDENTITY_JSON", raising=False)
    instance = router(tmp_path, {"known": "observed"})
    decision = instance.capability_decision("unknown")
    assert decision.outcome == "DENIED"
    assert decision.authority_score == 0.0
    assert "IDENTITY_UNAVAILABLE" in decision.reason_codes


def test_local_registry_or_documentation_prior_cannot_grant_authority(tmp_path: Path, monkeypatch: Any) -> None:
    tree = {
        "schema_version": "2.0.0",
        "skills": [{
            "skill_id": "prose",
            "observation_state": "OBSERVED",
            "validated_runs": 999,
            "confidence": 1.0,
            "recency_score": 1.0,
            "failure_rate": 0.0,
            "documentation_prior": 1.0,
        }],
    }
    path = tmp_path / "skill_tree.json"
    path.write_text(json.dumps(tree), encoding="utf-8")
    monkeypatch.delenv("AEGIS_EXECUTION_IDENTITY_JSON", raising=False)
    instance = coordinator.SkillRouter(skill_tree_path=path, repo_root=tmp_path, capability_map={"prose_cap": "prose"})
    decision = instance.capability_decision("prose_cap")
    assert decision.outcome == "DENIED"
    assert decision.authority_score == 0.0
    assert "IDENTITY_UNAVAILABLE" in decision.reason_codes


def test_central_evaluator_denial_is_propagated_exactly(tmp_path: Path, monkeypatch: Any) -> None:
    calls: list[dict[str, Any]] = []

    def central(**kwargs: Any) -> dict[str, Any]:
        calls.append(kwargs)
        return denied_decision("INSUFFICIENT_VALIDATED_RUNS")

    monkeypatch.setattr(coordinator, "authorize_from_environment", central)
    instance = router(tmp_path, {"partial_cap": "partial"})
    decision = instance.capability_decision("partial_cap")
    assert decision.outcome == "DENIED"
    assert decision.authority_score == 0.0
    assert decision.reason_codes == ("INSUFFICIENT_VALIDATED_RUNS",)
    assert calls[0]["action_class"] == "D1"
    assert calls[0]["authority_domain"] == "agent:dispatch"
    assert calls[0]["requested_capability"] == "coordinator.dispatch"
    assert calls[0]["tool"] == "agents.coordinator:dispatch"


def test_central_evaluator_admission_is_the_only_score_source(tmp_path: Path, monkeypatch: Any) -> None:
    monkeypatch.setattr(coordinator, "authorize_from_environment", lambda **_kwargs: admitted_decision("0.720000"))
    instance = router(tmp_path, {"observed_cap": "observed"})
    decision = instance.capability_decision("observed_cap")
    assert decision.outcome == "ADMITTED"
    assert decision.authority_score == pytest.approx(0.72)
    assert decision.observation_state == "CENTRAL_AUTHORITY"


def test_malformed_local_registry_cannot_restore_fallback(tmp_path: Path, monkeypatch: Any) -> None:
    path = tmp_path / "skill_tree.json"
    path.write_text("{not-json", encoding="utf-8")
    monkeypatch.setattr(coordinator, "authorize_from_environment", lambda **_kwargs: denied_decision("AUTHORITY_SERVICE_UNAVAILABLE"))
    instance = coordinator.SkillRouter(skill_tree_path=path, repo_root=tmp_path, capability_map={"known": "observed"})
    first = instance.capability_decision("known")
    second = instance.capability_decision("known")
    assert first.authority_score == 0.0
    assert first.reason_codes == ("AUTHORITY_SERVICE_UNAVAILABLE",)
    assert first.receipt_hash == second.receipt_hash


def test_identical_central_inputs_produce_identical_routing_receipts(tmp_path: Path, monkeypatch: Any) -> None:
    monkeypatch.setattr(coordinator, "authorize_from_environment", lambda **_kwargs: denied_decision("UNMAPPED_CAPABILITY"))
    instance = router(tmp_path, {"declared_cap": "declared"})
    definitions = {coordinator.AgentRole.ENGINEERING.value: {"capabilities": ["declared_cap"]}}
    first_cap = instance.capability_decision("declared_cap")
    second_cap = instance.capability_decision("declared_cap")
    first_role = instance.role_routing_receipt(coordinator.AgentRole.ENGINEERING, "same task", definitions)
    second_role = instance.role_routing_receipt(coordinator.AgentRole.ENGINEERING, "same task", definitions)
    assert first_cap.receipt_hash == second_cap.receipt_hash
    assert first_role.receipt_hash == second_role.receipt_hash


@pytest.fixture
def verified_origin(tmp_path: Path, monkeypatch: Any) -> tuple[Path, dict[str, Any]]:
    """Real local Git, fake provider I/O only; never contact GitHub or an agent."""
    root = tmp_path / "checkout"
    root.mkdir()
    (root / "source.txt").write_text("tracked source\n", encoding="utf-8")
    subprocess.run(["git", "init", "-q"], cwd=root, check=True)
    subprocess.run(["git", "add", "source.txt"], cwd=root, check=True)
    subprocess.run(
        ["git", "-c", "user.name=Local", "-c", "user.email=local@example.invalid", "commit", "-qm", "source"],
        cwd=root, check=True,
    )
    snapshot = repository_knowledge.build_snapshot(
        root, repository_id=coordinator.AEGIS_REPOSITORY_ID,
        repository_full_name=coordinator.AEGIS_REPOSITORY_FULL_NAME,
    )
    repo_path = "/repos/" + coordinator.AEGIS_REPOSITORY_FULL_NAME

    def provider(path: str, **_kwargs: Any) -> dict[str, Any]:
        if path == repo_path:
            return {"id": coordinator.AEGIS_REPOSITORY_ID, "full_name": coordinator.AEGIS_REPOSITORY_FULL_NAME}
        if path == repo_path + "/commits/" + snapshot["source_head_sha"]:
            return {"sha": snapshot["source_head_sha"], "commit": {"tree": {"sha": snapshot["source_tree_sha"]}}}
        raise AssertionError(path)

    monkeypatch.setattr(coordinator._legacy, "_REPO_ROOT", root)
    monkeypatch.setattr(repository_knowledge, "_github_api_document", provider)
    return root, snapshot


def test_dispatch_does_not_execute_denied_role(tmp_path: Path, monkeypatch: Any, verified_origin: Any) -> None:
    instance = router(tmp_path, {"declared_cap": "declared"})
    monkeypatch.setattr(coordinator, "authorize_from_environment", lambda **_kwargs: denied_decision("IDENTITY_UNAVAILABLE"))
    role = coordinator.AgentRole.ENGINEERING
    monkeypatch.setattr(coordinator, "_skill_router", instance)
    monkeypatch.setattr(coordinator._legacy, "_skill_router", instance)
    monkeypatch.setattr(coordinator._legacy, "EVENT_ROUTING", {"test": [role]})
    monkeypatch.setattr(coordinator._legacy, "_load_agent_defs", lambda: {"agents": {role.value: {"capabilities": ["declared_cap"]}}})
    monkeypatch.setattr(coordinator._legacy, "_event_to_instruction", lambda *_args: "same task")

    async def forbidden_run_agent(_task: Any) -> Any:
        raise AssertionError("denied role must not execute")

    monkeypatch.setattr(coordinator._legacy, "run_agent", forbidden_run_agent)
    assert asyncio.run(coordinator.dispatch_event("test", {})) == []
    receipts = coordinator.last_dispatch_receipts()
    assert receipts[0]["outcome"] == "DENIED"
    assert receipts[0]["authority_score"] == 0.0
    assert "IDENTITY_UNAVAILABLE" in receipts[0]["reason_codes"]


def test_dispatch_executes_only_after_central_admission(tmp_path: Path, monkeypatch: Any, verified_origin: Any) -> None:
    instance = router(tmp_path, {"observed_cap": "observed"})
    monkeypatch.setattr(coordinator, "authorize_from_environment", lambda **_kwargs: admitted_decision())
    role = coordinator.AgentRole.ENGINEERING
    monkeypatch.setattr(coordinator, "_skill_router", instance)
    monkeypatch.setattr(coordinator._legacy, "_skill_router", instance)
    monkeypatch.setattr(coordinator._legacy, "EVENT_ROUTING", {"test": [role]})
    monkeypatch.setattr(coordinator._legacy, "_load_agent_defs", lambda: {"agents": {role.value: {"capabilities": ["observed_cap"]}}})
    monkeypatch.setattr(coordinator._legacy, "_event_to_instruction", lambda *_args: "same task")

    executed: list[Any] = []

    async def admitted_run_agent(task: Any) -> Any:
        executed.append(task)
        return {"status": "executed"}

    monkeypatch.setattr(coordinator._legacy, "run_agent", admitted_run_agent)
    results = asyncio.run(coordinator.dispatch_event("test", {}))
    assert results == [{"status": "executed"}]
    assert len(executed) == 1
    receipts = coordinator.last_dispatch_receipts()
    assert receipts[0]["outcome"] == "ADMITTED"
    assert receipts[0]["authority_score"] == pytest.approx(0.72)
    _, snapshot = verified_origin
    assert executed[0].context["repository_knowledge"] == {
        key: snapshot[key] for key in ("snapshot_digest", "source_head_sha", "source_tree_sha")
    }


@pytest.mark.parametrize("failure,reason", [
    ("unavailable", "GITHUB_ORIGIN_UNAVAILABLE"),
    ("wrong_identity", "GITHUB_ORIGIN_REPOSITORY_MISMATCH"),
    ("dirty_during_io", "SOURCE_WORKTREE_DIRTY"),
])
def test_dispatch_denies_real_origin_failure_before_authority(
    monkeypatch: Any, verified_origin: Any, failure: str, reason: str,
) -> None:
    root, _ = verified_origin
    provider = repository_knowledge._github_api_document

    def failing_provider(path: str, **kwargs: Any) -> dict[str, Any]:
        if failure == "unavailable":
            raise OSError("offline")
        response = provider(path, **kwargs)
        if failure == "wrong_identity" and "/commits/" not in path:
            return {**response, "id": 123}
        if failure == "dirty_during_io" and "/commits/" in path:
            (root / "source.txt").write_text("changed during provider I/O\n", encoding="utf-8")
        return response

    def forbidden_central(**_kwargs: Any) -> dict[str, Any]:
        raise AssertionError("origin denial must precede central authority")

    async def forbidden_backend(_task: Any) -> Any:
        raise AssertionError("origin denial must precede execution")

    monkeypatch.setattr(repository_knowledge, "_github_api_document", failing_provider)
    monkeypatch.setattr(coordinator, "authorize_from_environment", forbidden_central)
    monkeypatch.setattr(coordinator._legacy, "run_agent", forbidden_backend)
    result = asyncio.run(coordinator.dispatch_event(
        "test", {}, requested_roles=[coordinator.AgentRole.ENGINEERING],
    ))
    assert result == []
    receipts = coordinator.last_dispatch_receipts()
    assert len(receipts) == 1
    assert receipts[0]["outcome"] == "DENIED"
    assert receipts[0]["authority_score"] == 0.0
    assert receipts[0]["reason_codes"] == ("REPOSITORY_KNOWLEDGE_" + reason,)


def test_dispatch_denies_incomplete_established_knowledge_before_authority(monkeypatch: Any) -> None:
    monkeypatch.setattr(coordinator, "establish_repository_knowledge", lambda **_kwargs: {
        "status": "ESTABLISHED", "snapshot_digest": "6" * 64,
    })

    def forbidden(**_kwargs: Any) -> dict[str, Any]:
        raise AssertionError("incomplete binding must deny before central authority")

    async def forbidden_backend(_task: Any) -> Any:
        raise AssertionError("incomplete binding must deny before execution")

    monkeypatch.setattr(coordinator, "authorize_from_environment", forbidden)
    monkeypatch.setattr(coordinator._legacy, "run_agent", forbidden_backend)
    assert asyncio.run(coordinator.dispatch_event(
        "test", {}, requested_roles=[coordinator.AgentRole.ENGINEERING],
    )) == []
    receipts = coordinator.last_dispatch_receipts()
    assert len(receipts) == 1
    assert receipts[0]["outcome"] == "DENIED"
    assert receipts[0]["authority_score"] == 0.0
    assert receipts[0]["reason_codes"] == ("REPOSITORY_KNOWLEDGE_BINDING_INVALID",)


def test_dispatch_denies_before_central_authority_when_repository_knowledge_unavailable(tmp_path: Path, monkeypatch: Any) -> None:
    instance = router(tmp_path, {"observed_cap": "observed"})
    role = coordinator.AgentRole.ENGINEERING
    monkeypatch.setattr(coordinator, "_skill_router", instance)
    monkeypatch.setattr(coordinator._legacy, "_skill_router", instance)
    monkeypatch.setattr(coordinator._legacy, "EVENT_ROUTING", {"test": [role]})
    monkeypatch.setattr(coordinator._legacy, "_load_agent_defs", lambda: {"agents": {role.value: {"capabilities": ["observed_cap"]}}})
    monkeypatch.setattr(coordinator._legacy, "_event_to_instruction", lambda *_args: "same task")
    monkeypatch.setattr(
        coordinator,
        "establish_repository_knowledge",
        lambda **_kwargs: {
            "status": "DENIED",
            "reason_codes": ["REPOSITORY_KNOWLEDGE_UNAVAILABLE"],
            "receipt_hash": "5" * 64,
        },
        raising=False,
    )

    def forbidden_central(**_kwargs: Any) -> dict[str, Any]:
        raise AssertionError("central authority must not be queried without repository knowledge")

    async def forbidden_run_agent(_task: Any) -> Any:
        raise AssertionError("agent must not execute without repository knowledge")

    monkeypatch.setattr(coordinator, "authorize_from_environment", forbidden_central)
    monkeypatch.setattr(coordinator._legacy, "run_agent", forbidden_run_agent)

    assert asyncio.run(coordinator.dispatch_event("test", {})) == []
    receipts = coordinator.last_dispatch_receipts()
    assert len(receipts) == 1
    assert receipts[0]["outcome"] == "DENIED"
    assert receipts[0]["authority_score"] == 0.0
    assert receipts[0]["reason_codes"] == ("REPOSITORY_KNOWLEDGE_UNAVAILABLE",)
    assert receipts[0]["receipt_hash"] == "5" * 64


def test_dispatch_binds_established_repository_knowledge_into_authority_and_task_context(tmp_path: Path, monkeypatch: Any) -> None:
    instance = router(tmp_path, {"observed_cap": "observed"})
    role = coordinator.AgentRole.ENGINEERING
    monkeypatch.setattr(coordinator, "_skill_router", instance)
    monkeypatch.setattr(coordinator._legacy, "_skill_router", instance)
    monkeypatch.setattr(coordinator._legacy, "EVENT_ROUTING", {"test": [role]})
    monkeypatch.setattr(coordinator._legacy, "_load_agent_defs", lambda: {"agents": {role.value: {"capabilities": ["observed_cap"]}}})
    monkeypatch.setattr(coordinator._legacy, "_event_to_instruction", lambda *_args: "same task")

    knowledge = {
        "status": "ESTABLISHED",
        "reason_codes": [],
        "snapshot_digest": "6" * 64,
        "source_head_sha": "7" * 40,
        "source_tree_sha": "8" * 40,
        "receipt_hash": "9" * 64,
    }
    monkeypatch.setattr(coordinator, "establish_repository_knowledge", lambda **_kwargs: knowledge, raising=False)

    calls: list[dict[str, Any]] = []

    def central(**kwargs: Any) -> dict[str, Any]:
        calls.append(kwargs)
        return admitted_decision()

    executed: list[Any] = []

    async def admitted_run_agent(task: Any) -> Any:
        executed.append(task)
        return {"status": "executed"}

    monkeypatch.setattr(coordinator, "authorize_from_environment", central)
    monkeypatch.setattr(coordinator._legacy, "run_agent", admitted_run_agent)

    results = asyncio.run(coordinator.dispatch_event("test", {}))
    assert results == [{"status": "executed"}]
    assert len(calls) == 1
    assert calls[0]["action"]["repository_knowledge"] == {
        "snapshot_digest": "6" * 64,
        "source_head_sha": "7" * 40,
        "source_tree_sha": "8" * 40,
    }
    assert len(executed) == 1
    assert executed[0].context["repository_knowledge"] == calls[0]["action"]["repository_knowledge"]



def test_single_role_endpoint_denies_without_identity_before_agent(tmp_path: Path, monkeypatch: Any) -> None:
    instance = router(tmp_path, {"declared_cap": "declared"})
    role = coordinator.AgentRole.CYBERSECURITY
    monkeypatch.setattr(coordinator, "_skill_router", instance)
    monkeypatch.setattr(coordinator._legacy, "EVENT_ROUTING", {"manual_role": [coordinator.AgentRole.ENGINEERING]})
    monkeypatch.setattr(coordinator._legacy, "_load_agent_defs", lambda: {"agents": {role.value: {"capabilities": ["declared_cap"]}}})
    monkeypatch.setattr(coordinator, "establish_repository_knowledge", lambda **_kwargs: {
        "status": "ESTABLISHED",
        "reason_codes": [],
        "snapshot_digest": "6" * 64,
        "source_head_sha": "7" * 40,
        "source_tree_sha": "8" * 40,
        "receipt_hash": "9" * 64,
    })
    monkeypatch.setattr(coordinator, "authorize_from_environment", lambda **_kw: denied_decision("IDENTITY_UNAVAILABLE"))

    async def forbidden_backend(_task: Any) -> Any:
        raise AssertionError("A denied direct-route task must never reach a provider")

    monkeypatch.setattr(coordinator._legacy, "run_agent", forbidden_backend)
    result = asyncio.run(coordinator.dispatch_event(
        "manual_role", {"task": "check", "role": role.value},
        requested_roles=[role], instruction_override="check", max_ralph_cycles=2,
    ))
    assert result == []
    receipts = coordinator.last_dispatch_receipts()
    assert len(receipts) == 1
    assert receipts[0]["role"] == role.value
    assert receipts[0]["outcome"] == "DENIED"
    assert "IDENTITY_UNAVAILABLE" in receipts[0]["reason_codes"]


def test_single_role_endpoint_admitted_task_preserves_scope(tmp_path: Path, monkeypatch: Any) -> None:
    instance = router(tmp_path, {"declared_cap": "declared"})
    role = coordinator.AgentRole.CYBERSECURITY
    monkeypatch.setattr(coordinator, "_skill_router", instance)
    monkeypatch.setattr(coordinator._legacy, "EVENT_ROUTING", {"manual_role": [coordinator.AgentRole.ENGINEERING]})
    monkeypatch.setattr(coordinator._legacy, "_load_agent_defs", lambda: {"agents": {role.value: {"capabilities": ["declared_cap"]}}})
    monkeypatch.setattr(coordinator, "establish_repository_knowledge", lambda **_kwargs: {
        "status": "ESTABLISHED",
        "reason_codes": [],
        "snapshot_digest": "6" * 64,
        "source_head_sha": "7" * 40,
        "source_tree_sha": "8" * 40,
        "receipt_hash": "9" * 64,
    })
    authorization: list[dict[str, Any]] = []
    def central(**kwargs: Any) -> dict[str, Any]:
        authorization.append(kwargs)
        return admitted_decision()
    monkeypatch.setattr(coordinator, "authorize_from_environment", central)
    observed: list[Any] = []
    async def fake_backend(task: Any) -> Any:
        observed.append(task)
        return {"result": "inert"}
    monkeypatch.setattr(coordinator._legacy, "run_agent", fake_backend)
    result = asyncio.run(coordinator.dispatch_event(
        "manual_role", {"task": "bounded", "role": role.value},
        requested_roles=[role], instruction_override="bounded", max_ralph_cycles=2,
    ))
    assert result == [{"result": "inert"}]
    assert len(observed) == 1
    assert observed[0].role == role
    assert observed[0].instruction == "bounded"
    assert observed[0].max_ralph_cycles == 2
    assert authorization[0]["target"] == role.value


def test_single_role_endpoint_rejects_unsafe_cycles_without_authority() -> None:
    for cycles in (0, -1, 4, True, "3"):
        with pytest.raises(ValueError):
            asyncio.run(coordinator.dispatch_event(
                "manual_role", {}, requested_roles=[coordinator.AgentRole.ENGINEERING],
                instruction_override="task", max_ralph_cycles=cycles,
            ))


def test_yaml_is_the_effective_agent_routing_configuration() -> None:
    config = coordinator._legacy._load_agent_defs()
    assert coordinator._legacy.CAPABILITY_SKILL_MAP == config["capability_skill_map"]
    assert {
        event: [role.value for role in roles]
        for event, roles in coordinator._legacy.EVENT_ROUTING.items()
    } == config["event_routing"]
    registry = json.loads((REPO_ROOT / "agents/agent_registry.json").read_text())
    assert set(registry) <= set(config["departments"])
    tree = json.loads((REPO_ROOT / "harness/skill_tree.json").read_text())
    skill_ids = {skill["skill_id"] for skill in tree["skills"]}
    assert set(config["capability_skill_map"].values()) <= skill_ids


def test_agent_yaml_duplicate_mapping_is_denied() -> None:
    with pytest.raises(ValueError, match="duplicate"):
        coordinator._legacy._parse_agent_config(b"departments: {}\ndepartments: {}\n")


def test_agent_yaml_unknown_and_duplicate_routes_are_denied() -> None:
    for roles in (["unknown"], ["engineering", "engineering"], []):
        config = coordinator._legacy._load_agent_defs()
        config["event_routing"]["github_pr_opened"] = roles
        with pytest.raises(ValueError, match="Invalid route"):
            coordinator._legacy._routing_from_config(config)


def test_agent_yaml_changes_require_restart(tmp_path: Path, monkeypatch: Any) -> None:
    path = tmp_path / "agents.yaml"
    path.write_bytes(coordinator._legacy._AGENT_CONFIG_BYTES + b"\n# changed\n")
    monkeypatch.setattr(coordinator._legacy, "_AGENT_CONFIG_PATH", path)
    with pytest.raises(RuntimeError, match="restart"):
        coordinator._legacy._load_agent_defs()

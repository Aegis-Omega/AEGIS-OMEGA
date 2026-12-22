"""Offline contract checks. Model, memory and tool effects are all synthetic."""
from types import SimpleNamespace
from unittest import IsolatedAsyncioTestCase
from unittest.mock import AsyncMock, Mock, patch

import anthropic
import httpx

from agents import tool_runner as runner
from agents.agent_halt import AgentHalt
from harness.sdk.sovereign_execution import (
    ADMITTED, DEFAULT_POLICY, D1, AuthorityEvaluator, AuthorityRequest, CapabilityEvidence,
)


def turn(reason, *blocks):
    return SimpleNamespace(
        stop_reason=reason, content=blocks,
        usage=SimpleNamespace(input_tokens=2, output_tokens=3),
    )


def operation():
    return SimpleNamespace(
        type="tool_use", id="call-1", name="write_memory",
        input={"key": "demo", "value": "sample"},
    )


class ToolBoundaries(IsolatedAsyncioTestCase):
    def setUp(self):
        self.create = AsyncMock()
        self.dispatch = AsyncMock(return_value="receipt-1")
        self.learn = AsyncMock()
        self.client = Mock()
        self.client.return_value.messages.create = self.create
        for name, fake in (
            ("_load_lessons", AsyncMock(return_value="")),
            ("_write_lesson", self.learn),
            ("execute_tool", self.dispatch),
        ):
            self.enterContext(patch.object(runner, name, fake))
        self.enterContext(patch.object(runner.anthropic, "AsyncAnthropic", self.client))

    async def run_agent(self, model="claude-haiku-4-5"):
        return await runner.run_with_tools("strategy", "demo", "synthetic", model=model)

    async def test_schema_failure_with_text_and_tool_is_terminal(self):
        text = SimpleNamespace(type="text", text="false success")
        self.create.return_value = turn("schema_enforcement_failed", text, operation())
        result = await self.run_agent()
        self.assertEqual(result.output, "")
        with self.assertRaisesRegex(AgentHalt, "schema_enforcement_failed"):
            result.require_output()
        self.create.assert_awaited_once()
        self.dispatch.assert_not_awaited()
        self.learn.assert_not_awaited()

    async def test_retention_before_request(self):
        result = await self.run_agent("claude-opus-5-6")
        self.assertEqual(result.error, "opus_retention_unverified")
        self.client.assert_not_called()
        self.create.assert_not_awaited()

    async def test_completed_tool_then_end_turn(self):
        self.create.side_effect = [
            turn("tool_use", operation()),
            turn("end_turn", SimpleNamespace(type="text", text="done")),
        ]
        result = await self.run_agent()
        self.assertEqual(result.require_output(), "done")
        self.dispatch.assert_awaited_once()
        self.assertEqual(result.tool_calls[0]["tool_use_id"], "call-1")

    async def test_quota_after_effect(self):
        # Only this fixture knows that the synthetic 429 represents depleted quota.
        request = httpx.Request("POST", "https://model.invalid")
        self.create.side_effect = [
            turn("tool_use", operation()),
            anthropic.RateLimitError("quota", response=httpx.Response(429, request=request), body=None),
        ]
        result = await self.run_agent()
        self.assertEqual(result.error, "rate_limited_after_tools")
        self.assertEqual(self.create.await_count, 2)
        self.learn.assert_not_awaited()
        self.assertEqual(len(result.tool_calls), 1)
        recorded = result.tool_calls[0]
        self.assertEqual(recorded["tool_use_id"], "call-1")
        self.assertEqual(recorded["output"], "receipt-1")
        with self.assertRaises(AgentHalt):
            result.require_output()

        # Exercise the existing authority gate. No live fallback route is enabled.
        for permitted, credits, compatible, quota, expected in (
            (False, 1, True, True, 0), (True, 0, True, True, 0),
            (True, 1, False, True, 0), (True, 1, True, False, 0),
            (True, 1, True, True, 1),
        ):
            with self.subTest(permitted=permitted, credits=credits, compatible=compatible):
                fallback = Mock()
                decision = simulated_decision(permitted)
                self.assertEqual(decision.outcome == ADMITTED, permitted)
                try:
                    handoff = result.continuation_results(
                        {"call-1": "receipt-1"}, quota_confirmed=quota, compatible=compatible,
                        authorized=decision.outcome == ADMITTED, budget_reserved=credits >= 1,
                    )
                except AgentHalt as exc:
                    self.assertEqual(str(exc), "continuation_denied")
                else:
                    fallback(handoff)
                self.assertEqual(fallback.call_count, expected)
                if expected:
                    fallback.assert_called_once_with((("call-1", "receipt-1"),))
                self.dispatch.assert_awaited_once()
        for receipts in ({}, {"call-1": "changed"}):
            with self.assertRaisesRegex(AgentHalt, "unconfirmed_tool_result"):
                result.continuation_results(
                    receipts, quota_confirmed=True, compatible=True, authorized=True, budget_reserved=True,
                )


def simulated_decision(permitted):
    evidence = CapabilityEvidence(
        capability="summarize", skill_id="simulated", observation_state="OBSERVED",
        validated_runs=3, confidence_micros=1_000_000, recency_micros=1_000_000,
        failure_rate_micros=0, evidence_refs=("fixture",), allowed_action_classes=(D1,),
        allowed_tools=("offline-model",) if permitted else (),
    )
    gate = AuthorityEvaluator(policy=DEFAULT_POLICY, registry={"summarize": evidence})
    return gate.evaluate(AuthorityRequest(
        action_class=D1, authority_domain="simulation", requested_capability="summarize",
        tool="offline-model", target="receipt-1", identity_root="1" * 64,
        workspace_binding="2" * 64, source_commit="a" * 40, registry_root="3" * 64,
        policy_root=gate.policy_root, current_generation=1,
    ))

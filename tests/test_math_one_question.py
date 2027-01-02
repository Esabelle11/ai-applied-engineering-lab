from __future__ import annotations

import json

import pytest

from applied_ai.core import LLMResponse
from case_studies.loop_tool_agent.one_question import calculate, run_question


class Provider:
    name = "fake"

    def __init__(self, actions):
        self.actions = iter(actions)
        self.requests = []

    def generate(self, request):
        self.requests.append(request)
        return LLMResponse(next(self.actions), "model", self.name)


def test_calculator_feedback_and_final_answer_are_logged() -> None:
    provider = Provider(
        [
            json.dumps({"action": "calculate", "expression": "4-4"}),
            json.dumps({"action": "answer", "answer": "0"}),
        ]
    )
    result = run_question(provider, "Solve 4+x=4", expected="0")
    assert result["events"] == [
        {"turn": 1, "event": "calculator", "expression": "4-4", "result": 0},
        {"turn": 2, "event": "final_answer", "detail": "0"},
    ]
    assert "Calculator result: 0" in provider.requests[1].messages[-1].content
    assert result["matches_expected"] is True
    assert result["tool_calls"] == 1


def test_model_can_answer_without_tool_but_is_marked_unverified() -> None:
    result = run_question(Provider(['{"action":"answer","answer":"unknown"}']), "Question")
    assert result["verification"] == "not_used"
    assert result["answer"] == "unknown"


def test_invalid_tool_and_turn_limit_are_visible() -> None:
    provider = Provider(['{"action":"calculate","expression":"__import__(1)"}'] * 4)
    result = run_question(provider, "Question")
    assert result["termination"] == "turn_limit"
    assert all(event["event"] == "calculator_error" for event in result["events"])


@pytest.mark.parametrize("source", ["__import__('os')", "2**99999", "x + 1", "1/0"])
def test_calculator_rejects_unsupported_input(source: str) -> None:
    with pytest.raises(ValueError):
        calculate(source)

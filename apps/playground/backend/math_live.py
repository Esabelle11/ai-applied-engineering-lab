"""Live, bounded single-question math agent for the playground."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field

from applied_ai.providers.openrouter_provider import OpenRouterProvider
from case_studies.loop_tool_agent.data import load_questions
from case_studies.loop_tool_agent.one_question import run_question


class MathInput(BaseModel):
    question: str = Field(min_length=1, max_length=1000)
    dataset_id: int | None = Field(default=None, ge=1, le=50)


def solve(payload: MathInput, *, api_key: str) -> dict[str, Any]:
    if not api_key.strip() or len(api_key) > 512:
        raise ValueError("An OpenRouter key is required")
    expected = None
    if payload.dataset_id is not None:
        row = next((item for item in load_questions() if item.index == payload.dataset_id), None)
        if row is None or row.problem != payload.question.strip():
            raise ValueError("The selected dataset question does not match")
        expected = row.expected
    with OpenRouterProvider(api_key=api_key) as provider:
        return run_question(provider, payload.question, expected=expected)

"""Live PromptForge entry point for the playground."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field

from applied_ai.providers.openrouter_provider import OpenRouterProvider
from case_studies.prompt_forge.prompt_workflow import review_prompt


class PromptInput(BaseModel):
    prompt: str = Field(min_length=1, max_length=2000)


def review(payload: PromptInput, *, api_key: str) -> dict[str, Any]:
    if not api_key.strip() or len(api_key) > 512:
        raise ValueError("An OpenRouter API key is required")
    if not payload.prompt.strip():
        raise ValueError("Enter a request to review")
    with OpenRouterProvider(api_key=api_key) as provider:
        return review_prompt(provider, payload.prompt)

"""Live WhyBuddy lesson text and scene prompts for the playground."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field

from applied_ai.providers.openrouter_provider import OpenRouterProvider
from case_studies.whybuddy.lesson_workflow import create_lesson


class LessonInput(BaseModel):
    question: str = Field(min_length=1, max_length=500)


def create(payload: LessonInput, *, api_key: str) -> dict[str, Any]:
    if not api_key.strip() or len(api_key) > 512:
        raise ValueError("An OpenRouter API key is required")
    if not payload.question.strip():
        raise ValueError("Enter a question")
    with OpenRouterProvider(api_key=api_key) as provider:
        lesson = create_lesson(provider, payload.question)
    return {
        "question": lesson.question,
        "script": lesson.script,
        "imagePrompts": list(lesson.image_prompts),
    }

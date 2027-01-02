"""Validated, live-only entry point for the civic chatbot."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

from applied_ai.providers.groq_provider import GroqProvider
from applied_ai.providers.openrouter_provider import OpenRouterProvider
from case_studies.citizen_assist.chat_workflow import MODELS, respond


class ChatMessage(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(min_length=1, max_length=600)


class CivicInput(BaseModel):
    message: str = Field(min_length=1, max_length=600)
    provider: Literal["openrouter", "groq"]
    history: list[ChatMessage] = Field(default_factory=list, max_length=6)


def chat(payload: CivicInput, *, api_key: str) -> dict:
    if not api_key.strip() or len(api_key) > 512:
        raise ValueError("A provider API key is required.")
    if not payload.message.strip() or any(not turn.content.strip() for turn in payload.history):
        raise ValueError("Messages cannot be empty.")
    provider_class = OpenRouterProvider if payload.provider == "openrouter" else GroqProvider
    with provider_class(api_key=api_key) as provider:
        return respond(
            provider,
            MODELS[payload.provider],
            payload.message,
            [turn.model_dump() for turn in payload.history],
        )

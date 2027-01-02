"""Live debate generation for the playground, without storing results on disk."""

from __future__ import annotations

import base64
from dataclasses import asdict
from typing import Any

from pydantic import BaseModel, Field

from applied_ai.media import TtsAiProvider
from applied_ai.providers.openrouter_provider import OpenRouterProvider
from case_studies.autonomous_debate.debate_workflow import generate_debate_audio_in_memory
from case_studies.autonomous_debate.models import ResearchBrief

from .mp3_duration import mp3_frame_duration

MAX_AUDIO_BYTES = 6 * 1024 * 1024


class DebateInput(BaseModel):
    motion: str = Field(min_length=1, max_length=200)
    source: str = Field(min_length=1, max_length=2500)


def generate_debate(payload: DebateInput, *, openrouter_key: str, tts_key: str) -> dict[str, Any]:
    motion, source = payload.motion.strip(), payload.source.strip()
    if not motion or not source:
        raise ValueError("Enter a debate motion and source material.")
    if any(not key.strip() or len(key) > 512 for key in (openrouter_key, tts_key)):
        raise ValueError("Both OpenRouter and TTS.ai API keys are required.")
    brief = ResearchBrief(
        title="User-provided source",
        source="User-provided",
        published_at="",
        facts=(source,),
        topic=motion,
        background=source,
    )
    with (
        OpenRouterProvider(api_key=openrouter_key) as provider,
        TtsAiProvider(api_key=tts_key) as synthesizer,
    ):
        result, audio = generate_debate_audio_in_memory(
            brief,
            provider=provider,
            model="openrouter/free",
            synthesizer=synthesizer,
            duration_reader=mp3_frame_duration,
        )
    if len(audio.mp3) > MAX_AUDIO_BYTES:
        raise ValueError("Generated audio exceeds the size limit.")
    return {
        "topic": result.topic,
        "transcript": [asdict(turn) for turn in result.transcript],
        "audio_base64": base64.b64encode(audio.mp3).decode("ascii"),
        "duration_seconds": audio.duration_seconds,
        "timeline": [asdict(entry) for entry in audio.timeline],
    }

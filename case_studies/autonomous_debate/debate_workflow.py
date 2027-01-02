"""Generate a new debate and spoken audio from a research brief.

Run from the project root: python -m case_studies.autonomous_debate.debate_workflow
Set OPENROUTER_API_KEY and TTS_AI_KEY in the environment or a local .env file.
Each run sends seven prompts to OpenRouter and seven speech requests to TTS.ai.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
from collections.abc import Callable, Mapping, Sequence
from dataclasses import asdict, replace
from pathlib import Path
from typing import Any

from applied_ai.core import ConfigurationError, LLMProvider, LLMRequest, Message
from applied_ai.media import (
    RenderedMP3,
    SpeechSegment,
    SpeechSynthesizer,
    TtsAiProvider,
    render_mp3_segments,
    write_mp3,
)
from applied_ai.providers.factory import read_dotenv
from applied_ai.providers.openrouter_provider import OpenRouterProvider

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from case_studies.autonomous_debate.models import (
    AudioArtifact,
    DebateResult,
    DebateTurn,
    ResearchBrief,
    TurnInstruction,
)

RESEARCH_PATH = Path(__file__).resolve().parent / "data" / "research_disk_polishing_replay.json"


def _read_object(path: Path, label: str) -> Mapping[str, Any]:
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise ValueError(f"Missing {label} fixture: {path.name}") from exc
    except json.JSONDecodeError as exc:
        raise ValueError(f"Invalid JSON in {label} fixture: {path.name}") from exc
    if not isinstance(payload, Mapping):
        raise ValueError(f"{label} fixture must contain a JSON object")
    return payload


def _required_text(payload: Mapping[str, Any], key: str, label: str) -> str:
    value = payload.get(key)
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{label} needs a non-empty {key!r}")
    return value.strip()


def _load_research(path: Path = RESEARCH_PATH) -> ResearchBrief:
    """Read a research JSON file using the same fields as the sample input."""
    payload = _read_object(path, "research")
    signal = payload.get("signal")
    facts_payload = payload.get("facts")
    debate = payload.get("debate")
    if not all(isinstance(value, Mapping) for value in (signal, facts_payload, debate)):
        raise ValueError("Research fixture needs signal, facts, and debate objects")
    facts = facts_payload.get("facts")
    if (
        not isinstance(facts, list)
        or not facts
        or not all(isinstance(fact, str) and fact.strip() for fact in facts)
    ):
        raise ValueError("Research fixture needs a non-empty facts list")
    title = _required_text(signal, "title", "research signal")
    return ResearchBrief(
        title=title,
        source=_required_text(signal, "source", "research signal"),
        published_at=_required_text(signal, "publishedAt", "research signal"),
        facts=tuple(fact.strip() for fact in facts),
        topic=_required_text(debate, "topic", "research debate"),
        background=_required_text(debate, "background", "research debate"),
    )


LIVE_SCHEDULE = (
    TurnInstruction("Marcus", "OPENING", "Introduce the question and the trade-off neutrally."),
    TurnInstruction("Alex", "BUILD", "Make the strongest practical case for the motion."),
    TurnInstruction("Sarah", "BUILD", "Make the strongest case against the motion."),
    TurnInstruction(
        "Marcus", "CLASH", "Ask each side to address the other side's strongest point."
    ),
    TurnInstruction(
        "Alex", "CLASH", "Respond directly to the strongest objection and concede one limit."
    ),
    TurnInstruction(
        "Sarah",
        "CLASH",
        "Respond directly to the strongest supporting point and concede one limit.",
    ),
    TurnInstruction(
        "Marcus",
        "CLOSING",
        "Summarize agreement, disagreement, and one evidence-based next step. Do not pick a winner.",
    ),
)

SPEAKER_VOICES = {"Marcus": "am_adam", "Alex": "bm_george", "Sarah": "af_bella"}


def _live_prompt(
    research: ResearchBrief, instruction: TurnInstruction, transcript: Sequence[DebateTurn]
) -> str:
    history = "\n".join(f"{turn.speaker}: {turn.text}" for turn in transcript[-4:]) or "(none)"
    facts = "\n".join(f"- {fact}" for fact in research.facts)
    return f"""You are {instruction.speaker} in a short technical podcast debate.
Topic: {research.topic}
Reviewed source facts (use only these as factual claims):
{facts}

Phase: {instruction.phase}
Your task: {instruction.task}
Recent transcript:
{history}

Speak in 55 words or fewer. Clearly label uncertain claims as questions or opinions.
Do not invent test results, standards, product capabilities, statistics, or sources."""


def generate_live_debate(
    provider: LLMProvider, model: str, research: ResearchBrief
) -> DebateResult:
    """Generate a seven-turn, fact-bounded debate; audio is deliberately not generated."""
    transcript: list[DebateTurn] = []
    for instruction in LIVE_SCHEDULE:
        response = provider.generate(
            LLMRequest(
                model,
                (Message("user", _live_prompt(research, instruction, transcript)),),
                max_output_tokens=160,
                temperature=0.35,
            )
        )
        text = response.text.strip()
        if not text:
            raise ValueError(f"{instruction.speaker} returned an empty debate turn")
        transcript.append(DebateTurn(instruction.speaker, text, instruction.phase))
    return DebateResult(
        topic=research.topic,
        background=research.background,
        research=research,
        transcript=tuple(transcript),
        debate_package={},
        provider=provider.name,
        model=model,
    )


def generate_from_saved_research(provider: LLMProvider, model: str) -> DebateResult:
    """Load the example input and generate its debate with the supplied provider."""
    research = _load_research()
    return generate_live_debate(provider, model, research)


def synthesize_episode_audio(
    result: DebateResult,
    *,
    output_path: Path,
    synthesizer: SpeechSynthesizer,
    overwrite: bool = False,
    duration_reader: Callable[[bytes], float] | None = None,
) -> DebateResult:
    """Synthesize each turn in order, then save an MP3 and its speaker timeline."""
    options: dict[str, Any] = {}
    if duration_reader is not None:
        options["duration_reader"] = duration_reader
    rendered = render_mp3_segments(
        tuple(SpeechSegment(turn.speaker, turn.text) for turn in result.transcript),
        voices=SPEAKER_VOICES,
        synthesizer=synthesizer,
        **options,
    )
    path = write_mp3(output_path, rendered, overwrite=overwrite)
    return replace(result, audio=AudioArtifact(path, rendered.duration_seconds, rendered.timeline))


def generate_debate_audio(
    research: ResearchBrief,
    *,
    provider: LLMProvider,
    model: str,
    synthesizer: SpeechSynthesizer,
    output_path: Path,
    duration_reader: Callable[[bytes], float] | None = None,
) -> DebateResult:
    """Generate a new transcript, then turn its speaker lines into one audio file."""
    if output_path.suffix.lower() != ".mp3":
        raise ValueError("Audio output path must end in .mp3")
    if output_path.exists():
        raise FileExistsError(f"Audio output already exists: {output_path}")
    result = generate_live_debate(provider, model, research)
    return synthesize_episode_audio(
        result, output_path=output_path, synthesizer=synthesizer, duration_reader=duration_reader
    )


def generate_debate_audio_in_memory(
    research: ResearchBrief,
    *,
    provider: LLMProvider,
    model: str,
    synthesizer: SpeechSynthesizer,
    duration_reader: Callable[[bytes], float] | None = None,
) -> tuple[DebateResult, RenderedMP3]:
    """Generate the debate and audio without saving a result file on the server."""
    result = generate_live_debate(provider, model, research)
    options: dict[str, Any] = {}
    if duration_reader is not None:
        options["duration_reader"] = duration_reader
    audio = render_mp3_segments(
        tuple(SpeechSegment(turn.speaker, turn.text) for turn in result.transcript),
        voices=SPEAKER_VOICES,
        synthesizer=synthesizer,
        **options,
    )
    return result, audio


def main(argv: Sequence[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Generate a new debate and spoken MP3.")
    parser.add_argument("--input", type=Path, default=RESEARCH_PATH, help="Research JSON file.")
    parser.add_argument(
        "--output", type=Path, default=Path("artifacts/autonomous_debate/debate.mp3")
    )
    parser.add_argument("--model", default="openrouter/free", help="OpenRouter model ID.")
    args = parser.parse_args(argv)
    try:
        env = {**read_dotenv(), **os.environ}
        openrouter_key = env.get("OPENROUTER_API_KEY", "").strip()
        tts_key = env.get("TTS_AI_KEY", "").strip()
        if not openrouter_key or not tts_key:
            raise ConfigurationError("Set both OPENROUTER_API_KEY and TTS_AI_KEY.")
        if not args.model.strip():
            raise ValueError("Model ID cannot be empty.")
        if not shutil.which("ffprobe"):
            raise ConfigurationError("ffprobe is required to measure generated audio.")
        research = _load_research(args.input)
        if args.output.suffix.lower() != ".mp3":
            raise ValueError("Audio output path must end in .mp3")
        if args.output.exists():
            raise FileExistsError(f"Audio output already exists: {args.output}")
        with (
            OpenRouterProvider(api_key=openrouter_key) as provider,
            TtsAiProvider(api_key=tts_key) as synthesizer,
        ):
            result = generate_debate_audio(
                research,
                provider=provider,
                model=args.model.strip(),
                synthesizer=synthesizer,
                output_path=args.output,
            )
        assert result.audio is not None
        print(
            json.dumps(
                {
                    "topic": result.topic,
                    "provider": result.provider,
                    "model": result.model,
                    "transcript": [asdict(turn) for turn in result.transcript],
                    "audio": {
                        "path": str(result.audio.path),
                        "duration_seconds": result.audio.duration_seconds,
                        "timeline": [asdict(entry) for entry in result.audio.timeline],
                    },
                },
                indent=2,
                ensure_ascii=False,
            )
        )
    except (ConfigurationError, FileExistsError, ValueError) as exc:
        parser.exit(2, f"Error: {exc}\n")


if __name__ == "__main__":
    main()

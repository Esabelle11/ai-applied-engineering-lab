from __future__ import annotations

import argparse
import json
from collections.abc import Mapping, Sequence
from dataclasses import asdict
from pathlib import Path
from typing import Any

from applied_ai.core import ConfigurationError
from applied_ai.media import (
    TtsAiProvider,
)
from applied_ai.providers.factory import ProviderFactory

from .debate_workflow import (
    LIVE_SCHEDULE as LIVE_SCHEDULE,
)
from .debate_workflow import (
    RESEARCH_PATH as RESEARCH_PATH,
)
from .debate_workflow import (
    _live_prompt as _live_prompt,
)
from .debate_workflow import (
    _load_research,
    _read_object,
    _required_text,
    generate_live_debate,
    synthesize_episode_audio,
)
from .models import AudioArtifact, DebateResult, DebateTurn
from .models import ResearchBrief as ResearchBrief
from .models import TurnInstruction as TurnInstruction

DATA_DIR = Path(__file__).resolve().parent / "data"
EPISODE_PATH = DATA_DIR / "episode_replay.json"
AUDIO_PATH = DATA_DIR / "18ad16d6-8341-4b76-bb61-ed65ef4a1a94.mp3"

PHASE_ORDER = ("OPENING", "BUILD", "CLASH", "CONSOLIDATION", "CLOSING")
REPLAY_SPEAKERS = ("Marcus", "Sarah", "Alex")


def _validate_transcript(payload: object) -> tuple[DebateTurn, ...]:
    if not isinstance(payload, list) or not payload:
        raise ValueError("Episode fixture needs a non-empty transcript list")
    turns: list[DebateTurn] = []
    phase_indexes: list[int] = []
    for index, raw_turn in enumerate(payload, start=1):
        if not isinstance(raw_turn, Mapping):
            raise ValueError(f"Transcript turn {index} must be an object")
        speaker = _required_text(raw_turn, "speaker", f"transcript turn {index}")
        phase = _required_text(raw_turn, "phase", f"transcript turn {index}")
        if speaker not in REPLAY_SPEAKERS:
            raise ValueError(f"Transcript turn {index} has an unsupported speaker: {speaker}")
        if phase not in PHASE_ORDER:
            raise ValueError(f"Transcript turn {index} has an unsupported phase: {phase}")
        turns.append(
            DebateTurn(speaker, _required_text(raw_turn, "text", f"transcript turn {index}"), phase)
        )
        phase_indexes.append(PHASE_ORDER.index(phase))
    if phase_indexes != sorted(phase_indexes):
        raise ValueError("Transcript phases must progress without going backwards")
    if turns[0].speaker != "Marcus" or turns[0].phase != "OPENING":
        raise ValueError("Transcript must begin with the moderator opening")
    if turns[-1].speaker != "Marcus" or turns[-1].phase != "CLOSING":
        raise ValueError("Transcript must end with the moderator closing")
    return tuple(turns)


def replay() -> DebateResult:
    """Load the supplied research record, first saved episode, and its MP3 offline."""
    research = _load_research()
    if research.title != "Disk Polishing Goes Open Source - Hackaday":
        raise ValueError("Replay research fixture is not the selected Hackaday record")
    episode = _read_object(EPISODE_PATH, "episode")
    topic = _required_text(episode, "topic", "episode")
    if topic != research.topic:
        raise ValueError("Episode topic does not match the selected research record")
    duration = episode.get("duration")
    if not isinstance(duration, (int, float)) or duration <= 0:
        raise ValueError("Episode needs a positive numeric duration")
    audio_url = _required_text(episode, "audioUrl", "episode")
    if Path(audio_url).name != AUDIO_PATH.name or not AUDIO_PATH.is_file():
        raise ValueError("The replay audio file is missing or does not match the episode")
    debate_package = episode.get("debatePackage")
    if not isinstance(debate_package, Mapping):
        raise ValueError("Episode needs a debatePackage object")
    return DebateResult(
        topic=topic,
        background=_required_text(episode, "summary", "episode"),
        research=research,
        transcript=_validate_transcript(episode.get("transcript")),
        debate_package=debate_package,
        provider="replay",
        model="stored-episode",
        audio=AudioArtifact(AUDIO_PATH, float(duration)),
    )


def run(*, allow_live: bool = False) -> DebateResult:
    """Run the live director only with explicit authorization; mock mode returns the replay."""
    factory = ProviderFactory()
    if factory.kind == "mock":
        return replay()
    if not allow_live:
        raise ConfigurationError("Live model detected: pass --live, or use --replay instead.")
    selected = factory.create(allow_live=True)
    provider = selected.provider
    try:
        return generate_live_debate(provider, selected.model, _load_research())
    finally:
        close = getattr(provider, "close", None)
        if callable(close):
            close()


def _result_as_dict(result: DebateResult) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "topic": result.topic,
        "background": result.background,
        "research": asdict(result.research),
        "transcript": [asdict(turn) for turn in result.transcript],
        "debatePackage": dict(result.debate_package),
        "provider": result.provider,
        "model": result.model,
        "audio": None,
    }
    if result.audio:
        payload["audio"] = {
            "path": str(result.audio.path),
            "durationSeconds": result.audio.duration_seconds,
            "timeline": [
                {
                    "speaker": entry.speaker,
                    "start": entry.start_seconds,
                    "end": entry.end_seconds,
                    "duration": entry.duration_seconds,
                }
                for entry in result.audio.timeline
            ],
        }
    return payload


def main(argv: Sequence[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        description="Run or replay a compact, grounded podcast debate."
    )
    parser.add_argument("--live", action="store_true", help="Authorize seven live LLM calls.")
    parser.add_argument(
        "--replay", action="store_true", help="Load the saved episode and local MP3."
    )
    parser.add_argument(
        "--synthesize-audio",
        action="store_true",
        help="Authorize tts.ai calls to render the chosen replay or live transcript.",
    )
    parser.add_argument(
        "--audio-output",
        type=Path,
        default=Path("artifacts/autonomous_debate/rendered-debate.mp3"),
        help="MP3 destination for --synthesize-audio (refuses to overwrite by default).",
    )
    parser.add_argument(
        "--overwrite-audio",
        action="store_true",
        help="Allow --synthesize-audio to replace an existing --audio-output file.",
    )
    args = parser.parse_args(argv)

    if args.synthesize_audio:
        if args.replay:
            parser.error("--replay already includes captured audio; do not use --synthesize-audio.")
        if args.live:
            factory = ProviderFactory()
            if factory.kind == "mock":
                parser.error(
                    "--live needs a configured LLM provider; use --replay to render saved audio."
                )
            result = run(allow_live=True)
        else:
            parser.error("--synthesize-audio requires --live.")
        factory = ProviderFactory()
        try:
            with TtsAiProvider(
                api_key=factory.env.get("TTS_AI_KEY"), timeout_seconds=factory.timeout
            ) as synthesizer:
                result = synthesize_episode_audio(
                    result,
                    output_path=args.audio_output,
                    synthesizer=synthesizer,
                    overwrite=args.overwrite_audio,
                )
        except (ConfigurationError, FileExistsError, ValueError) as exc:
            parser.error(str(exc))
        print(json.dumps(_result_as_dict(result), indent=2, ensure_ascii=True))
        return
    if args.replay:
        print(json.dumps(_result_as_dict(replay()), indent=2, ensure_ascii=True))
        return
    factory = ProviderFactory()
    if factory.kind == "mock":
        print("No live LLM model is configured. Run with --replay to inspect the saved episode.")
        return
    if not args.live:
        print("A live LLM model is configured. Run with --live, or use --replay instead.")
        return
    print(json.dumps(_result_as_dict(run(allow_live=True)), indent=2, ensure_ascii=True))


if __name__ == "__main__":
    main()

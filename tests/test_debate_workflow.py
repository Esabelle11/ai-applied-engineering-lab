from __future__ import annotations

import json

import pytest

from applied_ai.core import LLMResponse
from applied_ai.media.tts import SynthesizedSpeech
from case_studies.autonomous_debate import debate_workflow as workflow


def test_new_research_generates_transcript_audio_and_timeline(tmp_path) -> None:
    source = json.loads(workflow.RESEARCH_PATH.read_text(encoding="utf-8"))
    source["signal"]["title"] = "A different source"
    source["debate"]["topic"] = "Should schools plant trees?"
    research_file = tmp_path / "research.json"
    research_file.write_text(json.dumps(source), encoding="utf-8")

    class Provider:
        name = "test"

        def __init__(self):
            self.requests = []

        def generate(self, request):
            self.requests.append(request)
            return LLMResponse(f"Turn {len(self.requests)}", "model", self.name)

    class Synthesizer:
        def __init__(self):
            self.calls = []

        def synthesize(self, text, voice):
            self.calls.append((text, voice))
            return SynthesizedSpeech(text.encode(), voice)

    provider, synthesizer = Provider(), Synthesizer()
    output = tmp_path / "debate.mp3"
    result = workflow.generate_debate_audio(
        workflow._load_research(research_file),
        provider=provider,
        model="model",
        synthesizer=synthesizer,
        output_path=output,
        duration_reader=lambda _: 2.0,
    )
    assert result.topic == "Should schools plant trees?"
    assert len(provider.requests) == len(synthesizer.calls) == len(result.transcript) == 7
    assert "Should schools plant trees?" in provider.requests[0].messages[0].content
    assert [voice for _, voice in synthesizer.calls] == [
        workflow.SPEAKER_VOICES[turn.speaker] for turn in result.transcript
    ]
    assert output.read_bytes() == b"".join(turn.text.encode() for turn in result.transcript)
    assert result.audio is not None
    assert result.audio.duration_seconds == 14.0
    assert result.audio.timeline[-1].end_seconds == 14.0

    with pytest.raises(FileExistsError):
        workflow.generate_debate_audio(
            result.research,
            provider=provider,
            model="model",
            synthesizer=synthesizer,
            output_path=output,
        )
    assert len(provider.requests) == 7


def test_cli_requires_both_keys_before_generating(monkeypatch, capsys) -> None:
    monkeypatch.setattr(workflow, "read_dotenv", lambda: {})
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    monkeypatch.delenv("TTS_AI_KEY", raising=False)
    with pytest.raises(SystemExit, match="2"):
        workflow.main([])
    assert "OPENROUTER_API_KEY and TTS_AI_KEY" in capsys.readouterr().err


def test_cli_wires_live_providers_and_returns_result(monkeypatch, tmp_path, capsys) -> None:
    monkeypatch.setattr(workflow, "read_dotenv", lambda: {})
    monkeypatch.setenv("OPENROUTER_API_KEY", "model-key")
    monkeypatch.setenv("TTS_AI_KEY", "speech-key")
    monkeypatch.setattr(workflow.shutil, "which", lambda _: "/usr/bin/ffprobe")

    class Provider:
        name = "openrouter"

        def __init__(self, *, api_key):
            assert api_key == "model-key"

        def __enter__(self):
            return self

        def __exit__(self, *_args):
            pass

        def generate(self, _request):
            return LLMResponse("A debate turn.", "model", self.name)

    class Synthesizer:
        def __init__(self, *, api_key):
            assert api_key == "speech-key"

        def __enter__(self):
            return self

        def __exit__(self, *_args):
            pass

        def synthesize(self, text, voice):
            return SynthesizedSpeech(text.encode(), voice)

    real_render = workflow.render_mp3_segments
    monkeypatch.setattr(workflow, "OpenRouterProvider", Provider)
    monkeypatch.setattr(workflow, "TtsAiProvider", Synthesizer)
    monkeypatch.setattr(
        workflow,
        "render_mp3_segments",
        lambda segments, **kwargs: real_render(segments, duration_reader=lambda _: 1.0, **kwargs),
    )
    output = tmp_path / "episode.mp3"
    workflow.main(["--output", str(output), "--model", "example/model"])
    payload = json.loads(capsys.readouterr().out)
    assert len(payload["transcript"]) == len(payload["audio"]["timeline"]) == 7
    assert payload["model"] == "example/model"
    assert payload["audio"]["path"] == str(output)
    assert output.is_file()

from __future__ import annotations

import base64

import pytest

pytest.importorskip("fastapi")
from fastapi.testclient import TestClient

from apps.playground.backend import debate_live
from apps.playground.backend.app import PlaygroundConfig, create_app


def test_live_debate_endpoint_requires_opt_in_and_both_keys(monkeypatch) -> None:
    import apps.playground.backend.app as app_module

    called = []

    def fake_generate(payload, *, openrouter_key, tts_key):
        called.append((payload.motion, payload.source, openrouter_key, tts_key))
        return {"transcript": [], "audio_base64": "bXA="}

    monkeypatch.setattr(app_module, "generate_debate", fake_generate)
    body = {"motion": "Should we plant trees?", "source": "The courtyard is unused."}
    with TestClient(create_app(PlaygroundConfig())) as client:
        assert client.post("/api/case-studies/debate", json=body).status_code == 403
    token = "a-strong-test-token"
    with TestClient(create_app(PlaygroundConfig(token=token, enable_live=True))) as client:
        headers = {"Authorization": f"Bearer {token}", "X-OpenRouter-Key": "model-key"}
        assert (
            client.post("/api/case-studies/debate", headers=headers, json=body).status_code == 400
        )
        headers["X-TTS-Key"] = "tts-key"
        response = client.post("/api/case-studies/debate", headers=headers, json=body)
    assert response.status_code == 200
    assert response.json()["quota"]["used"] == 14
    assert called == [(body["motion"], body["source"], "model-key", "tts-key")]


def test_service_wires_supplied_source_and_returns_audio(monkeypatch) -> None:
    from applied_ai.core import LLMResponse
    from applied_ai.media.tts import SynthesizedSpeech
    from case_studies.autonomous_debate import debate_workflow

    class Model:
        name = "openrouter"

        def __init__(self, *, api_key):
            assert api_key == "model-key"

        def __enter__(self):
            return self

        def __exit__(self, *_args):
            pass

        def generate(self, request):
            assert "courtyard" in request.messages[0].content
            return LLMResponse("A debate turn.", "openrouter/free", self.name)

    class Speech:
        def __init__(self, *, api_key):
            assert api_key == "tts-key"

        def __enter__(self):
            return self

        def __exit__(self, *_args):
            pass

        def synthesize(self, text, voice):
            return SynthesizedSpeech(text.encode(), voice)

    real_render = debate_workflow.render_mp3_segments
    monkeypatch.setattr(debate_live, "OpenRouterProvider", Model)
    monkeypatch.setattr(debate_live, "TtsAiProvider", Speech)
    monkeypatch.setattr(
        debate_workflow,
        "render_mp3_segments",
        lambda segments, **kwargs: real_render(
            segments, **{**kwargs, "duration_reader": lambda _: 1.0}
        ),
    )
    result = debate_live.generate_debate(
        debate_live.DebateInput(motion="Plant trees?", source="An unused courtyard exists."),
        openrouter_key="model-key",
        tts_key="tts-key",
    )
    assert len(result["transcript"]) == len(result["timeline"]) == 7
    assert base64.b64decode(result["audio_base64"]) == b"A debate turn." * 7
    assert result["duration_seconds"] == 7

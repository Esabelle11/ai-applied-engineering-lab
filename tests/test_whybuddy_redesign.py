from __future__ import annotations

import json

import pytest

from applied_ai.providers.mock import MockProvider
from case_studies.whybuddy.lesson_workflow import create_lesson
from case_studies.whybuddy.run import REPLAY_PATH


def test_lesson_workflow_generates_script_and_scene_prompts() -> None:
    provider = MockProvider(
        default_text=json.dumps(
            {"script": "Bees collect nectar.", "imagePrompts": ["Bee", "Flower", "Hive"]}
        )
    )
    result = create_lesson(provider, "Why do bees make honey?", model="test")
    assert result.script == "Bees collect nectar."
    assert result.image_prompts == ("Bee", "Flower", "Hive")
    assert provider.call_count == 1


def test_empty_lesson_question_is_rejected_before_call() -> None:
    provider = MockProvider()
    with pytest.raises(ValueError):
        create_lesson(provider, " ")
    assert provider.call_count == 0


def test_sample_endpoint_returns_captured_content() -> None:
    pytest.importorskip("fastapi")
    from fastapi.testclient import TestClient

    from apps.playground.backend.app import PlaygroundConfig, create_app

    with TestClient(create_app(PlaygroundConfig())) as client:
        response = client.get("/api/case-studies/whybuddy-sample")
    saved = json.loads(REPLAY_PATH.read_text(encoding="utf-8"))
    assert response.status_code == 200
    assert response.json() == {key: saved[key] for key in ("question", "script", "imagePrompts")}


def test_live_lesson_endpoint_requires_key_and_live_mode(monkeypatch) -> None:
    pytest.importorskip("fastapi")
    from fastapi.testclient import TestClient

    import apps.playground.backend.app as app_module
    from apps.playground.backend.app import PlaygroundConfig, create_app

    calls = []

    def fake_create(payload, *, api_key):
        calls.append((payload.question, api_key))
        return {
            "question": payload.question,
            "script": "A lesson.",
            "imagePrompts": ["one", "two", "three"],
        }

    monkeypatch.setattr(app_module, "create", fake_create)
    body = {"question": "Why are leaves green?"}
    with TestClient(create_app(PlaygroundConfig())) as client:
        assert client.post("/api/case-studies/whybuddy-lesson", json=body).status_code == 403
    token = "a-strong-test-token"
    with TestClient(create_app(PlaygroundConfig(token=token, enable_live=True))) as client:
        headers = {"Authorization": f"Bearer {token}"}
        assert (
            client.post("/api/case-studies/whybuddy-lesson", headers=headers, json=body).status_code
            == 400
        )
        headers["X-OpenRouter-Key"] = "secret"
        response = client.post("/api/case-studies/whybuddy-lesson", headers=headers, json=body)
    assert response.status_code == 200
    assert response.json()["result"]["script"] == "A lesson."
    assert response.json()["quota"]["used"] == 1
    assert calls == [(body["question"], "secret")]

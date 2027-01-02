from __future__ import annotations

import pytest

pytest.importorskip("fastapi")
from fastapi.testclient import TestClient

from apps.playground.backend import civic_live
from apps.playground.backend.app import PlaygroundConfig, create_app


def test_chat_endpoint_requires_live_access_and_provider_key(monkeypatch) -> None:
    import apps.playground.backend.app as app_module

    calls = []

    def fake_chat(payload, *, api_key):
        calls.append((payload.provider, payload.message, api_key))
        return {"reply": "Hello", "metadata": {"intent": "CHAT"}}

    monkeypatch.setattr(app_module, "chat", fake_chat)
    body = {"provider": "groq", "message": "Hello", "history": []}
    with TestClient(create_app(PlaygroundConfig())) as client:
        assert client.post("/api/case-studies/civic-chat", json=body).status_code == 403
        examples = client.get("/api/case-studies/civic-examples").json()
        assert {item["id"] for item in examples["scenarios"]} == {"information", "report", "chat"}
        assert all(
            "metadata" in message
            for item in examples["scenarios"]
            for message in item["messages"]
            if message["role"] == "assistant"
        )
    token = "a-strong-test-token"
    with TestClient(create_app(PlaygroundConfig(token=token, enable_live=True))) as client:
        headers = {"Authorization": f"Bearer {token}"}
        assert (
            client.post("/api/case-studies/civic-chat", headers=headers, json=body).status_code
            == 400
        )
        headers["X-Civic-Key"] = "secret"
        response = client.post("/api/case-studies/civic-chat", headers=headers, json=body)
        assert response.status_code == 200
        assert response.json()["quota"]["used"] == 2
    assert calls == [("groq", "Hello", "secret")]


@pytest.mark.parametrize("provider_name", ["groq", "openrouter"])
def test_provider_selection_is_fixed_by_application(monkeypatch, provider_name) -> None:
    seen = []

    class Provider:
        def __init__(self, *, api_key):
            seen.append(api_key)

        def __enter__(self):
            return self

        def __exit__(self, *_args):
            pass

    monkeypatch.setattr(civic_live, "GroqProvider", Provider)
    monkeypatch.setattr(civic_live, "OpenRouterProvider", Provider)
    monkeypatch.setattr(
        civic_live, "respond", lambda provider, model, message, history: {"model": model}
    )
    result = civic_live.chat(
        civic_live.CivicInput(provider=provider_name, message="Hello"), api_key="secret"
    )
    assert result["model"] == civic_live.MODELS[provider_name]
    assert seen == ["secret"]

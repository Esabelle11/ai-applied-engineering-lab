from __future__ import annotations

import pytest

pytest.importorskip("fastapi")
from fastapi.testclient import TestClient

from apps.playground.backend import prompt_live
from apps.playground.backend.app import PlaygroundConfig, create_app
from case_studies.prompt_forge.run import captured_portfolio_analysis


def test_sample_and_live_review_endpoint(monkeypatch) -> None:
    import apps.playground.backend.app as app_module

    calls = []
    sample = captured_portfolio_analysis()

    def fake_review(payload, *, api_key):
        calls.append((payload.prompt, api_key))
        return sample

    monkeypatch.setattr(app_module, "review", fake_review)
    body = {"prompt": "Build a portfolio"}
    with TestClient(create_app(PlaygroundConfig())) as client:
        assert client.post("/api/case-studies/prompt-review", json=body).status_code == 403
        response = client.get("/api/case-studies/prompt-sample")
        assert response.status_code == 200
        assert response.json()["analysis"] == sample
        assert "portfolio" in response.json()["prompt"]
    token = "a-strong-test-token"
    with TestClient(create_app(PlaygroundConfig(token=token, enable_live=True))) as client:
        headers = {"Authorization": f"Bearer {token}"}
        assert (
            client.post("/api/case-studies/prompt-review", headers=headers, json=body).status_code
            == 400
        )
        headers["X-OpenRouter-Key"] = "secret"
        response = client.post("/api/case-studies/prompt-review", headers=headers, json=body)
    assert response.status_code == 200
    assert response.json()["result"] == sample
    assert response.json()["quota"]["used"] == 1
    assert calls == [(body["prompt"], "secret")]


def test_live_service_selects_openrouter_and_calls_workflow(monkeypatch) -> None:
    calls = []

    class Provider:
        def __init__(self, *, api_key):
            calls.append(api_key)

        def __enter__(self):
            return self

        def __exit__(self, *_args):
            pass

    monkeypatch.setattr(prompt_live, "OpenRouterProvider", Provider)
    monkeypatch.setattr(prompt_live, "review_prompt", lambda provider, prompt: {"prompt": prompt})
    assert prompt_live.review(prompt_live.PromptInput(prompt="Build a tool"), api_key="key") == {
        "prompt": "Build a tool"
    }
    assert calls == ["key"]

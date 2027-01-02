from __future__ import annotations

import pytest

pytest.importorskip("fastapi")
from fastapi.testclient import TestClient

from apps.playground.backend import math_live
from apps.playground.backend.app import PlaygroundConfig, create_app
from case_studies.loop_tool_agent.data import load_questions


def test_math_endpoint_requires_live_mode_and_key(monkeypatch) -> None:
    import apps.playground.backend.app as app_module

    calls = []

    def fake_solve(payload, *, api_key):
        calls.append((payload.question, payload.dataset_id, api_key))
        return {"answer": "0", "events": []}

    monkeypatch.setattr(app_module, "solve", fake_solve)
    body = {"question": "4 + x = 4", "dataset_id": None}
    with TestClient(create_app(PlaygroundConfig())) as client:
        assert client.post("/api/case-studies/math-run", json=body).status_code == 403
        sample = client.get("/api/case-studies/math-sample").json()
        assert len(sample["attempts"]) == 7 and sample["final_answer"] == "0"
    token = "a-strong-test-token"
    with TestClient(create_app(PlaygroundConfig(token=token, enable_live=True))) as client:
        headers = {"Authorization": f"Bearer {token}"}
        assert (
            client.post("/api/case-studies/math-run", headers=headers, json=body).status_code == 400
        )
        headers["X-OpenRouter-Key"] = "secret"
        response = client.post("/api/case-studies/math-run", headers=headers, json=body)
        assert response.status_code == 200
        assert response.json()["quota"]["used"] == 4
    assert calls == [(body["question"], None, "secret")]


def test_dataset_id_must_match_the_question_before_provider_call(monkeypatch) -> None:
    def forbidden(**_kwargs):
        raise AssertionError("Provider should not be created")

    monkeypatch.setattr(math_live, "OpenRouterProvider", forbidden)
    with pytest.raises(ValueError, match="does not match"):
        math_live.solve(math_live.MathInput(question="different", dataset_id=1), api_key="key")
    assert len(load_questions()) == 50

"""Database-free public playground integration tests."""

from __future__ import annotations

import signal
import time
import uuid
from pathlib import Path
from typing import Any

import pytest

pytest.importorskip("fastapi")
from fastapi.testclient import TestClient

from apps.playground.backend.public_app import PublicConfig, _send_worker_result, create_public_app
from apps.playground.backend.public_store import (
    JobCancelled,
    LimitReached,
    PublicLimits,
    PublicStore,
    SessionInvalid,
)

pytestmark = pytest.mark.skipif(
    not hasattr(signal, "SIGALRM"), reason="Public workers require POSIX deadlines"
)

ORIGIN = "https://testserver"


@pytest.fixture
def dsn() -> bytes:
    # Compatibility name for the common public-app fixture: this is a signing key, not a DSN.
    return b"test-secret-for-public-playground-0123456789"


def create_client(
    dsn: bytes,
    *,
    limits: PublicLimits | None = None,
    worker: Any = None,
    periodic_cleanup: bool = True,
) -> TestClient:
    # CI's isolated PostgreSQL service may use plaintext loopback TCP. Production
    # connection validation is tested separately; inject only the test store.
    limits = limits or PublicLimits()
    config = PublicConfig(dsn, ORIGIN, limits)
    store = PublicStore(dsn, limits)
    if worker is not None:
        app = create_public_app(
            config, store=store, worker=worker, periodic_cleanup=periodic_cleanup
        )
    else:
        app = create_public_app(config, store=store, periodic_cleanup=periodic_cleanup)
    return TestClient(app, base_url=ORIGIN)


def session(client: TestClient) -> str:
    response = client.post("/api/session", headers={"Origin": ORIGIN}, json={})
    assert response.status_code == 200
    return response.json()["token"]


def headers(token: str, job: str | None = None) -> dict[str, str]:
    result = {"Origin": ORIGIN, "Authorization": f"Bearer {token}"}
    if job:
        result["X-Job-ID"] = job
    return result


def test_public_case_media_requires_session(dsn: bytes) -> None:
    with create_client(dsn) as client:
        assert client.get("/api/case-studies/media/whybuddy-video").status_code == 401
        token = session(client)
        response = client.get("/api/case-studies/media/whybuddy-video", headers=headers(token))
        assert response.status_code == 200
        assert response.headers["content-type"].startswith("video/mp4")
        assert (
            client.get("/api/case-studies/media/other", headers=headers(token)).status_code == 404
        )


def test_public_math_dataset_requires_session(dsn: bytes) -> None:
    with create_client(dsn) as client:
        assert client.get("/api/case-studies/math-problems").status_code == 401
        token = session(client)
        response = client.get("/api/case-studies/math-problems", headers=headers(token))
        assert response.status_code == 200
        assert len(response.json()["problems"]) == 50
        assert "expected" not in response.json()["problems"][0]


def test_public_case_calculator_runs_in_worker(dsn: bytes) -> None:
    with create_client(dsn) as client:
        token = session(client)
        result = client.post(
            "/api/run",
            headers=headers(token, uuid.uuid4().hex),
            json={"example_id": "case_math_calculator", "value": "17 * 23 + 9"},
        )
        assert result.status_code == 200
        assert result.json()["result"]["output"] == "400"
        assert len(result.json()["result"]["trace"]) == 2


def fake_debate_worker(pipe: Any, operation: str, payload: dict, key: str, deadline: int) -> None:
    assert operation == "debate" and deadline == 300
    assert key == "model-key" and payload["tts_key"] == "tts-key"
    _send_worker_result(pipe, 200, {"topic": payload["motion"], "audio_base64": "bXA="})
    pipe.close()


def fake_civic_worker(pipe: Any, operation: str, payload: dict, key: str, deadline: int) -> None:
    assert operation == "civic" and deadline == 60
    assert key == "test-key" and payload["provider"] == "groq"
    _send_worker_result(pipe, 200, {"reply": "Hello", "metadata": {"intent": "CHAT"}})
    pipe.close()


def fake_math_worker(pipe: Any, operation: str, payload: dict, key: str, deadline: int) -> None:
    assert operation == "math" and deadline == 120
    assert key == "test-key" and payload["question"] == "2+2"
    _send_worker_result(pipe, 200, {"answer": "4", "events": []})
    pipe.close()


def fake_prompt_worker(pipe: Any, operation: str, payload: dict, key: str, deadline: int) -> None:
    assert operation == "prompt_review" and deadline == 60
    assert key == "test-key" and payload["prompt"] == "Build a portfolio"
    _send_worker_result(pipe, 200, {"score": 35})
    pipe.close()


def fake_whybuddy_worker(pipe: Any, operation: str, payload: dict, key: str, deadline: int) -> None:
    assert operation == "whybuddy_lesson" and deadline == 60
    assert key == "test-key" and payload["question"] == "Why do bees make honey?"
    _send_worker_result(
        pipe,
        200,
        {
            "question": payload["question"],
            "script": "A lesson.",
            "imagePrompts": ["one", "two", "three"],
        },
    )
    pipe.close()


def test_public_whybuddy_lesson_uses_bounded_worker(dsn: bytes) -> None:
    with create_client(dsn, worker=fake_whybuddy_worker) as client:
        token = session(client)
        request_headers = headers(token, uuid.uuid4().hex)
        request_headers["X-OpenRouter-Key"] = "test-key"
        response = client.post(
            "/api/case-studies/whybuddy-lesson",
            headers=request_headers,
            json={"question": "Why do bees make honey?"},
        )
        assert response.status_code == 200, response.text
        assert response.json()["result"]["script"] == "A lesson."
        assert response.json()["quota"]["used"] == 1


def test_public_prompt_review_uses_bounded_worker(dsn: bytes) -> None:
    with create_client(dsn, worker=fake_prompt_worker) as client:
        token = session(client)
        request_headers = headers(token, uuid.uuid4().hex)
        request_headers["X-OpenRouter-Key"] = "test-key"
        response = client.post(
            "/api/case-studies/prompt-review",
            headers=request_headers,
            json={"prompt": "Build a portfolio"},
        )
        assert response.status_code == 200, response.text
        assert response.json()["result"]["score"] == 35
        assert response.json()["quota"]["used"] == 1


def test_public_math_run_uses_bounded_worker(dsn: bytes) -> None:
    with create_client(dsn, worker=fake_math_worker) as client:
        token = session(client)
        request_headers = headers(token, uuid.uuid4().hex)
        request_headers["X-OpenRouter-Key"] = "test-key"
        response = client.post(
            "/api/case-studies/math-run", headers=request_headers, json={"question": "2+2"}
        )
        assert response.status_code == 200, response.text
        assert response.json()["result"]["answer"] == "4"
        assert response.json()["quota"]["used"] == 4


def test_public_civic_chat_requires_key_and_runs_in_worker(dsn: bytes) -> None:
    with create_client(dsn, worker=fake_civic_worker) as client:
        token = session(client)
        request_headers = headers(token, uuid.uuid4().hex)
        body = {"provider": "groq", "message": "Hello", "history": []}
        assert (
            client.post(
                "/api/case-studies/civic-chat", headers=request_headers, json=body
            ).status_code
            == 400
        )
        request_headers["X-Civic-Key"] = "test-key"
        response = client.post("/api/case-studies/civic-chat", headers=request_headers, json=body)
        assert response.status_code == 200, response.text
        assert response.json()["result"]["metadata"]["intent"] == "CHAT"
        assert response.json()["quota"]["used"] == 2


def test_public_debate_requires_keys_and_uses_bounded_worker(dsn: bytes) -> None:
    with create_client(dsn, worker=fake_debate_worker) as client:
        token = session(client)
        request_headers = headers(token, uuid.uuid4().hex)
        body = {"motion": "Plant trees?", "source": "The courtyard is empty."}
        assert (
            client.post("/api/case-studies/debate", headers=request_headers, json=body).status_code
            == 400
        )
        request_headers.update({"X-OpenRouter-Key": "model-key", "X-TTS-Key": "tts-key"})
        response = client.post("/api/case-studies/debate", headers=request_headers, json=body)
        assert response.status_code == 200, response.text
        assert response.json()["result"]["topic"] == body["motion"]
        assert response.json()["quota"]["used"] == 14


def large_debate_worker(pipe: Any, operation: str, payload: dict, key: str, deadline: int) -> None:
    pipe.send((200, {"topic": payload["motion"], "audio_base64": "A" * 4_700_000}))
    pipe.close()


def test_public_debate_streams_large_json_result(dsn: bytes) -> None:
    with create_client(dsn, worker=large_debate_worker) as client:
        token = session(client)
        request_headers = headers(token, uuid.uuid4().hex)
        request_headers.update({"X-OpenRouter-Key": "model-key", "X-TTS-Key": "tts-key"})
        response = client.post(
            "/api/case-studies/debate",
            headers=request_headers,
            json={"motion": "Plant trees?", "source": "The courtyard is empty."},
        )
        assert response.status_code == 200
        assert len(response.content) > 4_500_000
        assert len(response.json()["result"]["audio_base64"]) == 4_700_000
        assert "content-length" not in response.headers


def test_worker_disconnected_pipe_does_not_raise() -> None:
    class ClosedPipe:
        def send(self, _value: object) -> None:
            raise BrokenPipeError

    _send_worker_result(ClosedPipe(), 502, {"message": "safe"})


@pytest.mark.parametrize("periodic_cleanup", [True, False])
def test_public_session_origin_and_safe_demos(dsn: bytes, periodic_cleanup: bool) -> None:
    with create_client(dsn, periodic_cleanup=periodic_cleanup) as client:
        rejected = client.post("/api/session", json={})
        assert rejected.status_code == 403
        assert rejected.headers["cache-control"] == "no-store"
        assert (
            client.post(
                "/api/session", headers={"Origin": ORIGIN, "Transfer-Encoding": "chunked"}, json={}
            ).status_code
            == 413
        )
        assert client.get("/api/settings").status_code == 401
        assert client.get("/api/sdk/download").status_code == 401
        assert client.get("/api/mode", headers={"Host": "evil.example"}).status_code == 400
        token = session(client)
        assert client.post("/api/compare", headers=headers(token), json={}).status_code == 404
        download = client.get("/api/sdk/download", headers=headers(token))
        assert download.status_code == 200
        assert download.headers["content-type"] == "application/zip"
        response = client.get("/api/catalog", headers=headers(token))
        assert response.status_code == 200
        assert {x["id"] for x in response.json()["examples"]} >= {
            "case_prompt_forge",
            "case_citizen_assist",
            "case_debate",
            "case_whybuddy",
            "case_loop_agent",
        }
        job = uuid.uuid4().hex
        result = client.post(
            "/api/run",
            headers=headers(token, job),
            json={"example_id": "case_citizen_assist", "value": "Show CitizenAssist replay"},
        )
        assert result.status_code == 200, result.text
        assert (
            "no report" in result.json()["result"]["notes"].lower()
            or "replay" in result.text.lower()
        )
        changed = client.post(
            "/api/run",
            headers=headers(token, uuid.uuid4().hex),
            json={"example_id": "case_citizen_assist", "value": "a different report"},
        )
        assert changed.status_code == 400
        assert (
            client.post(
                "/api/execute-python", headers=headers(token), json={"code": "1"}
            ).status_code
            == 404
        )
        assert client.post("/api/session/end", headers=headers(token), json={}).status_code == 200
        assert client.get("/api/settings", headers=headers(token)).status_code == 401


@pytest.mark.parametrize(
    ("example_id", "value"),
    [
        ("case_prompt_forge", "Show Prompt Forge replay"),
        ("case_citizen_assist", "Show CitizenAssist replay"),
        ("case_debate", "Show Debate replay"),
        ("case_whybuddy", "Show WhyBuddy replay"),
        ("case_loop_agent", "Show tool loop overview"),
    ],
)
def test_case_demos_run_without_exposing_media_or_paths(
    dsn: bytes, example_id: str, value: str
) -> None:
    with create_client(dsn) as client:
        token = session(client)
        response = client.post(
            "/api/run",
            headers=headers(token, uuid.uuid4().hex),
            json={"example_id": example_id, "value": value},
        )
        assert response.status_code == 200, response.text
        output = response.json()["result"]
        assert output["provider"] in {"replay", "illustration"}
        assert ".mp3" not in output["output"] and ".mp4" not in output["output"]
        assert str(Path(__file__).resolve().parents[1]) not in output["output"]


def slow_worker(
    pipe: Any, _operation: str, _payload: dict[str, Any], _key: str | None, _deadline: int
) -> None:
    time.sleep(5)
    pipe.send((200, {"output": "must not be delivered"}))
    pipe.close()


def test_multiple_origins_require_matching_host_and_origin() -> None:
    class Store:
        def create_session(self) -> str:
            return "test-session"

    config = PublicConfig(
        b"test-secret-for-public-playground-0123456789",
        "https://app.example",
        additional_origins=("https://deployment-example.vercel.app",),
    )
    with TestClient(
        create_public_app(config, store=Store(), periodic_cleanup=False),
        base_url="https://app.example",
    ) as client:
        for host in ("app.example", "deployment-example.vercel.app"):
            assert client.get("/api/mode", headers={"Host": host}).status_code == 200
            assert (
                client.post(
                    "/api/session", headers={"Host": host, "Origin": f"https://{host}"}, json={}
                ).status_code
                == 200
            )
        assert client.get("/api/mode", headers={"Host": "unrelated.vercel.app"}).status_code == 400
        assert (
            client.post(
                "/api/session",
                headers={"Host": "deployment-example.vercel.app", "Origin": "https://app.example"},
                json={},
            ).status_code
            == 403
        )
        assert (
            client.post(
                "/api/session",
                headers={"Host": "app.example", "Origin": "https://unrelated.vercel.app"},
                json={},
            ).status_code
            == 403
        )


def test_signed_session_is_portable_but_accounting_is_instance_local(dsn: bytes) -> None:
    first, second = PublicStore(dsn), PublicStore(dsn)
    token = first.create_session()
    job = first.admit(token, job_id=uuid.uuid4().hex)
    assert first.authorize(token, count=False)["used"] == 1
    assert second.authorize(token, count=False)["used"] == 0
    second.cancel(token, job)
    assert first.active(token, job)  # A different instance cannot cancel the running worker.
    first.cancel(token, job)
    assert not first.active(token, job)
    first.release(token, job)


def test_local_admission_and_session_cancellation_are_atomic(dsn: bytes) -> None:
    limits = PublicLimits(session_units=1, concurrency=1)
    store = PublicStore(dsn, limits)
    token = store.create_session()
    job = store.admit(token, job_id=uuid.uuid4().hex)
    with pytest.raises(LimitReached):
        store.admit(token, job_id=uuid.uuid4().hex)
    store.end_session(token)
    assert not store.active(token, job)
    with pytest.raises(SessionInvalid):
        store.authorize(token)
    store.release(token, job)


def test_cancellation_before_local_admission(dsn: bytes) -> None:
    store = PublicStore(dsn)
    token = store.create_session()
    job = uuid.uuid4().hex
    store.cancel(token, job)
    with pytest.raises(JobCancelled):
        store.admit(token, job_id=job)


def test_session_refresh_and_best_effort_settings(dsn: bytes) -> None:
    with create_client(dsn) as client:
        token = session(client)
        result = client.get("/api/settings", headers=headers(token))
        assert result.status_code == 200
        assert result.json()["quota_scope"] == "instance"
        assert result.json()["cancellation"] == "best-effort"
        refreshed = result.headers["x-session-token"]
        assert PublicStore(dsn).session_id(refreshed) == PublicStore(dsn).session_id(token)
        assert client.get("/api/settings", headers=headers(refreshed)).status_code == 200
        invalid = client.get("/api/settings", headers=headers(refreshed + "x"))
        assert invalid.status_code == 401


def test_vercel_configuration_requires_secret_and_exact_origin(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from apps.playground.backend import vercel_entrypoint

    monkeypatch.delenv("PLAYGROUND_SESSION_SECRET", raising=False)
    monkeypatch.delenv("PLAYGROUND_PUBLIC_ORIGIN", raising=False)
    monkeypatch.setenv("VERCEL_ENV", "preview")
    monkeypatch.setenv("VERCEL_URL", "preview-example.vercel.app")
    with pytest.raises(RuntimeError, match="session secret"):
        vercel_entrypoint.create_vercel_app()
    monkeypatch.setenv("PLAYGROUND_SESSION_SECRET", "x" * 48)
    app = vercel_entrypoint.create_vercel_app()
    with TestClient(app, base_url="https://preview-example.vercel.app") as client:
        assert client.get("/api/health").status_code == 200
        assert client.get("/api/health", headers={"Host": "evil.example"}).status_code == 400
    monkeypatch.setenv("VERCEL_URL", "attacker.example")
    with pytest.raises(RuntimeError, match="hostname"):
        vercel_entrypoint.create_vercel_app()


def test_same_instance_cancellation_stops_worker(dsn: bytes) -> None:
    import threading
    from concurrent.futures import ThreadPoolExecutor

    store = PublicStore(dsn)
    app = create_public_app(PublicConfig(dsn, ORIGIN), store=store, worker=slow_worker)
    with TestClient(app, base_url=ORIGIN) as client:
        token = session(client)
        job = uuid.uuid4().hex
        started = threading.Event()

        def execute_slow() -> Any:
            started.set()
            return client.post(
                "/api/run",
                headers=headers(token, job),
                json={"example_id": "prompt_template", "value": "testing"},
            )

        with ThreadPoolExecutor(max_workers=1) as executor:
            future = executor.submit(execute_slow)
            assert started.wait(2)
            deadline = time.monotonic() + 3
            while not store.active(token, job) and time.monotonic() < deadline:
                time.sleep(0.01)
            assert store.active(token, job)
            result = client.post("/api/cancel", headers=headers(token, job), json={})
            assert result.status_code == 200
            response = future.result(timeout=5)
            assert response.status_code == 409
            assert "must not be delivered" not in response.text


def test_job_can_finish_after_original_token_expires(
    monkeypatch: pytest.MonkeyPatch, dsn: bytes
) -> None:
    from apps.playground.backend import public_store, stateless_session

    now = [1000.0]
    monkeypatch.setattr(public_store.time, "time", lambda: now[0])
    monkeypatch.setattr(stateless_session.time, "time", lambda: now[0])
    store = PublicStore(dsn)
    token = store.create_session()
    now[0] += 1790
    job = store.admit(token, job_id=uuid.uuid4().hex)
    now[0] += 11
    assert store.finish(token, job)
    assert store.quota_for_job(token, job)["used"] == 1
    store.release(token, job)

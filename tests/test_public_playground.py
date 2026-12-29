"""Integration tests require a disposable PostgreSQL database via test DSN."""

from __future__ import annotations

import os
import threading
import time
import uuid
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

import pytest

pytest.importorskip("fastapi")
pytest.importorskip("psycopg")
import psycopg
from fastapi.testclient import TestClient
from psycopg import sql
from psycopg.conninfo import make_conninfo

from apps.playground.backend.public_app import PublicConfig, _send_worker_result, create_public_app
from apps.playground.backend.public_store import (
    JobCancelled,
    LimitReached,
    PublicLimits,
    PublicStore,
    SessionInvalid,
)

ORIGIN = "https://testserver"


@pytest.fixture
def dsn() -> Iterator[str]:
    source = os.environ.get("AI_LAB_TEST_POSTGRES_DSN")
    if not source:
        pytest.skip("Set AI_LAB_TEST_POSTGRES_DSN to a disposable PostgreSQL database")
    schema = "playground_test_" + uuid.uuid4().hex
    with psycopg.connect(source, autocommit=True) as conn:
        conn.execute(sql.SQL("CREATE SCHEMA {} ").format(sql.Identifier(schema)))
    try:
        yield make_conninfo(source, options=f"-c search_path={schema}")
    finally:
        with psycopg.connect(source, autocommit=True) as conn:
            conn.execute(sql.SQL("DROP SCHEMA {} CASCADE").format(sql.Identifier(schema)))


def create_client(
    dsn: str,
    *,
    limits: PublicLimits | None = None,
    worker: Any = None,
    periodic_cleanup: bool = True,
) -> TestClient:
    # CI's isolated PostgreSQL service may use plaintext loopback TCP. Production
    # connection validation is tested separately; inject only the test store.
    limits = limits or PublicLimits()
    config = PublicConfig("host=/tmp dbname=unused", ORIGIN, limits)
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


def test_public_config_requires_https_and_verified_remote_database() -> None:
    with pytest.raises(ValueError, match="HTTPS"):
        PublicConfig("host=/tmp dbname=test", "http://testserver")
    with pytest.raises(ValueError, match="verify-full"):
        PublicConfig("host=db.example dbname=test sslmode=prefer", ORIGIN)
    with pytest.raises(ValueError, match="hostaddr"):
        PublicConfig("host=/tmp hostaddr=127.0.0.1 dbname=test", ORIGIN)
    PublicConfig("host=db.example dbname=test sslmode=verify-full", ORIGIN)


def test_worker_disconnected_pipe_does_not_raise() -> None:
    class ClosedPipe:
        def send(self, _value: object) -> None:
            raise BrokenPipeError

    _send_worker_result(ClosedPipe(), 502, {"message": "safe"})


@pytest.mark.parametrize("periodic_cleanup", [True, False])
def test_public_session_origin_and_safe_demos(dsn: str, periodic_cleanup: bool) -> None:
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


def test_public_model_key_and_session_isolation(dsn: str) -> None:
    with create_client(dsn) as first, create_client(dsn) as second:
        a, b = session(first), session(second)
        job = uuid.uuid4().hex
        denied = first.post(
            "/api/run",
            headers=headers(a, job),
            json={"example_id": "generation", "value": "hello", "live": True},
        )
        assert denied.status_code == 400
        paid = first.post(
            "/api/run",
            headers={**headers(a, job), "X-OpenRouter-Key": "fake-secret"},
            json={
                "example_id": "generation",
                "value": "hello",
                "live": True,
                "model": "example/paid",
            },
        )
        assert paid.status_code == 400 and "fake-secret" not in paid.text
        store = PublicStore(dsn)
        private_job = store.admit(a)
        store.cancel(b, private_job)
        assert store.active(a, private_job)
        store.cancel(a, private_job)
        assert not store.active(a, private_job)
        store.release(a, private_job)
        with psycopg.connect(dsn) as conn:
            rows = repr(conn.execute("SELECT * FROM playground_sessions").fetchall())
            rows += repr(conn.execute("SELECT * FROM playground_jobs").fetchall())
        assert a not in rows and b not in rows and "fake-secret" not in rows and "hello" not in rows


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
    dsn: str, example_id: str, value: str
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


def test_global_limits_survive_session_deletion_and_are_atomic(dsn: str) -> None:
    limits = PublicLimits(global_units_per_minute=2, concurrency=2)
    first, second = PublicStore(dsn, limits), PublicStore(dsn, limits)
    tokens = [first.create_session() for _ in range(8)]
    barrier = threading.Barrier(len(tokens))

    def admit(i: int) -> str | None:
        barrier.wait(timeout=5)
        try:
            return (first if i % 2 else second).admit(tokens[i])
        except LimitReached:
            return None

    with ThreadPoolExecutor(max_workers=8) as pool:
        jobs = list(pool.map(admit, range(8)))
    assert sum(job is not None for job in jobs) == 2
    for token, job in zip(tokens, jobs, strict=True):
        if job:
            first.end_session(token)
            assert not first.active(token, job)
            first.release(token, job)
    with pytest.raises(LimitReached):
        second.admit(second.create_session())


def test_expiration_invalidates_session_and_jobs(dsn: str) -> None:
    store = PublicStore(dsn)
    token = store.create_session()
    job = store.admit(token)
    with psycopg.connect(dsn) as conn:
        conn.execute(
            "UPDATE playground_sessions SET expires = 0 WHERE digest = %s", (store._digest(token),)
        )
    with pytest.raises(SessionInvalid):
        store.authorize(token, touch=True)
    assert not store.active(token, job)
    assert not store.finish(token, job)
    store.release(token, job)
    store.cleanup()


def test_request_limit_is_shared_and_cancel_remains_available(dsn: str) -> None:
    limits = PublicLimits(requests_per_session_per_minute=2)
    first, second = PublicStore(dsn, limits), PublicStore(dsn, limits)
    token = first.create_session()
    job = first.admit(token)
    first.authorize(token)
    second.authorize(token)
    with pytest.raises(LimitReached):
        first.authorize(token)
    # An exhausted request budget must not prevent a user from cancelling.
    second.authorize(token, count=False)
    second.cancel(token, job)
    assert not first.active(token, job)
    first.release(token, job)


def test_cancel_before_admission_does_not_start_work(dsn: str) -> None:
    first, second = PublicStore(dsn), PublicStore(dsn)
    token = first.create_session()
    job = uuid.uuid4().hex
    second.cancel(token, job)
    with pytest.raises(JobCancelled):
        first.admit(token, job_id=job)
    assert not first.active(token, job)
    assert first.authorize(token)["used"] == 0


def test_multiple_early_cancellations_and_bounded_fallback(dsn: str) -> None:
    first, second = PublicStore(dsn), PublicStore(dsn)
    token = first.create_session()
    jobs = [uuid.uuid4().hex for _ in range(2)]
    for job in jobs:
        second.cancel(token, job)
    for job in jobs:
        with pytest.raises(JobCancelled):
            first.admit(token, job_id=job)

    # A flood of early stops must remain bounded and fail closed rather than
    # allow an unrecorded cancelled request to start.
    digest = first._digest(token)
    with psycopg.connect(dsn) as conn:
        now = first._lock(conn)
        conn.cursor().executemany(
            "INSERT INTO playground_jobs VALUES (%s, %s, %s, %s, 0, 'cancelled')",
            [(uuid.uuid4().hex, digest, now, now + 25) for _ in range(118)],
        )
    last_job = uuid.uuid4().hex
    second.cancel(token, last_job)
    with pytest.raises(SessionInvalid):
        first.admit(token, job_id=last_job)


def slow_worker(
    pipe: Any, _operation: str, _payload: dict[str, Any], _key: str | None, _deadline: int
) -> None:
    time.sleep(5)
    pipe.send((200, {"output": "must not be delivered"}))
    pipe.close()


def test_cross_instance_cancellation_stops_worker_and_discards_result(dsn: str) -> None:
    with create_client(dsn, worker=slow_worker) as first, create_client(dsn) as second:
        token = session(first)
        job = uuid.uuid4().hex
        responses: list[Any] = []

        def run() -> None:
            responses.append(
                first.post(
                    "/api/run",
                    headers=headers(token, job),
                    json={"example_id": "generation", "value": "hello"},
                )
            )

        thread = threading.Thread(target=run)
        thread.start()
        try:
            store = PublicStore(dsn)
            deadline = time.monotonic() + 4
            while time.monotonic() < deadline and not store.active(token, job):
                time.sleep(0.05)
            assert store.active(token, job)
            response = second.post("/api/cancel", headers=headers(token, job), json={})
            assert response.status_code == 200
            thread.join(4)
            assert not thread.is_alive()
            assert responses[0].status_code == 409
            assert "must not be delivered" not in responses[0].text
        finally:
            thread.join(6)


def test_expired_session_stops_worker_and_discards_late_result(dsn: str) -> None:
    with create_client(dsn, worker=slow_worker) as client:
        token = session(client)
        job = uuid.uuid4().hex
        responses: list[Any] = []

        def run() -> None:
            responses.append(
                client.post(
                    "/api/run",
                    headers=headers(token, job),
                    json={"example_id": "generation", "value": "hello"},
                )
            )

        thread = threading.Thread(target=run)
        thread.start()
        try:
            store = PublicStore(dsn)
            deadline = time.monotonic() + 4
            while time.monotonic() < deadline and not store.active(token, job):
                time.sleep(0.05)
            assert store.active(token, job)
            with psycopg.connect(dsn) as conn:
                conn.execute(
                    "UPDATE playground_sessions SET expires = 0 WHERE digest = %s",
                    (store._digest(token),),
                )
            thread.join(4)
            assert not thread.is_alive()
            assert responses[0].status_code == 409
            assert "must not be delivered" not in responses[0].text
        finally:
            thread.join(6)


def test_vercel_preview_uses_verified_tls_and_deployment_origin(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    from psycopg.conninfo import conninfo_to_dict

    from apps.playground.backend import vercel_entrypoint

    ca = "-----BEGIN CERTIFICATE-----\nTEST-CERTIFICATE\n-----END CERTIFICATE-----"
    monkeypatch.setenv("PLAYGROUND_DATABASE_URL", "host=db.example dbname=test sslmode=verify-full")
    monkeypatch.setenv("PLAYGROUND_DATABASE_CA_PEM", ca)
    monkeypatch.setenv("VERCEL_ENV", "preview")
    monkeypatch.setenv("VERCEL_URL", "preview-example.vercel.app")
    monkeypatch.delenv("PLAYGROUND_PUBLIC_ORIGIN", raising=False)
    monkeypatch.setattr(vercel_entrypoint.tempfile, "tempdir", str(tmp_path))
    captured: dict[str, object] = {}

    def create(config, *, periodic_cleanup):
        captured["config"] = config
        captured["periodic_cleanup"] = periodic_cleanup
        return "app"

    monkeypatch.setattr(vercel_entrypoint, "create_public_app", create)
    assert vercel_entrypoint.create_vercel_app() == "app"
    config = captured["config"]
    assert config.origin == "https://preview-example.vercel.app"
    assert captured["periodic_cleanup"] is False
    params = conninfo_to_dict(config.database_url)
    assert params["sslmode"] == "verify-full"
    assert Path(params["sslrootcert"]).read_text(encoding="ascii").strip() == ca


def test_vercel_production_adds_only_its_deployment_origin(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    from apps.playground.backend import vercel_entrypoint

    monkeypatch.setenv("PLAYGROUND_DATABASE_URL", "host=db.example dbname=test sslmode=verify-full")
    monkeypatch.setenv(
        "PLAYGROUND_DATABASE_CA_PEM", "-----BEGIN CERTIFICATE-----\nTEST\n-----END CERTIFICATE-----"
    )
    monkeypatch.setenv("PLAYGROUND_PUBLIC_ORIGIN", "https://app.example")
    monkeypatch.setenv("VERCEL_ENV", "production")
    monkeypatch.setenv("VERCEL_URL", "deployment-example.vercel.app")
    monkeypatch.setattr(vercel_entrypoint.tempfile, "tempdir", str(tmp_path))
    captured: dict[str, Any] = {}

    def create(config: PublicConfig, *, periodic_cleanup: bool) -> str:
        captured["config"] = config
        return "app"

    monkeypatch.setattr(vercel_entrypoint, "create_public_app", create)
    vercel_entrypoint.create_vercel_app()
    assert captured["config"].origin == "https://app.example"
    assert captured["config"].additional_origins == ("https://deployment-example.vercel.app",)
    monkeypatch.setenv("VERCEL_URL", "attacker.example")
    with pytest.raises(RuntimeError, match="hostname is invalid"):
        vercel_entrypoint.create_vercel_app()


def test_multiple_origins_require_matching_host_and_origin() -> None:
    class Store:
        def create_session(self) -> str:
            return "test-session"

    config = PublicConfig(
        "host=/tmp dbname=unused",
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


def test_vercel_configuration_fails_closed(monkeypatch: pytest.MonkeyPatch) -> None:
    from apps.playground.backend import vercel_entrypoint

    monkeypatch.delenv("PLAYGROUND_DATABASE_URL", raising=False)
    monkeypatch.delenv("PLAYGROUND_PUBLIC_ORIGIN", raising=False)
    monkeypatch.delenv("PLAYGROUND_DATABASE_CA_PEM", raising=False)
    monkeypatch.delenv("VERCEL_URL", raising=False)
    with pytest.raises(RuntimeError, match="must be configured"):
        vercel_entrypoint.create_vercel_app()
    monkeypatch.setenv("PLAYGROUND_DATABASE_URL", "host=db.example dbname=test sslmode=require")
    monkeypatch.setenv("PLAYGROUND_PUBLIC_ORIGIN", "https://preview.example")
    monkeypatch.setenv(
        "PLAYGROUND_DATABASE_CA_PEM", "-----BEGIN CERTIFICATE-----\nTEST\n-----END CERTIFICATE-----"
    )
    with pytest.raises(RuntimeError, match="must specify sslmode=verify-full"):
        vercel_entrypoint.create_vercel_app()


def test_vercel_database_failure_does_not_expose_credentials(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    from apps.playground.backend import vercel_entrypoint

    monkeypatch.setenv(
        "PLAYGROUND_DATABASE_URL",
        "host=db.example user=test password=private-value sslmode=verify-full",
    )
    monkeypatch.setenv("PLAYGROUND_PUBLIC_ORIGIN", "https://preview.example")
    monkeypatch.setenv(
        "PLAYGROUND_DATABASE_CA_PEM", "-----BEGIN CERTIFICATE-----\nTEST\n-----END CERTIFICATE-----"
    )
    monkeypatch.setattr(vercel_entrypoint.tempfile, "tempdir", str(tmp_path))

    def fail(*args: Any, **kwargs: Any) -> None:
        raise psycopg.OperationalError("private-value")

    monkeypatch.setattr(vercel_entrypoint, "create_public_app", fail)
    with pytest.raises(
        RuntimeError, match="PostgreSQL connection or database initialization failed"
    ) as exc:
        vercel_entrypoint.create_vercel_app()
    assert "private-value" not in str(exc.value)
    assert not list(tmp_path.iterdir())

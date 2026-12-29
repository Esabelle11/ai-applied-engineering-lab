"""Durable workflow behavior across restarts, errors, and competing workers."""

from __future__ import annotations

import threading
from pathlib import Path

import pytest

from applied_ai.orchestration import GraphNode, GraphSnapshot, StateGraph
from applied_ai.orchestration.persistence import (
    WorkflowCheckpointError,
    WorkflowConflictError,
    WorkflowStore,
)


def graph() -> StateGraph:
    return StateGraph(
        {
            "one": GraphNode(lambda _: ({"a": "1"}, "two")),
            "two": GraphNode(lambda _: ({"b": "2"}, None)),
        },
        "one",
    )


def test_resume_across_store_restarts(tmp_path: Path) -> None:
    path = tmp_path / "workflow.db"
    store = WorkflowStore.sqlite(path)
    store.create("run", "v1", GraphSnapshot("one", {}))
    assert store.resume("run", "v1", graph(), max_steps=1).next_node == "two"
    status, snapshot = WorkflowStore.sqlite(path).inspect("run", "v1")
    assert status == "ready" and snapshot.data == {"a": "1"}
    result = WorkflowStore.sqlite(path).resume("run", "v1", graph())
    assert result.completed and result.data == {"a": "1", "b": "2"}
    with pytest.raises(WorkflowCheckpointError):
        store.inspect("run", "different-graph")


def test_sqlite_checkpoint_survives_process_exit(tmp_path: Path) -> None:
    import subprocess
    import sys

    path = tmp_path / "restart.db"
    script = (
        "from applied_ai import GraphSnapshot, WorkflowStore; import sys; "
        "WorkflowStore.sqlite(sys.argv[1]).create('run', 'v1', GraphSnapshot('one', {}))"
    )
    subprocess.run([sys.executable, "-c", script, str(path)], check=True)
    assert WorkflowStore.sqlite(path).resume("run", "v1", graph()).completed


def test_uncertain_step_requires_explicit_resolution(tmp_path: Path) -> None:
    store = WorkflowStore.sqlite(tmp_path / "state.db")
    store.create("run", "v1", GraphSnapshot("one", {}))

    def fail(_: object) -> tuple[dict[str, str], None]:
        raise RuntimeError("external outcome unknown")

    with pytest.raises(RuntimeError):
        store.resume("run", "v1", StateGraph({"one": GraphNode(fail)}, "one"))
    status, snapshot = store.inspect("run", "v1")
    assert status == "uncertain"
    with pytest.raises(WorkflowConflictError):
        store.resume("run", "v1", graph())
    store.resolve_uncertain("run", snapshot)
    assert store.resume("run", "v1", graph()).completed


def test_concurrent_resume_is_rejected(tmp_path: Path) -> None:
    path = tmp_path / "state.db"
    store = WorkflowStore.sqlite(path)
    store.create("run", "v1", GraphSnapshot("one", {}))
    started, release = threading.Event(), threading.Event()

    def wait(_: object) -> tuple[dict[str, str], None]:
        started.set()
        assert release.wait(5)
        return {"ok": "yes"}, None

    worker_graph = StateGraph({"one": GraphNode(wait)}, "one")
    errors: list[BaseException] = []

    def run() -> None:
        try:
            store.resume("run", "v1", worker_graph)
        except BaseException as exc:
            errors.append(exc)

    thread = threading.Thread(target=run)
    thread.start()
    try:
        assert started.wait(5)
        with pytest.raises(WorkflowConflictError):
            WorkflowStore.sqlite(path).resume("run", "v1", worker_graph)
    finally:
        release.set()
        thread.join(5)
    assert not errors


def test_invalid_checkpoint_is_rejected() -> None:
    with pytest.raises(WorkflowCheckpointError):
        WorkflowStore._decode('{"schema": 1, "data": "bad"}')


def test_postgres_round_trip_when_configured() -> None:
    import os
    import uuid

    dsn = os.environ.get("AI_LAB_TEST_POSTGRES_DSN")
    if not dsn:
        pytest.skip("Set AI_LAB_TEST_POSTGRES_DSN and install psycopg for PostgreSQL tests")
    pytest.importorskip("psycopg")
    store = WorkflowStore.postgres(dsn)
    run_id = uuid.uuid4().hex
    try:
        store.create(run_id, "v1", GraphSnapshot("one", {}))
        assert store.resume(run_id, "v1", graph(), max_steps=1).next_node == "two"
        assert WorkflowStore.postgres(dsn).resume(run_id, "v1", graph()).completed
        with pytest.raises(WorkflowCheckpointError):
            store.inspect(run_id, "wrong-version")
    finally:
        with store._transaction() as conn:
            conn.execute(store._sql("DELETE FROM ai_workflows WHERE run_id = ?"), (run_id,))


def test_postgres_uncertain_and_competing_resume_when_configured() -> None:
    import os
    import uuid

    dsn = os.environ.get("AI_LAB_TEST_POSTGRES_DSN")
    if not dsn:
        pytest.skip("Set AI_LAB_TEST_POSTGRES_DSN and install psycopg for PostgreSQL tests")
    pytest.importorskip("psycopg")
    store = WorkflowStore.postgres(dsn)
    run_id = uuid.uuid4().hex
    started, release = threading.Event(), threading.Event()
    errors: list[BaseException] = []

    def fail(_: object) -> tuple[dict[str, str], None]:
        started.set()
        assert release.wait(5)
        raise RuntimeError("unknown external outcome")

    worker_graph = StateGraph({"one": GraphNode(fail)}, "one")
    store.create(run_id, "v1", GraphSnapshot("one", {}))

    def work() -> None:
        try:
            store.resume(run_id, "v1", worker_graph)
        except BaseException as exc:
            errors.append(exc)

    thread = threading.Thread(target=work)
    thread.start()
    try:
        assert started.wait(5)
        with pytest.raises(WorkflowConflictError):
            WorkflowStore.postgres(dsn).resume(run_id, "v1", worker_graph)
        release.set()
        thread.join(5)
        assert len(errors) == 1 and isinstance(errors[0], RuntimeError)
        status, snapshot = store.inspect(run_id, "v1")
        assert status == "uncertain"
        with pytest.raises(WorkflowConflictError):
            store.resume(run_id, "v1", graph())
        store.resolve_uncertain(run_id, snapshot)
        assert store.resume(run_id, "v1", graph()).completed
    finally:
        release.set()
        thread.join(5)
        with store._transaction() as conn:
            conn.execute(store._sql("DELETE FROM ai_workflows WHERE run_id = ?"), (run_id,))


def test_client_closes_only_owned_provider() -> None:
    from types import SimpleNamespace
    from unittest.mock import patch

    from applied_ai import AppliedAIClient

    class Provider:
        closed = 0

        def close(self) -> None:
            self.closed += 1

    provider = Provider()
    with patch("applied_ai.client.ProviderFactory") as factory:
        factory.return_value.create.return_value = SimpleNamespace(provider=provider, model="test")
        with AppliedAIClient.from_environment() as owned:
            assert owned.provider is provider
        owned.close()
    assert provider.closed == 1
    with AppliedAIClient(provider, "test"):
        pass
    assert provider.closed == 1

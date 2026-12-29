"""Durable, explicit workflow resume with SQLite and optional PostgreSQL.

Nodes are registered by application code, never deserialized from a checkpoint.
External side effects are not transactional with a checkpoint. A running process
must be confirmed stopped before an operator calls ``recover_interrupted``.
"""

from __future__ import annotations

import json
import os
import sqlite3
import uuid
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from importlib import import_module
from pathlib import Path
from typing import Any

from applied_ai.orchestration import GraphSnapshot, StateGraph


class WorkflowConflictError(RuntimeError):
    """Workflow is running, requires resolution, or its owner changed."""


class WorkflowCheckpointError(ValueError):
    """A checkpoint is corrupt or incompatible with the supplied graph."""


class WorkflowStore:
    """Store versioned snapshots; each operation uses an independent transaction."""

    def __init__(self, connect: Callable[[], Any], *, postgres: bool = False) -> None:
        self._connect = connect
        self._placeholder = "%s" if postgres else "?"
        with self._transaction() as conn:
            conn.execute(
                "CREATE TABLE IF NOT EXISTS ai_workflows ("
                "run_id TEXT PRIMARY KEY, graph_version TEXT NOT NULL, "
                "snapshot TEXT NOT NULL, status TEXT NOT NULL, "
                "owner TEXT, inflight INTEGER NOT NULL DEFAULT 0)"
            )

    @classmethod
    def sqlite(cls, path: str | Path) -> WorkflowStore:
        if str(path) == ":memory:":
            raise ValueError("Use a file path; in-memory SQLite cannot survive a restart")
        database = Path(path).absolute()
        try:
            fd = os.open(database, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        except FileExistsError:
            pass
        else:
            os.close(fd)
        return cls(lambda: sqlite3.connect(str(database), timeout=30))

    @classmethod
    def postgres(cls, dsn: str) -> WorkflowStore:
        try:
            psycopg = import_module("psycopg")
        except ImportError as exc:
            raise ImportError("PostgreSQL requires the optional psycopg package") from exc
        return cls(lambda: psycopg.connect(dsn, client_encoding="UTF8"), postgres=True)

    @contextmanager
    def _transaction(self) -> Iterator[Any]:
        conn = self._connect()
        try:
            yield conn
            conn.commit()
        except BaseException:
            conn.rollback()
            raise
        finally:
            conn.close()

    def _sql(self, query: str) -> str:
        return query.replace("?", self._placeholder)

    @staticmethod
    def _encode(snapshot: GraphSnapshot) -> str:
        return json.dumps(
            {
                "schema": 1,
                "next_node": snapshot.next_node,
                "data": dict(snapshot.data),
                "history": list(snapshot.history),
            },
            ensure_ascii=False,
            allow_nan=False,
        )

    @staticmethod
    def _decode(raw: str) -> GraphSnapshot:
        try:
            value = json.loads(raw)
            if not isinstance(value, dict) or value.get("schema") != 1:
                raise ValueError("Unsupported checkpoint schema")
            node, data, history = value["next_node"], value["data"], value["history"]
            if node is not None and not isinstance(node, str):
                raise ValueError("Invalid next node")
            if not isinstance(data, dict) or not all(
                isinstance(k, str) and isinstance(v, str) for k, v in data.items()
            ):
                raise ValueError("Invalid state")
            if not isinstance(history, list) or not all(isinstance(x, str) for x in history):
                raise ValueError("Invalid history")
            return GraphSnapshot(node, data, tuple(history))
        except (KeyError, TypeError, ValueError) as exc:
            raise WorkflowCheckpointError("Invalid or incompatible checkpoint") from exc

    def create(self, run_id: str, graph_version: str, snapshot: GraphSnapshot) -> None:
        if not run_id.strip() or not graph_version.strip():
            raise ValueError("run_id and graph_version are required")
        with self._transaction() as conn:
            conn.execute(
                self._sql(
                    "INSERT INTO ai_workflows "
                    "(run_id, graph_version, snapshot, status, inflight) VALUES (?, ?, ?, ?, 0)"
                ),
                (
                    run_id,
                    graph_version,
                    self._encode(snapshot),
                    "complete" if snapshot.completed else "ready",
                ),
            )

    def inspect(self, run_id: str, graph_version: str) -> tuple[str, GraphSnapshot]:
        with self._transaction() as conn:
            row = conn.execute(
                self._sql(
                    "SELECT graph_version, snapshot, status FROM ai_workflows WHERE run_id = ?"
                ),
                (run_id,),
            ).fetchone()
        if row is None:
            raise KeyError(run_id)
        if row[0] != graph_version:
            raise WorkflowCheckpointError("Graph version does not match checkpoint")
        return str(row[2]), self._decode(row[1])

    def recover_interrupted(self, run_id: str) -> str:
        """Recover only after independently confirming the prior worker is stopped.

        An in-flight step is uncertain and requires explicit developer resolution.
        """
        with self._transaction() as conn:
            cursor = conn.execute(
                self._sql(
                    "UPDATE ai_workflows SET status = CASE WHEN inflight = 1 "
                    "THEN 'uncertain' ELSE 'ready' END, owner = NULL WHERE run_id = ? "
                    "AND status = 'running'"
                ),
                (run_id,),
            )
            if cursor.rowcount != 1:
                raise WorkflowConflictError("Workflow is not running")
            row = conn.execute(
                self._sql("SELECT status FROM ai_workflows WHERE run_id = ?"), (run_id,)
            ).fetchone()
            return str(row[0])

    def resolve_uncertain(self, run_id: str, snapshot: GraphSnapshot) -> None:
        """The caller supplies the reconciled state and next step after inspecting external effects."""
        with self._transaction() as conn:
            cursor = conn.execute(
                self._sql(
                    "UPDATE ai_workflows SET snapshot = ?, status = ?, "
                    "inflight = 0 WHERE run_id = ? AND status = 'uncertain'"
                ),
                (self._encode(snapshot), "complete" if snapshot.completed else "ready", run_id),
            )
            if cursor.rowcount != 1:
                raise WorkflowConflictError("Workflow is not awaiting resolution")

    def resume(
        self, run_id: str, graph_version: str, graph: StateGraph, *, max_steps: int = 10
    ) -> GraphSnapshot:
        if max_steps < 1:
            raise ValueError("max_steps must be positive")
        status, snapshot = self.inspect(run_id, graph_version)
        if status == "complete":
            return snapshot
        owner = uuid.uuid4().hex
        with self._transaction() as conn:
            cursor = conn.execute(
                self._sql(
                    "UPDATE ai_workflows SET status = 'running', owner = ? "
                    "WHERE run_id = ? AND graph_version = ? AND status = 'ready'"
                ),
                (owner, run_id, graph_version),
            )
            if cursor.rowcount != 1:
                raise WorkflowConflictError("Workflow is already running or requires resolution")
            row = conn.execute(
                self._sql("SELECT snapshot FROM ai_workflows WHERE run_id = ?"), (run_id,)
            ).fetchone()
            snapshot = self._decode(row[0])
        try:
            for _ in range(max_steps):
                with self._transaction() as conn:
                    cursor = conn.execute(
                        self._sql(
                            "UPDATE ai_workflows SET inflight = 1 "
                            "WHERE run_id = ? AND status = 'running' AND owner = ?"
                        ),
                        (run_id, owner),
                    )
                    if cursor.rowcount != 1:
                        raise WorkflowConflictError("Workflow ownership changed")
                snapshot = graph.execute(snapshot, max_steps=1)
                with self._transaction() as conn:
                    cursor = conn.execute(
                        self._sql(
                            "UPDATE ai_workflows SET snapshot = ?, inflight = 0 "
                            "WHERE run_id = ? AND status = 'running' AND owner = ?"
                        ),
                        (self._encode(snapshot), run_id, owner),
                    )
                    if cursor.rowcount != 1:
                        raise WorkflowConflictError("Workflow ownership changed")
                if snapshot.completed:
                    break
        except BaseException:
            with self._transaction() as conn:
                conn.execute(
                    self._sql(
                        "UPDATE ai_workflows SET status = CASE WHEN inflight = 1 "
                        "THEN 'uncertain' ELSE 'ready' END, owner = NULL "
                        "WHERE run_id = ? AND status = 'running' AND owner = ?"
                    ),
                    (run_id, owner),
                )
            raise
        with self._transaction() as conn:
            cursor = conn.execute(
                self._sql(
                    "UPDATE ai_workflows SET status = ?, owner = NULL "
                    "WHERE run_id = ? AND status = 'running' AND owner = ?"
                ),
                ("complete" if snapshot.completed else "ready", run_id, owner),
            )
            if cursor.rowcount != 1:
                raise WorkflowConflictError("Workflow ownership changed")
        return snapshot

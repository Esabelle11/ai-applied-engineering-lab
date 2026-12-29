"""Shared public-playground session, quota and cancellation state.

Only token digests and accounting metadata are stored. Prompts, credentials and
results remain outside the database. PostgreSQL serializes admissions through a
single guard row so limits hold across app instances.
"""

from __future__ import annotations

import hashlib
import re
import secrets
from dataclasses import dataclass, field
from typing import Any

import psycopg


class SessionInvalid(Exception):
    pass


class LimitReached(Exception):
    pass


class JobCancelled(Exception):
    pass


@dataclass(frozen=True)
class PublicLimits:
    inactivity_seconds: int = 1800
    session_units: int = 80
    session_creation_per_minute: int = 60
    global_units_per_minute: int = 120
    requests_per_session_per_minute: int = 120
    global_requests_per_minute: int = 1200
    concurrency: int = 4
    job_seconds: int = 25

    def __post_init__(self) -> None:
        if not all(1 <= value <= 86400 for value in vars(self).values()):
            raise ValueError("Public limits must be positive and bounded")


@dataclass(frozen=True)
class PublicStore:
    dsn: str = field(repr=False)
    limits: PublicLimits = field(default_factory=PublicLimits)

    def __post_init__(self) -> None:
        if not self.dsn.strip():
            raise ValueError("A PostgreSQL connection is required")
        with self._connect() as conn:
            # Serialize first-start DDL across simultaneous application instances.
            conn.execute("SELECT pg_advisory_xact_lock(%s)", (411872651203,))
            conn.execute("CREATE TABLE IF NOT EXISTS playground_guard (id INTEGER PRIMARY KEY)")
            conn.execute("INSERT INTO playground_guard(id) VALUES (1) ON CONFLICT DO NOTHING")
            conn.execute(
                "CREATE TABLE IF NOT EXISTS playground_sessions ("
                "digest TEXT PRIMARY KEY, expires DOUBLE PRECISION NOT NULL, "
                "used INTEGER NOT NULL DEFAULT 0)"
            )
            conn.execute(
                "CREATE TABLE IF NOT EXISTS playground_jobs ("
                "id TEXT PRIMARY KEY, session_digest TEXT NOT NULL REFERENCES "
                "playground_sessions(digest) ON DELETE CASCADE, "
                "created DOUBLE PRECISION NOT NULL, deadline DOUBLE PRECISION NOT NULL, "
                "units INTEGER NOT NULL, status TEXT NOT NULL)"
            )
            conn.execute(
                "CREATE TABLE IF NOT EXISTS playground_session_events "
                "(created DOUBLE PRECISION NOT NULL)"
            )
            conn.execute(
                "CREATE TABLE IF NOT EXISTS playground_usage_events "
                "(created DOUBLE PRECISION NOT NULL, units INTEGER NOT NULL)"
            )
            conn.execute(
                "CREATE TABLE IF NOT EXISTS playground_request_events "
                "(created DOUBLE PRECISION NOT NULL, session_digest TEXT NOT NULL)"
            )

    def _connect(self) -> Any:
        return psycopg.connect(self.dsn, client_encoding="UTF8", connect_timeout=5)

    @staticmethod
    def _digest(token: str) -> str:
        if not 20 <= len(token) <= 128 or not token.isascii():
            raise SessionInvalid
        return hashlib.sha256(token.encode("ascii")).hexdigest()

    @staticmethod
    def _lock(conn: Any) -> float:
        conn.execute("UPDATE playground_guard SET id = id WHERE id = 1")
        return float(conn.execute("SELECT EXTRACT(EPOCH FROM clock_timestamp())").fetchone()[0])

    def _cleanup(self, conn: Any, now: float) -> None:
        conn.execute(
            "UPDATE playground_jobs SET status = 'cancelling' WHERE status = 'running' "
            "AND session_digest IN (SELECT digest FROM playground_sessions WHERE expires <= %s)",
            (now,),
        )
        conn.execute("DELETE FROM playground_session_events WHERE created <= %s", (now - 60,))
        conn.execute("DELETE FROM playground_usage_events WHERE created <= %s", (now - 60,))
        conn.execute("DELETE FROM playground_request_events WHERE created <= %s", (now - 60,))
        conn.execute("DELETE FROM playground_jobs WHERE created <= %s", (now - 3600,))
        conn.execute(
            "DELETE FROM playground_jobs WHERE units = 0 AND status = 'cancelled' AND deadline <= %s",
            (now,),
        )
        conn.execute(
            "UPDATE playground_jobs SET status='expired' WHERE status IN ('running', 'cancelling') AND deadline <= %s",
            (now,),
        )
        conn.execute(
            "DELETE FROM playground_sessions s WHERE s.expires <= %s AND NOT EXISTS "
            "(SELECT 1 FROM playground_jobs j WHERE j.session_digest=s.digest "
            "AND j.status IN ('running', 'cancelling'))",
            (now,),
        )

    def create_session(self) -> str:
        token = secrets.token_urlsafe(32)
        with self._connect() as conn:
            now = self._lock(conn)
            self._cleanup(conn, now)
            count = conn.execute("SELECT count(*) FROM playground_session_events").fetchone()[0]
            if count >= self.limits.session_creation_per_minute:
                raise LimitReached
            conn.execute("INSERT INTO playground_session_events VALUES (%s)", (now,))
            conn.execute(
                "INSERT INTO playground_sessions(digest, expires) VALUES (%s, %s)",
                (self._digest(token), now + self.limits.inactivity_seconds),
            )
        return token

    def authorize(self, token: str, *, touch: bool = False, count: bool = True) -> dict[str, int]:
        digest = self._digest(token)
        with self._connect() as conn:
            now = self._lock(conn)
            if touch:
                row = conn.execute(
                    "UPDATE playground_sessions SET expires = %s "
                    "WHERE digest = %s AND expires > %s RETURNING used",
                    (now + self.limits.inactivity_seconds, digest, now),
                ).fetchone()
            else:
                row = conn.execute(
                    "SELECT used FROM playground_sessions WHERE digest = %s AND expires > %s",
                    (digest, now),
                ).fetchone()
            if row is None:
                raise SessionInvalid
            if count:
                conn.execute(
                    "DELETE FROM playground_request_events WHERE created <= %s", (now - 60,)
                )
                counts = conn.execute(
                    "SELECT count(*), count(*) FILTER (WHERE session_digest = %s) "
                    "FROM playground_request_events",
                    (digest,),
                ).fetchone()
                if (
                    counts[0] >= self.limits.global_requests_per_minute
                    or counts[1] >= self.limits.requests_per_session_per_minute
                ):
                    raise LimitReached
                conn.execute("INSERT INTO playground_request_events VALUES (%s, %s)", (now, digest))
            return {
                "used": row[0],
                "limit": self.limits.session_units,
                "remaining": max(0, self.limits.session_units - row[0]),
            }

    def end_session(self, token: str) -> None:
        digest = self._digest(token)
        with self._connect() as conn:
            self._lock(conn)
            conn.execute("UPDATE playground_sessions SET expires = 0 WHERE digest = %s", (digest,))
            conn.execute(
                "UPDATE playground_jobs SET status = 'cancelling' "
                "WHERE session_digest = %s AND status = 'running'",
                (digest,),
            )

    def admit(self, token: str, units: int = 1, *, job_id: str | None = None) -> str:
        if not 1 <= units <= 2:
            raise ValueError("Invalid operation units")
        digest = self._digest(token)
        job = job_id or secrets.token_urlsafe(24)
        if not re.fullmatch(r"[A-Za-z0-9_-]{20,64}", job):
            raise ValueError("Invalid job ID")
        with self._connect() as conn:
            now = self._lock(conn)
            self._cleanup(conn, now)
            row = conn.execute(
                "SELECT used FROM playground_sessions WHERE digest = %s AND expires > %s",
                (digest, now),
            ).fetchone()
            if row is None:
                raise SessionInvalid
            cancelled = conn.execute(
                "SELECT 1 FROM playground_jobs WHERE id = %s AND session_digest = %s "
                "AND status = 'cancelled' AND units = 0",
                (job, digest),
            ).fetchone()
            if cancelled is not None:
                raise JobCancelled
            global_units = conn.execute(
                "SELECT COALESCE(sum(units), 0) FROM playground_usage_events WHERE created > %s",
                (now - 60,),
            ).fetchone()[0]
            active = conn.execute(
                "SELECT count(*) FROM playground_jobs WHERE status IN ('running', 'cancelling') AND deadline > %s",
                (now,),
            ).fetchone()[0]
            own_active = conn.execute(
                "SELECT count(*) FROM playground_jobs WHERE session_digest = %s "
                "AND status IN ('running', 'cancelling') AND deadline > %s",
                (digest, now),
            ).fetchone()[0]
            if (
                row[0] + units > self.limits.session_units
                or global_units + units > self.limits.global_units_per_minute
                or active >= self.limits.concurrency
                or own_active
            ):
                raise LimitReached
            conn.execute(
                "UPDATE playground_sessions SET used = used + %s, expires = %s WHERE digest = %s",
                (units, now + self.limits.inactivity_seconds, digest),
            )
            conn.execute(
                "INSERT INTO playground_jobs VALUES (%s, %s, %s, %s, %s, 'running')",
                (job, digest, now, now + self.limits.job_seconds, units),
            )
            conn.execute("INSERT INTO playground_usage_events VALUES (%s, %s)", (now, units))
        return job

    def active(self, token: str, job: str) -> bool:
        digest = self._digest(token)
        with self._connect() as conn:
            row = conn.execute(
                "SELECT 1 FROM playground_jobs j JOIN playground_sessions s "
                "ON s.digest = j.session_digest WHERE j.id = %s AND s.digest = %s "
                "AND j.status = 'running' AND j.deadline > EXTRACT(EPOCH FROM clock_timestamp()) "
                "AND s.expires > EXTRACT(EPOCH FROM clock_timestamp())",
                (job, digest),
            ).fetchone()
        return row is not None

    def finish(self, token: str, job: str) -> bool:
        digest = self._digest(token)
        with self._connect() as conn:
            now = self._lock(conn)
            row = conn.execute(
                "UPDATE playground_jobs SET status = 'finished' WHERE id = %s "
                "AND session_digest = %s AND status = 'running' AND deadline > %s "
                "AND EXISTS (SELECT 1 FROM playground_sessions WHERE digest = %s AND expires > %s) "
                "RETURNING id",
                (job, digest, now, digest, now),
            ).fetchone()
            return row is not None

    def cancel(self, token: str, job: str) -> None:
        digest = self._digest(token)
        with self._connect() as conn:
            now = self._lock(conn)
            changed = conn.execute(
                "UPDATE playground_jobs SET status = 'cancelling' WHERE id = %s "
                "AND session_digest = %s AND status = 'running'",
                (job, digest),
            )
            if changed.rowcount == 0:
                # Bound pending cancellations without silently losing a stop
                # request. If the bound is reached, expire the session so no
                # queued operation can subsequently be admitted.
                pending = conn.execute(
                    "SELECT count(*) FROM playground_jobs WHERE session_digest = %s "
                    "AND units = 0 AND status = 'cancelled' AND deadline > %s",
                    (digest, now),
                ).fetchone()[0]
                if pending >= 120:
                    conn.execute(
                        "UPDATE playground_sessions SET expires = 0 WHERE digest = %s", (digest,)
                    )
                    conn.execute(
                        "UPDATE playground_jobs SET status = 'cancelling' "
                        "WHERE session_digest = %s AND status = 'running'",
                        (digest,),
                    )
                    return
                conn.execute(
                    "INSERT INTO playground_jobs (id, session_digest, created, deadline, units, status) "
                    "SELECT %s, s.digest, %s, %s, 0, 'cancelled' FROM playground_sessions s "
                    "WHERE s.digest = %s AND s.expires > %s "
                    "ON CONFLICT DO NOTHING",
                    (job, now, now + self.limits.job_seconds, digest, now),
                )

    def release(self, token: str, job: str) -> None:
        """Release admission only after the worker has stopped."""
        digest = self._digest(token)
        with self._connect() as conn:
            self._lock(conn)
            conn.execute(
                "UPDATE playground_jobs SET status = 'cancelled' WHERE id = %s "
                "AND session_digest = %s AND status IN ('running', 'cancelling')",
                (job, digest),
            )

    def cleanup(self) -> None:
        with self._connect() as conn:
            self._cleanup(conn, self._lock(conn))

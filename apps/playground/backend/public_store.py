"""Best-effort, instance-local public playground limits and cancellation.

Session credentials are signed so they work across independent instances. Job
and quota state is deliberately local: it cannot enforce deployment-wide limits
or guarantee that a cancellation reaches the instance running a job.
"""

from __future__ import annotations

import hashlib
import re
import secrets
import threading
import time
from collections import deque
from dataclasses import dataclass, field
from typing import Any

from .stateless_session import InvalidSession, StatelessSessions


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


@dataclass
class PublicStore:
    signing_key: bytes = field(repr=False)
    limits: PublicLimits = field(default_factory=PublicLimits)
    _lock: Any = field(default_factory=threading.RLock, init=False, repr=False)
    _sessions: dict[str, dict[str, Any]] = field(default_factory=dict, init=False, repr=False)
    _jobs: dict[str, dict[str, Any]] = field(default_factory=dict, init=False, repr=False)
    _creations: deque[float] = field(default_factory=deque, init=False, repr=False)
    _requests: deque[tuple[float, str]] = field(default_factory=deque, init=False, repr=False)
    _usage: deque[tuple[float, int]] = field(default_factory=deque, init=False, repr=False)
    _tokens: StatelessSessions = field(init=False, repr=False)

    def __post_init__(self) -> None:
        self._tokens = StatelessSessions(self.signing_key, self.limits.inactivity_seconds)

    def _id(self, token: str) -> str:
        try:
            return self._tokens.verify(token)
        except InvalidSession:
            raise SessionInvalid from None

    @staticmethod
    def _digest(token: str) -> str:
        return hashlib.sha256(token.encode("utf-8")).hexdigest()

    def _cleanup(self, now: float) -> None:
        for events in (self._creations, self._requests, self._usage):
            while (
                events and (events[0] if isinstance(events[0], float) else events[0][0]) <= now - 60
            ):
                events.popleft()
        for job, info in list(self._jobs.items()):
            if info["deadline"] <= now:
                del self._jobs[job]
        for session_id, info in list(self._sessions.items()):
            if info["expires"] <= now:
                del self._sessions[session_id]

    def _session(self, session_id: str, now: float) -> dict[str, Any]:
        # A valid signed token can arrive at an instance that has not seen it.
        return self._sessions.setdefault(
            session_id, {"used": 0, "expires": now + self.limits.inactivity_seconds, "ended": False}
        )

    def create_session(self) -> str:
        with self._lock:
            now = time.time()
            self._cleanup(now)
            if len(self._creations) >= self.limits.session_creation_per_minute:
                raise LimitReached
            self._creations.append(now)
            token = self._tokens.issue()
            self._session(self._id(token), now)
            return token

    def session_id(self, token: str) -> str:
        return self._id(token)

    def refresh_session(self, session_id: str) -> str:
        return self._tokens.issue(session_id=session_id)

    def authorize(self, token: str, *, touch: bool = False, count: bool = True) -> dict[str, int]:
        session_id = self._id(token)
        with self._lock:
            now = time.time()
            self._cleanup(now)
            info = self._session(session_id, now)
            if info["ended"]:
                raise SessionInvalid
            if touch:
                info["expires"] = now + self.limits.inactivity_seconds
            if count:
                own = sum(1 for _, identifier in self._requests if identifier == session_id)
                if (
                    len(self._requests) >= self.limits.global_requests_per_minute
                    or own >= self.limits.requests_per_session_per_minute
                ):
                    raise LimitReached
                self._requests.append((now, session_id))
            return {
                "used": info["used"],
                "limit": self.limits.session_units,
                "remaining": max(0, self.limits.session_units - info["used"]),
            }

    def quota_for_job(self, token: str, job: str) -> dict[str, int]:
        """Read a completed job's local accounting without revalidating an old token."""
        with self._lock:
            entry = self._owned_job(token, job)
            info = self._sessions.get(entry["session"]) if entry else None
            if not info or info["ended"]:
                raise SessionInvalid
            return {
                "used": info["used"],
                "limit": self.limits.session_units,
                "remaining": max(0, self.limits.session_units - info["used"]),
            }

    def end_session(self, token: str) -> None:
        session_id = self._id(token)
        with self._lock:
            self._session(session_id, time.time())["ended"] = True
            for info in self._jobs.values():
                if info["session"] == session_id:
                    info["status"] = "cancelling"

    def admit(
        self,
        token: str,
        units: int = 1,
        *,
        job_id: str | None = None,
        job_seconds: int | None = None,
    ) -> str:
        if not 1 <= units <= 14:
            raise ValueError("Invalid operation units")
        duration = self.limits.job_seconds if job_seconds is None else job_seconds
        if not 1 <= duration <= 300:
            raise ValueError("Invalid job duration")
        session_id = self._id(token)
        job = job_id or secrets.token_urlsafe(24)
        if not re.fullmatch(r"[A-Za-z0-9_-]{20,64}", job):
            raise ValueError("Invalid job ID")
        with self._lock:
            now = time.time()
            self._cleanup(now)
            info = self._session(session_id, now)
            if info["ended"]:
                raise SessionInvalid
            if job in self._jobs:
                if (
                    self._jobs[job]["session"] == session_id
                    and self._jobs[job]["status"] == "cancelled"
                ):
                    raise JobCancelled
                raise LimitReached
            running = [
                entry
                for entry in self._jobs.values()
                if entry["status"] in {"running", "cancelling"}
            ]
            if (
                info["used"] + units > self.limits.session_units
                or sum(item[1] for item in self._usage) + units
                > self.limits.global_units_per_minute
                or len(running) >= self.limits.concurrency
                or any(item["session"] == session_id for item in running)
            ):
                raise LimitReached
            info["used"] += units
            info["expires"] = now + self.limits.inactivity_seconds
            self._usage.append((now, units))
            self._jobs[job] = {
                "session": session_id,
                "credential": self._digest(token),
                "deadline": now + duration,
                "status": "running",
            }
            return job

    def _owned_job(self, token: str, job: str) -> dict[str, Any] | None:
        info = self._jobs.get(job)
        return info if info and info["credential"] == self._digest(token) else None

    def active(self, token: str, job: str) -> bool:
        with self._lock:
            info = self._owned_job(token, job)
            session = self._sessions.get(info["session"]) if info else None
            now = time.time()
            return bool(
                info
                and info["status"] == "running"
                and info["deadline"] > now
                and session
                and not session["ended"]
                and session["expires"] > now
            )

    def finish(self, token: str, job: str) -> bool:
        with self._lock:
            if not self.active(token, job):
                return False
            self._jobs[job]["status"] = "finished"
            return True

    def cancel(self, token: str, job: str) -> None:
        session_id = self._id(token)
        with self._lock:
            now = time.time()
            self._cleanup(now)
            info = self._jobs.get(job)
            if info and info["session"] == session_id:
                info["status"] = "cancelling"
            elif not info:
                pending = sum(
                    1
                    for entry in self._jobs.values()
                    if entry["session"] == session_id and entry["status"] == "cancelled"
                )
                if pending >= 120:
                    self._session(session_id, now)["ended"] = True
                    for entry in self._jobs.values():
                        if entry["session"] == session_id and entry["status"] == "running":
                            entry["status"] = "cancelling"
                    return
                self._jobs[job] = {
                    "session": session_id,
                    "credential": "",
                    "deadline": now + self.limits.job_seconds,
                    "status": "cancelled",
                }

    def release(self, token: str, job: str) -> None:
        with self._lock:
            info = self._owned_job(token, job)
            if info:
                del self._jobs[job]

    def cleanup(self) -> None:
        with self._lock:
            self._cleanup(time.time())

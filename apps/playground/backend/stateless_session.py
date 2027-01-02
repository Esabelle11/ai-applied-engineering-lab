"""Signed anonymous session credentials that can be checked on any instance.

This module deliberately contains no job registry, revocation list, or global
quota. Those properties need shared state or an external enforcement service.
"""

from __future__ import annotations

import base64
import binascii
import hashlib
import hmac
import json
import secrets
import time
from dataclasses import dataclass, field


class InvalidSession(ValueError):
    """The supplied credential is invalid or expired."""


def _encode(value: bytes) -> str:
    return base64.urlsafe_b64encode(value).rstrip(b"=").decode("ascii")


def _decode(value: str) -> bytes:
    if not value or not value.isascii():
        raise InvalidSession("Invalid session")
    try:
        return base64.b64decode(value + "=" * (-len(value) % 4), altchars=b"-_", validate=True)
    except (ValueError, binascii.Error):
        raise InvalidSession("Invalid session") from None


@dataclass(frozen=True)
class StatelessSessions:
    """Issue short-lived, authenticated, renewable anonymous session tokens."""

    secret: bytes = field(repr=False)
    lifetime_seconds: int = 1800

    def __post_init__(self) -> None:
        if len(self.secret) < 32:
            raise ValueError("Session secret must contain at least 32 bytes")
        if not 1 <= self.lifetime_seconds <= 86400:
            raise ValueError("Invalid session lifetime")

    def issue(self, *, session_id: str | None = None, now: int | None = None) -> str:
        timestamp = int(time.time()) if now is None else now
        identifier = session_id if session_id is not None else secrets.token_urlsafe(24)
        if not identifier.isascii() or not 20 <= len(identifier) <= 64:
            raise ValueError("Invalid session identifier")
        payload = _encode(
            json.dumps({"id": identifier, "iat": timestamp}, separators=(",", ":")).encode()
        )
        mac = hmac.new(self.secret, payload.encode("ascii"), hashlib.sha256).digest()
        return f"{payload}.{_encode(mac)}"

    def verify(self, token: str, *, now: int | None = None) -> str:
        timestamp = int(time.time()) if now is None else now
        if len(token) > 512 or token.count(".") != 1:
            raise InvalidSession("Invalid session")
        payload, signature = token.split(".")
        expected = hmac.new(
            self.secret, payload.encode("ascii", errors="ignore"), hashlib.sha256
        ).digest()
        if not hmac.compare_digest(expected, _decode(signature)):
            raise InvalidSession("Invalid session")
        try:
            data = json.loads(_decode(payload))
            identifier, issued = data["id"], data["iat"]
            if (
                not isinstance(identifier, str)
                or not identifier.isascii()
                or not 20 <= len(identifier) <= 64
                or type(issued) is not int
                or issued > timestamp + 30
                or timestamp >= issued + self.lifetime_seconds
            ):
                raise ValueError
        except (KeyError, TypeError, ValueError, UnicodeError):
            raise InvalidSession("Invalid session") from None
        return identifier

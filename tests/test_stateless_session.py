"""Stateless credentials are verifiable across independent instances."""

import pytest

from apps.playground.backend.stateless_session import InvalidSession, StatelessSessions


@pytest.fixture
def sessions() -> StatelessSessions:
    return StatelessSessions(b"s" * 32, lifetime_seconds=1800)


def test_token_works_across_instances_and_can_be_renewed(sessions: StatelessSessions) -> None:
    token = sessions.issue(now=1000)
    independent = StatelessSessions(b"s" * 32, lifetime_seconds=1800)
    session_id = independent.verify(token, now=2000)
    renewed = independent.issue(session_id=session_id, now=2000)
    assert sessions.verify(renewed, now=3000) == session_id
    with pytest.raises(InvalidSession):
        sessions.verify(token, now=2800)


def test_wrong_key_tampering_and_bad_tokens_are_rejected(sessions: StatelessSessions) -> None:
    token = sessions.issue(now=1000)
    payload, mac = token.split(".")
    changed = ("A" if payload[0] != "A" else "B") + payload[1:]
    for bad in (changed + "." + mac, token + ".extra", "!", "a.☃"):
        with pytest.raises(InvalidSession):
            sessions.verify(bad, now=1001)
    with pytest.raises(InvalidSession):
        StatelessSessions(b"x" * 32).verify(token, now=1001)


def test_future_tokens_and_short_secrets_are_rejected(sessions: StatelessSessions) -> None:
    with pytest.raises(InvalidSession):
        sessions.verify(sessions.issue(now=1100), now=1000)
    with pytest.raises(ValueError):
        StatelessSessions(b"too-short")

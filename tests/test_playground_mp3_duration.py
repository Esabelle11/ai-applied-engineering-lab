"""MP3 timing works on Vercel without shell tools or external requests."""

from pathlib import Path

import pytest

from apps.playground.backend.mp3_duration import mp3_frame_duration

FIXTURE = (
    Path(__file__).resolve().parents[1]
    / "case_studies/whybuddy/data/bee_honey_replay/eebf368b7c694705b673059aa602c7a3.mp3"
)


def test_saved_mp3_has_expected_frame_duration() -> None:
    assert mp3_frame_duration(FIXTURE.read_bytes()) == pytest.approx(24.576, abs=0.03)


@pytest.mark.parametrize("data", [b"", b"not an mp3", b"ID3\x04\x00\x00\x80\x00\x00\x00"])
def test_rejects_invalid_mp3(data: bytes) -> None:
    with pytest.raises(ValueError):
        mp3_frame_duration(data)


def test_rejects_truncated_mp3() -> None:
    with pytest.raises(ValueError, match="truncated|trailing"):
        mp3_frame_duration(FIXTURE.read_bytes()[:-10])

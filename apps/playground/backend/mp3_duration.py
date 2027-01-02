"""Read MPEG Layer III frame timing without a system ffprobe binary."""

from __future__ import annotations

_BITRATES_V1 = (0, 32, 40, 48, 56, 64, 80, 96, 112, 128, 160, 192, 224, 256, 320)
_BITRATES_V2 = (0, 8, 16, 24, 32, 40, 48, 56, 64, 80, 96, 112, 128, 144, 160)
_SAMPLE_RATES = (44100, 48000, 32000)


def mp3_frame_duration(data: bytes) -> float:
    """Sum MPEG audio-frame durations; reject unknown, truncated, or free-format data.

    This uses frame timing, not audible playback timing: encoder delay and padding
    can make the reported duration slightly longer than what a player renders.
    """
    if len(data) < 4 or len(data) > 6 * 1024 * 1024:
        raise ValueError("Generated MP3 is empty or exceeds the audio limit")
    offset = 0
    if data.startswith(b"ID3"):
        if len(data) < 10 or any(byte & 0x80 for byte in data[6:10]):
            raise ValueError("Generated MP3 has an invalid ID3 header")
        tag_size = sum(
            byte << shift for byte, shift in zip(data[6:10], (21, 14, 7, 0), strict=True)
        )
        offset = 10 + tag_size
        if data[3] == 4 and data[5] & 0x10:
            offset += 10
    frames = 0
    duration = 0.0
    while offset + 4 <= len(data):
        if len(data) - offset == 128 and data[offset : offset + 3] == b"TAG":
            offset = len(data)
            break
        header = int.from_bytes(data[offset : offset + 4], "big")
        version = (header >> 19) & 3
        layer = (header >> 17) & 3
        bitrate_index = (header >> 12) & 15
        sample_index = (header >> 10) & 3
        if (
            header >> 21 != 0x7FF
            or version == 1
            or layer != 1
            or bitrate_index in (0, 15)
            or sample_index == 3
        ):
            raise ValueError("Generated audio contains an unsupported or invalid MP3 frame")
        sample_rate = _SAMPLE_RATES[sample_index] // (
            1 if version == 3 else 2 if version == 2 else 4
        )
        bitrate = (_BITRATES_V1 if version == 3 else _BITRATES_V2)[bitrate_index] * 1000
        frame_size = (144 if version == 3 else 72) * bitrate // sample_rate + ((header >> 9) & 1)
        if frame_size < 4 or offset + frame_size > len(data):
            raise ValueError("Generated MP3 frame is truncated")
        duration += (1152 if version == 3 else 576) / sample_rate
        offset += frame_size
        frames += 1
    if not frames or offset != len(data):
        raise ValueError("Generated MP3 has invalid trailing data")
    return duration

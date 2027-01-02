import json

import pytest

pytest.importorskip("fastapi")

from apps.playground.backend.service import execute
from case_studies.autonomous_debate.run import RESEARCH_PATH


def test_debate_sample_shows_fixture_input_and_remaining_metadata() -> None:
    fixture = json.loads(RESEARCH_PATH.read_text(encoding="utf-8"))
    result = execute("case_debate", "Show Debate replay")
    payload = json.loads(result["output"])

    assert payload["sample_input"] == {
        "signal": {key: fixture["signal"][key] for key in ("title", "source", "publishedAt")},
        "facts": {"facts": fixture["facts"]["facts"]},
        "debate": {key: fixture["debate"][key] for key in ("topic", "background")},
    }
    assert payload["metadata"]["evaluation"] == fixture["evaluation"]
    assert payload["metadata"]["facts"]["themes"] == fixture["facts"]["themes"]
    assert payload["topic"] == fixture["debate"]["topic"]
    assert payload["transcript"]

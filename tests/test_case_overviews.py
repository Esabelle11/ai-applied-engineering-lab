from pathlib import Path

import pytest

pytest.importorskip("fastapi")
from fastapi.testclient import TestClient

from apps.playground.backend import service
from apps.playground.backend.app import PlaygroundConfig, create_app


def test_overview_endpoint_returns_the_case_markdown() -> None:
    with TestClient(create_app(PlaygroundConfig())) as client:
        response = client.get("/api/case-studies/overviews")
    assert response.status_code == 200
    text = (service.ROOT / "case_studies/autonomous_debate/overview.md").read_text(encoding="utf-8")
    assert response.json()["overviews"]["autonomous_debate"] == text
    assert "seven turns" in text


def test_discovery_allows_registered_case_overviews_only(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setattr(service, "ROOT", tmp_path)
    root = tmp_path / "case_studies"
    (root / "whybuddy").mkdir(parents=True)
    (root / "whybuddy" / "overview.md").write_text("# New overview", encoding="utf-8")
    (root / "unregistered").mkdir()
    (root / "unregistered" / "overview.md").write_text("hidden", encoding="utf-8")
    assert service.discover_case_study_overviews() == {"whybuddy": "# New overview"}

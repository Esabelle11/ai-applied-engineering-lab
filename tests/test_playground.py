"""Playground API boundaries, whitelisted execution, access control, and offline invariants."""

from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import patch

import pytest

pytest.importorskip("fastapi")
from fastapi.testclient import TestClient

from apps.playground.backend.app import PlaygroundConfig, create_app
from apps.playground.backend.service import (
    EXAMPLES,
    discover_patterns,
    execute,
    lesson_overview,
)


def test_case_study_source_catalog_contains_real_python_files() -> None:
    from apps.playground.backend.service import ROOT

    with TestClient(create_app(PlaygroundConfig())) as client:
        response = client.get("/api/case-studies/sources")
    assert response.status_code == 200
    studies = response.json()["case_studies"]
    runtime = response.json()["runtime"]
    assert set(studies) == {
        "autonomous_debate",
        "citizen_assist",
        "loop_tool_agent",
        "prompt_forge",
        "whybuddy",
    }
    for directory, files in studies.items():
        assert files
        for source in files:
            assert source["source"] == (
                ROOT / "case_studies" / directory / source["name"]
            ).read_text(encoding="utf-8")
    assert set(runtime) == {
        "workflow",
        "prompt_review",
        "prompt_agents",
        "calculator",
        "debate",
        "math_agent",
        "civic_offline",
    }
    assert runtime["workflow"]["source"].startswith('if example_id == "case_workflow_step"')
    assert runtime["calculator"]["source"].startswith("def calculate(")
    assert runtime["prompt_review"]["source"].startswith("def review_prompt_offline(")


def test_case_media_is_limited_to_known_fixtures() -> None:
    with TestClient(create_app(PlaygroundConfig())) as http:
        image = http.get("/api/case-studies/media/whybuddy-slide-0")
        video = http.get("/api/case-studies/media/whybuddy-video")
        unknown = http.get("/api/case-studies/media/not-a-fixture")
    assert image.status_code == 200
    assert image.headers["content-type"].startswith("image/png")
    assert video.status_code == 200
    assert video.headers["content-type"].startswith("video/mp4")
    assert unknown.status_code == 404


def test_case_calculator_runs_through_playground_api() -> None:
    with TestClient(create_app(PlaygroundConfig())) as http:
        response = http.post(
            "/api/run",
            headers={"Origin": "http://testserver"},
            json={"example_id": "case_math_calculator", "value": "17 * 23 + 9"},
        )
    assert response.status_code == 200
    result = response.json()["result"]
    assert result["output"] == "400"
    assert len(result["trace"]) == 2


def test_dataset_practice_lists_questions_and_checks_answer() -> None:
    from case_studies.loop_tool_agent.data import load_questions

    question = load_questions()[0]
    with TestClient(create_app(PlaygroundConfig())) as http:
        listing = http.get("/api/case-studies/math-problems")
        result = http.post(
            "/api/run",
            headers={"Origin": "http://testserver"},
            json={
                "example_id": "case_math_calculator",
                "value": json.dumps(
                    {"dataset_id": question.index, "expression": question.expected}
                ),
            },
        )
    assert listing.status_code == 200
    problems = listing.json()["problems"]
    assert len(problems) == 50
    assert problems[0] == {"id": question.index, "question": question.problem}
    assert result.status_code == 200
    assert result.json()["result"]["validation"] == {
        "status": "passed",
        "check": "dataset_answer",
        "problem_id": question.index,
    }


AUTH_TOKEN = "playground-testing-token-that-is-long"
ORIGIN = {"origin": "http://testserver"}


def client(
    *, max_units: int = 20, token: str | None = None, enable_live: bool = False
) -> TestClient:
    return TestClient(
        create_app(
            PlaygroundConfig(
                token=token,
                enable_live=enable_live,
                max_units=max_units,
            )
        )
    )


def test_pattern_discovery_is_registry_not_executable_code() -> None:
    patterns = discover_patterns()
    assert len(patterns) >= 14
    assert any(p["id"] == "model_integration.basic_api_integration" for p in patterns)
    assert any(p["category"].startswith("09_") for p in patterns)
    assert all("entrypoint" not in p and "script" not in p for p in patterns)
    assert {e.id for e in EXAMPLES} == {
        "generation",
        "prompt_template",
        "grounded_retrieval",
        "state_graph",
        "verification",
        "case_prompt_forge",
        "case_citizen_assist",
        "case_debate",
        "case_whybuddy",
        "case_loop_agent",
    }


def test_pattern_catalog_exposes_lessons_and_code_including_nested_patterns() -> None:
    patterns = discover_patterns()
    reliability = [p for p in patterns if p["category"] == "05_reliability_engineering"]
    assert len(reliability) == 14
    assert all(p.get("lesson", "").startswith("# ") for p in reliability)
    assert all("def main()" in p.get("source_code", "") for p in reliability)
    prompts = [p for p in patterns if p["category"] == "01_prompt_engineering"]
    assert len(prompts) == 11
    assert all(p.get("lesson") and p.get("source_code") for p in prompts)
    assert all(p.get("lesson") and p.get("source_code") for p in patterns)
    nested = [p for p in patterns if p["category"] == "09_langchain_and_langgraph"]
    assert len(nested) == 7


def test_overview_hides_run_sections_but_keeps_later_content_and_code() -> None:
    markdown = """# Example

## What it does
An explanation with `inline code`.

## Run offline
```bash
uv run --offline --locked python example.py
```

## Example and notes
```python
print("keep this example")
```

## Tradeoffs and limitations
- First point
- Second point
"""
    overview = lesson_overview(markdown)
    assert "# Example\n" not in overview
    assert "uv run" not in overview
    assert "Run offline" not in overview
    assert 'print("keep this example")' in overview
    assert "- Second point" in overview


def test_all_pattern_overviews_hide_run_commands() -> None:
    import re

    patterns = discover_patterns()
    assert len(patterns) == 110
    for pattern in patterns:
        assert pattern.get("overview"), pattern["id"]
        assert not re.search(r"(?m)^\s*(?:uv\s+(?:run|sync)|python3?\s)", pattern["overview"]), (
            pattern["id"]
        )
        assert "run.py" in pattern["lesson"], pattern["id"]


def test_all_learning_orders_cover_their_category() -> None:
    import yaml

    patterns = discover_patterns()
    root = Path(__file__).resolve().parents[1] / "engineering_patterns"
    for directory in sorted(root.glob("0[1-9]_*")):
        configured = yaml.safe_load((directory / "learning_order.yaml").read_text())["patterns"]
        actual = [p["id"] for p in patterns if p["category"] == directory.name]
        assert len(configured) == len(set(configured))
        assert actual == configured


def test_learning_order_falls_back_for_missing_and_invalid_files(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import apps.playground.backend.service as service

    category = tmp_path / "engineering_patterns" / "01_prompt_engineering"
    for name in ("zebra", "apple"):
        path = category / name
        path.mkdir(parents=True)
        (path / "pattern.yaml").write_text(f"id: example.{name}\nname: {name}\n")
    monkeypatch.setattr(service, "ROOT", tmp_path)
    expected = ["example.apple", "example.zebra"]
    assert [p["id"] for p in service.discover_patterns()] == expected
    (category / "learning_order.yaml").write_text("patterns:\n  - example.zebra\n")
    assert [p["id"] for p in service.discover_patterns()] == list(reversed(expected))
    (category / "learning_order.yaml").write_text("patterns: [broken\n")
    assert [p["id"] for p in service.discover_patterns()] == expected


@pytest.mark.parametrize("example_id", [e.id for e in EXAMPLES])
def test_all_curated_examples_are_offline_and_bounded(example_id: str) -> None:
    argument = (
        next(e.default for e in EXAMPLES if e.id == example_id)
        if example_id.startswith("case_")
        else ("Compute 17 * 23 + 9" if example_id == "verification" else "passport renewal")
    )
    result = execute(example_id, argument)
    assert result["example"] == example_id
    expected_provider = (
        "illustration"
        if example_id == "case_loop_agent"
        else ("replay" if example_id.startswith("case_") else "mock")
    )
    assert result["provider"] == expected_provider
    assert result["cost_usd"] is None
    assert result["trace"]
    assert result["output"]
    assert result["latency_ms"] >= 0


def test_verification_trace() -> None:
    reasoning = execute("verification", "Compute 17 * 23 + 9")
    assert reasoning["validation"]["status"] == "passed"
    assert reasoning["attempts"] == 2


def test_grounded_retrieval_blocks_unmatched_questions() -> None:
    with pytest.raises(LookupError):
        execute("grounded_retrieval", "monochromatic quasar galactic core")


def test_invalid_inputs_and_unapproved_examples() -> None:
    for bad in ("", " ", "a" * 501):
        with pytest.raises(ValueError):
            execute("generation", bad)
    with pytest.raises(ValueError):
        execute("../../scripts/check_no_secrets.py", "some prompt")
    with pytest.raises(ValueError):
        execute("state_graph", "x", live=True)
    for removed in (
        "retry",
        "reliability_retry_lab",
        "reliability_pattern_lab",
        "reliability_citizen_lab",
    ):
        with pytest.raises(ValueError):
            execute(removed, "test")


def test_http_navigation_and_data() -> None:
    with client() as http:
        page = http.get("/")
        assert page.status_code == 200 and "Engineering AI" in page.text
        assert http.get("/static/app.js").status_code == 200
        assert http.get("/api/health").json() == {"status": "ok"}
        catalog = http.get("/api/catalog").json()
        assert len(catalog["examples"]) == 10
        assert "comparisons" not in catalog
        assert "default-src 'none'" in page.headers["content-security-policy"]
        assert page.headers["x-frame-options"] == "DENY"


def test_http_run_budget_and_removed_compare_route() -> None:
    with client(max_units=1) as http:
        result = http.post(
            "/api/run", headers=ORIGIN, json={"example_id": "generation", "value": "example prompt"}
        )
        assert result.status_code == 200
        assert result.json()["quota"]["remaining"] == 0
        assert http.post("/api/compare", headers=ORIGIN, json={}).status_code == 404
        assert (
            http.post(
                "/api/run",
                headers=ORIGIN,
                json={"example_id": "generation", "value": "example prompt"},
            ).status_code
            == 429
        )


def test_auth_origin_and_token_controls() -> None:
    with client(token=AUTH_TOKEN) as http:
        assert http.get("/api/catalog").status_code == 401
        assert (
            http.get("/api/catalog", headers={"Authorization": "Bearer incorrect"}).status_code
            == 401
        )
        good = {"Authorization": f"Bearer {AUTH_TOKEN}"}
        assert http.get("/api/catalog", headers=good).status_code == 200
        cross_site = {**good, "Origin": "https://hostile.invalid"}
        denied = http.post(
            "/api/run", headers=cross_site, json={"example_id": "generation", "value": "Hello"}
        )
        assert denied.status_code == 403
        assert (
            http.post(
                "/api/run",
                headers={**good, **ORIGIN},
                json={"example_id": "generation", "value": "Hello"},
            ).status_code
            == 200
        )


def test_no_token_requires_same_origin_write() -> None:
    with client() as http:
        result = http.post("/api/run", json={"example_id": "generation", "value": "Hello"})
        assert result.status_code == 403
        assert (
            http.post(
                "/api/run", headers=ORIGIN, json={"example_id": "generation", "value": "Hello"}
            ).status_code
            == 200
        )


def test_live_is_disabled_and_never_calls_provider() -> None:
    with patch("apps.playground.backend.service._live_generate") as generate, client() as http:
        response = http.post(
            "/api/run",
            headers=ORIGIN,
            json={"example_id": "generation", "value": "test", "live": True},
        )
        assert response.status_code == 403
        generate.assert_not_called()


def test_live_config_needs_long_token_and_explicit_enable() -> None:
    with pytest.raises(ValueError):
        PlaygroundConfig(enable_live=True)
    with pytest.raises(ValueError):
        PlaygroundConfig(token="short", enable_live=True)
    config = PlaygroundConfig(token=AUTH_TOKEN, enable_live=True)
    assert config.enable_live


def test_browser_has_no_generated_code_execution_route() -> None:
    with client() as http:
        assert (
            http.post(
                "/api/execute-python", headers=ORIGIN, json={"code": "print('hello')"}
            ).status_code
            == 404
        )
        assert (
            http.post(
                "/api/run",
                headers=ORIGIN,
                json={"example_id": "../../case_studies/loop_tool_agent/run.py", "value": "oops"},
            ).status_code
            == 400
        )


def test_frontend_uses_safe_dom_and_local_assets() -> None:
    frontend = Path(__file__).resolve().parents[1] / "apps/playground/frontend"
    js = (frontend / "app.js").read_text(encoding="utf-8")
    assert "innerHTML" not in js
    assert "localStorage" not in js
    assert "eval(" not in js
    html = (frontend / "index.html").read_text(encoding="utf-8")
    assert "https://" not in html


def test_remote_client_without_token_is_denied() -> None:
    with TestClient(create_app(PlaygroundConfig()), client=("203.0.113.10", 51000)) as http:
        assert http.get("/api/catalog").status_code == 403


def test_live_request_requires_full_authorization_and_is_bounded() -> None:
    fake_result = execute("generation", "fixture")
    with (
        patch(
            "apps.playground.backend.service._live_generate", return_value=fake_result
        ) as generator,
        client(token=AUTH_TOKEN, enable_live=True) as http,
    ):
        data = {"example_id": "generation", "value": "Explain RAG", "live": True}
        assert http.post("/api/run", headers=ORIGIN, json=data).status_code == 401
        accepted = http.post(
            "/api/run", headers={"Authorization": f"Bearer {AUTH_TOKEN}", **ORIGIN}, json=data
        )
        assert accepted.status_code == 200
        generator.assert_called_once_with("generation", "Explain RAG")
        denied = http.post(
            "/api/run",
            headers={"Authorization": f"Bearer {AUTH_TOKEN}", **ORIGIN},
            json={
                "example_id": "state_graph",
                "value": "Should coding be mandatory?",
                "live": True,
            },
        )
        assert denied.status_code == 400


def test_live_openrouter_key_and_free_model_are_passed_without_exposing_key() -> None:
    headers = {"Authorization": f"Bearer {AUTH_TOKEN}", **ORIGIN, "X-OpenRouter-Key": "secret-key"}
    with (
        patch(
            "apps.playground.backend.service._live_generate", return_value={"output": "ok"}
        ) as run,
        client(token=AUTH_TOKEN, enable_live=True) as http,
    ):
        response = http.post(
            "/api/run",
            headers=headers,
            json={
                "example_id": "generation",
                "value": "hello",
                "live": True,
                "model": "openrouter/free",
            },
        )
        assert response.status_code == 200
        assert "secret-key" not in response.text
        run.assert_called_once_with(
            "generation", "hello", api_key="secret-key", model="openrouter/free"
        )


def test_free_model_catalog_filters_paid_and_malformed_entries() -> None:
    class Response:
        def raise_for_status(self) -> None:
            pass

        def json(self) -> dict[str, object]:
            return {
                "data": [
                    {
                        "id": "example/free:free",
                        "name": "Free",
                        "pricing": {"prompt": "0.000000", "completion": "0"},
                    },
                    {"id": "example/paid", "pricing": {"prompt": "0", "completion": "0"}},
                    {"id": "example/notfree:free", "pricing": {"prompt": "0", "completion": "1"}},
                    {"id": "example/bad:free", "pricing": {"prompt": "bad", "completion": "0"}},
                ]
            }

    with (
        patch("httpx.get", return_value=Response()),
        client(token=AUTH_TOKEN, enable_live=True) as http,
    ):
        response = http.get("/api/free-models", headers={"Authorization": f"Bearer {AUTH_TOKEN}"})
    assert response.json() == {"models": [{"id": "example/free:free", "name": "Free"}]}


def test_paid_model_rejected_before_contacting_provider() -> None:
    with pytest.raises(ValueError, match="free"):
        execute("generation", "hello", live=True, api_key="secret", model="example/paid")


def test_sdk_menu_matches_supported_top_level_exports() -> None:
    import re

    import applied_ai

    frontend = (Path(__file__).resolve().parents[1] / "apps/playground/frontend/app.js").read_text()
    catalog = frontend.split("const sdkComponents = [", 1)[1].split("\n  ];", 1)[0]
    names = re.findall(r'^\s*\["(\w+)",', catalog, flags=re.MULTILINE)
    assert len(names) == len(set(names))
    assert set(names) == set(applied_ai.__all__) - {"__version__"}


def test_sdk_menu_covers_package_directories() -> None:
    import re

    root = Path(__file__).resolve().parents[1]
    frontend = (root / "apps/playground/frontend/app.js").read_text()
    catalog = frontend.split("const sdkModules = [", 1)[1].split("\n  ];", 1)[0]
    names = re.findall(r'^\s*\["(\w+)",', catalog, flags=re.MULTILINE)
    modules = {p.parent.name for p in (root / "src/applied_ai").glob("*/__init__.py")}
    assert len(names) == len(set(names))
    assert set(names) == modules


def test_sdk_source_catalog_covers_python_files_and_matches_disk() -> None:
    from apps.playground.backend.service import discover_sdk_modules

    root = Path(__file__).resolve().parents[1] / "src/applied_ai"
    modules = discover_sdk_modules()
    files = {item["path"]: item for module in modules for item in module["files"]}
    assert set(files) == {path.relative_to(root).as_posix() for path in root.rglob("*.py")}
    for path, item in files.items():
        assert item["source"] == (root / path).read_text(encoding="utf-8"), path
    assert any(member["name"] == "LLMRequest" for member in files["core/requests.py"]["members"])
    with client() as http:
        assert http.get("/api/catalog").json()["sdk_modules"] == modules


def test_sdk_source_catalog_ignores_symlinks_outside_sdk(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import apps.playground.backend.service as service

    sdk = tmp_path / "src/applied_ai/core"
    sdk.mkdir(parents=True)
    (sdk / "__init__.py").write_text("class Public:\n    pass\n")
    outside = tmp_path / "private.py"
    outside.write_text("secret = 'do not expose'\n")
    try:
        (sdk / "linked.py").symlink_to(outside)
    except OSError as exc:
        if getattr(exc, "winerror", None) == 1314:
            pytest.skip("Creating symlinks requires Windows developer mode or privileges")
        raise
    monkeypatch.setattr(service, "ROOT", tmp_path)
    modules = service.discover_sdk_modules()
    files = [item for module in modules for item in module["files"]]
    assert [item["path"] for item in files] == ["core/__init__.py"]
    assert files[0]["members"][0]["name"] == "Public"


def test_sdk_download_contains_installable_package_and_requires_auth() -> None:
    import io
    import zipfile

    root = Path(__file__).resolve().parents[1]
    with client(token=AUTH_TOKEN) as http:
        assert http.get("/api/sdk/download").status_code == 401
        response = http.get("/api/sdk/download", headers={"Authorization": f"Bearer {AUTH_TOKEN}"})
    assert response.status_code == 200
    assert response.headers["content-type"] == "application/zip"
    assert 'filename="applied-ai-sdk.zip"' in response.headers["content-disposition"]
    with zipfile.ZipFile(io.BytesIO(response.content)) as archive:
        names = set(archive.namelist())
        prefix = "applied-ai-sdk/"
        assert {
            prefix + file for file in ("pyproject.toml", "README.md", "LICENSE", "INSTALL_SDK.md")
        } <= names
        expected = {
            prefix + path.relative_to(root).as_posix()
            for path in (root / "src/applied_ai").rglob("*.py")
        }
        assert expected <= names
        assert prefix + "src/applied_ai/py.typed" in names
        assert all("__pycache__" not in name and ".env" not in name for name in names)
        assert (
            archive.read(prefix + "src/applied_ai/core/requests.py")
            == (root / "src/applied_ai/core/requests.py").read_bytes()
        )


def test_sdk_download_excludes_symlinks_and_non_source_files(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import io
    import zipfile

    import apps.playground.backend.service as service

    package = tmp_path / "src/applied_ai"
    package.mkdir(parents=True)
    for file in ("pyproject.toml", "README.md", "LICENSE"):
        (tmp_path / file).write_text("metadata")
    (package / "__init__.py").write_text("# package")
    (package / "credentials.txt").write_text("secret")
    outside = tmp_path / "private.py"
    outside.write_text("secret")
    try:
        (package / "linked.py").symlink_to(outside)
    except OSError as exc:
        if getattr(exc, "winerror", None) == 1314:
            pytest.skip("Creating symlinks requires Windows developer mode or privileges")
        raise
    monkeypatch.setattr(service, "ROOT", tmp_path)
    with zipfile.ZipFile(io.BytesIO(service.build_sdk_zip())) as archive:
        assert not any("linked.py" in name or "credentials" in name for name in archive.namelist())


def test_deployment_frontend_staging_keeps_expected_paths(tmp_path: Path) -> None:
    from scripts.build_playground_frontend import FRONTEND, build

    output = tmp_path / "site"
    build(output)
    for relative, original in (
        ("index.html", "index.html"),
        ("static/app.js", "app.js"),
        ("static/styles.css", "styles.css"),
    ):
        assert (output / relative).read_bytes() == (FRONTEND / original).read_bytes()
    assert {
        path.relative_to(output).as_posix() for path in output.rglob("*") if path.is_file()
    } == {
        "index.html",
        "static/app.js",
        "static/styles.css",
    }
    with pytest.raises(ValueError):
        build(FRONTEND)

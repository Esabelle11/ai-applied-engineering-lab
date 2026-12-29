"""Check that handbook scaffolding and examples exist."""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_nine_documented_categories_exist() -> None:
    categories = sorted((ROOT / "engineering_patterns").glob("[0-9][0-9]_*"))
    assert len(categories) == 9
    assert all((category / "README.md").is_file() for category in categories)


def test_shared_template_is_complete() -> None:
    template = ROOT / "engineering_patterns" / "_template"
    for name in ("README.md", "pattern.yaml", "config.example.yaml", "run.py"):
        assert (template / name).is_file()


def test_offline_example_is_present() -> None:
    pattern = ROOT / "engineering_patterns" / "01_prompt_engineering" / "prompt_templates"
    assert (pattern / "README.md").is_file()
    assert (pattern / "pattern.yaml").is_file()
    assert (pattern / "run.py").is_file()


def test_pattern_lessons_explain_and_show_the_offline_example() -> None:
    manifests = list((ROOT / "engineering_patterns").glob("[0-9][0-9]_*/**/pattern.yaml"))
    assert len(manifests) >= 110
    for manifest in manifests:
        readme = (manifest.parent / "README.md").read_text(encoding="utf-8")
        assert "## How to interpret the example" in readme, manifest
        assert "## Observed offline example" in readme, manifest
        assert "run.py" in readme, manifest


def test_educational_examples_describe_important_limitations() -> None:
    handbook = ROOT / "engineering_patterns"
    grounding = (handbook / "04_knowledge_and_context/citation_and_grounding/README.md").read_text()
    judge = (handbook / "06_evaluation_and_observability/llm_as_judge/README.md").read_text()
    sandbox = (
        handbook / "08_reasoning_and_execution/sandboxed_python_execution/README.md"
    ).read_text()
    assert "does not verify" in grounding
    assert "does not call an LLM judge" in judge
    assert "does not start Docker" in sandbox


def test_offline_example_runs_without_keys() -> None:
    import subprocess
    import sys

    result = subprocess.run(
        [
            sys.executable,
            str(
                ROOT
                / "engineering_patterns"
                / "01_prompt_engineering"
                / "prompt_templates"
                / "run.py"
            ),
        ],
        check=True,
        capture_output=True,
        text=True,
        timeout=10,
    )
    assert result.stdout.strip() == (
        "Explain retrieval-augmented generation to a beginner in 2 sentences."
    )

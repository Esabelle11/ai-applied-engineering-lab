"""Curated, bounded playground recipes composed from the existing SDK.

No shell execution, no arbitrary module imports, no Docker access, no generated code.
"""

from __future__ import annotations

import ast
import io
import json
import re
import zipfile
from dataclasses import asdict, dataclass
from decimal import Decimal, InvalidOperation
from pathlib import Path
from time import perf_counter
from typing import Any

import yaml

from applied_ai.core import LLMRequest, Message
from applied_ai.knowledge import Document, LexicalRetriever, answer_with_context
from applied_ai.orchestration import GraphNode, StateGraph
from applied_ai.prompting import PromptTemplate
from applied_ai.providers.factory import ProviderFactory
from applied_ai.providers.mock import MockProvider
from applied_ai.reasoning import VerificationLoop

ROOT = Path(__file__).resolve().parents[3]

CASE_STUDIES = (
    "autonomous_debate",
    "citizen_assist",
    "loop_tool_agent",
    "prompt_forge",
    "whybuddy",
)

CASE_MEDIA = {
    "whybuddy-video": "whybuddy/data/bee_honey_replay/final_eebf368b7c694705b673059aa602c7a3.mp4",
    "whybuddy-audio": "whybuddy/data/bee_honey_replay/eebf368b7c694705b673059aa602c7a3.mp3",
    "debate-audio": "autonomous_debate/data/18ad16d6-8341-4b76-bb61-ed65ef4a1a94.mp3",
    **{
        f"whybuddy-slide-{index}": f"whybuddy/data/bee_honey_replay/slide_{index}.png"
        for index in range(7)
    },
}


def case_media_path(media_id: str) -> Path:
    """Resolve only explicitly registered case-study replay media."""
    if media_id not in CASE_MEDIA:
        raise LookupError("Unknown case-study media")
    root = (ROOT / "case_studies").resolve()
    path = root / CASE_MEDIA[media_id]
    if not path.is_file() or not path.resolve().is_relative_to(root):
        raise LookupError("Case-study media unavailable")
    return path


def discover_case_study_sources() -> dict[str, list[dict[str, str]]]:
    """Return readable Python sources for the five handbook case studies."""
    root = (ROOT / "case_studies").resolve()
    result: dict[str, list[dict[str, str]]] = {}
    for study in CASE_STUDIES:
        directory = root / study
        files = []
        if directory.is_dir() and not directory.is_symlink():
            for path in sorted(directory.glob("*.py")):
                if path.is_file() and not path.is_symlink() and path.resolve().parent == directory:
                    files.append({"name": path.name, "source": path.read_text(encoding="utf-8")})
        result[study] = files
    return result


def discover_case_study_overviews() -> dict[str, str]:
    """Load optional overview.md files from registered case-study directories."""
    root = (ROOT / "case_studies").resolve()
    overviews: dict[str, str] = {}
    for study in CASE_STUDIES:
        directory = root / study
        path = directory / "overview.md"
        if (
            directory.is_dir()
            and not directory.is_symlink()
            and path.is_file()
            and not path.is_symlink()
            and path.resolve().parent == directory
        ):
            overviews[study] = path.read_text(encoding="utf-8")
    return overviews


def civic_chat_examples() -> dict[str, Any]:
    """Return the three illustrative civic conversations."""
    path = ROOT / "case_studies" / "citizen_assist" / "data" / "chat_examples.json"
    return json.loads(path.read_text(encoding="utf-8"))


def math_sample_result() -> dict[str, Any]:
    """Read the illustrative math-agent sample."""
    path = ROOT / "case_studies" / "loop_tool_agent" / "data" / "sample_result.json"
    return json.loads(path.read_text(encoding="utf-8"))


def prompt_sample_result() -> dict[str, Any]:
    """Return the captured PromptForge request and its validated analysis."""
    from case_studies.prompt_forge.run import DEFAULT_PROMPT, captured_portfolio_analysis

    return {"prompt": DEFAULT_PROMPT, "analysis": captured_portfolio_analysis()}


def whybuddy_sample_result() -> dict[str, Any]:
    """Return the saved lesson text and scene prompts for the media replay."""
    from case_studies.whybuddy.run import REPLAY_PATH, replay

    lesson = replay()
    capture = json.loads(REPLAY_PATH.read_text(encoding="utf-8"))
    return {
        "question": lesson.question,
        "script": lesson.script,
        "imagePrompts": capture["imagePrompts"],
    }


def discover_case_runtime_sources() -> dict[str, dict[str, Any]]:
    """Expose fixed simulation functions with their exact source locations."""
    locations = {
        "workflow": (Path(__file__), "execute"),
        "prompt_review": (Path(__file__).with_name("case_workflows.py"), "review_prompt_offline"),
        "prompt_agents": (
            Path(__file__).with_name("case_workflows.py"),
            "promptforge_agent_instruction",
        ),
        "calculator": (Path(__file__).with_name("case_calculator.py"), "calculate"),
    }
    result: dict[str, dict[str, Any]] = {}
    for key, (path, name) in locations.items():
        source = path.read_text(encoding="utf-8")
        tree = ast.parse(source, filename=str(path))
        node = next(
            item for item in tree.body if isinstance(item, ast.FunctionDef) and item.name == name
        )
        if key == "workflow":
            node = next(
                item
                for item in node.body
                if isinstance(item, ast.If)
                and isinstance(item.test, ast.Compare)
                and ast.get_source_segment(source, item.test)
                == 'example_id == "case_workflow_step"'
            )
        result[key] = {
            "filename": path.name,
            "line": node.lineno,
            "source": ast.get_source_segment(source, node),
        }
        if key == "workflow":
            branches = {
                "debate": 'case == "autonomous_debate"',
                "math_agent": 'case == "math_agent"',
                "civic_offline": 'case == "citizen_assist"',
            }
            for branch_name, condition in branches.items():
                branch = next(
                    item
                    for item in ast.walk(node)
                    if isinstance(item, ast.If)
                    and ast.get_source_segment(source, item.test) == condition
                )
                result[branch_name] = {
                    "filename": path.name,
                    "line": branch.lineno,
                    "source": ast.get_source_segment(source, branch),
                }
    return result


def discover_math_practice() -> list[dict[str, Any]]:
    """List the supplied practice questions without revealing their answers."""
    from case_studies.loop_tool_agent.data import load_questions

    return [{"id": question.index, "question": question.problem} for question in load_questions()]


def build_sdk_zip() -> bytes:
    """Build an installable SDK source archive from a fixed allowlist."""
    root = ROOT.resolve()
    package = root / "src" / "applied_ai"
    required = [root / "pyproject.toml", root / "README.md", root / "LICENSE"]
    if (
        not package.is_dir()
        or package.is_symlink()
        or any(not path.is_file() or path.is_symlink() for path in required)
    ):
        raise FileNotFoundError("SDK packaging files are unavailable")
    files = list(required)
    for path in sorted(package.rglob("*")):
        if path.name != "py.typed" and path.suffix != ".py":
            continue
        if not path.is_file() or not path.resolve().is_relative_to(package.resolve()):
            continue
        if any(
            part.is_symlink()
            for part in (path, *path.parents)
            if part != package and part.is_relative_to(package)
        ):
            continue
        files.append(path)
    if (package / "__init__.py") not in files:
        raise FileNotFoundError("SDK package is unavailable")
    output = io.BytesIO()
    with zipfile.ZipFile(output, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for path in files:
            archive.write(path, f"applied-ai-sdk/{path.relative_to(root).as_posix()}")
        archive.writestr(
            "applied-ai-sdk/INSTALL_SDK.md",
            "# Install the Python SDK\n\n"
            "Requires Python 3.12 or newer. From this extracted directory, run:\n\n"
            "```bash\npython -m pip install .\n```\n\n"
            "This installs the SDK and its required dependencies. Optional provider "
            "dependencies can be installed with `python -m pip install '.[providers]'`. "
            "The full project README describes the repository and may mention files "
            "that are not included in this SDK-only archive.\n",
        )
    return output.getvalue()


def discover_sdk_modules() -> list[dict[str, Any]]:
    """Return SDK Python files and their definitions without importing or executing them."""
    root = ROOT / "src" / "applied_ai"
    if not root.is_dir():
        return []

    def describe(path: Path) -> dict[str, Any]:
        source = path.read_text(encoding="utf-8")
        tree = ast.parse(source, filename=str(path))
        members = []
        for node in tree.body:
            if isinstance(
                node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)
            ) and not node.name.startswith("_"):
                members.append(
                    {
                        "name": node.name,
                        "kind": "class" if isinstance(node, ast.ClassDef) else "function",
                        "description": (ast.get_docstring(node) or "").split("\n", 1)[0],
                    }
                )
        return {"path": path.relative_to(root).as_posix(), "source": source, "members": members}

    def safe(path: Path) -> bool:
        return (
            path.is_file()
            and path.resolve().is_relative_to(root.resolve())
            and not any(
                part.is_symlink()
                for part in [path, *path.parents]
                if part != root and part.is_relative_to(root)
            )
        )

    modules = []
    root_files = [describe(path) for path in sorted(root.glob("*.py")) if safe(path)]
    if root_files:
        modules.append({"name": "(root)", "files": root_files})
    for directory in sorted(root.iterdir()):
        if (
            directory.is_symlink()
            or not directory.is_dir()
            or not (directory / "__init__.py").is_file()
        ):
            continue
        files = [describe(path) for path in sorted(directory.rglob("*.py")) if safe(path)]
        modules.append({"name": directory.name, "files": files})
    return modules


@dataclass(frozen=True)
class ExampleSpec:
    id: str
    title: str
    category: str
    summary: str
    parameter_name: str
    placeholder: str
    default: str
    live_supported: bool = False


EXAMPLES = (
    ExampleSpec(
        "generation",
        "Provider-neutral generation",
        "02 Model Integration",
        "Same request/response contract with a mock or an opt-in live provider.",
        "prompt",
        "Ask a short question",
        "What is retrieval-augmented generation?",
        True,
    ),
    ExampleSpec(
        "prompt_template",
        "Prompt template",
        "01 Prompt Engineering",
        "Render a bounded reusable template then generate a response.",
        "topic",
        "Enter a topic",
        "vector retrieval",
        True,
    ),
    ExampleSpec(
        "grounded_retrieval",
        "Source-aware retrieval",
        "04 Knowledge & Context",
        "Lexical search over synthetic public-help documents; source identifiers included.",
        "question",
        "Try: passport renewal",
        "How do I renew a passport?",
    ),
    ExampleSpec(
        "state_graph",
        "Agent state graph",
        "03 Agent Orchestration",
        "Pass state across three bounded nodes without external tools.",
        "topic",
        "Debate topic",
        "Should schools teach coding?",
    ),
    ExampleSpec(
        "verification",
        "Bounded verification loop",
        "08 Reasoning & Execution",
        "A scripted incorrect answer is rejected before a correct answer is accepted.",
        "question",
        "Math task (demo uses 17 × 23 + 9)",
        "Compute 17 * 23 + 9",
    ),
    ExampleSpec(
        "case_prompt_forge",
        "Prompt Forge replay",
        "Case studies",
        "Replay a fixed prompt-analysis fixture; no model call is made.",
        "fixture",
        "Fixed replay",
        "Show Prompt Forge replay",
    ),
    ExampleSpec(
        "case_citizen_assist",
        "CitizenAssist replay",
        "Case studies",
        "Replay a synthetic report decision; no report is submitted.",
        "fixture",
        "Fixed replay",
        "Show CitizenAssist replay",
    ),
    ExampleSpec(
        "case_debate",
        "Autonomous Debate replay",
        "Case studies",
        "Explore a saved debate and try a source-based discussion.",
        "fixture",
        "Fixed replay",
        "Show Debate replay",
    ),
    ExampleSpec(
        "case_whybuddy",
        "WhyBuddy replay",
        "Case studies",
        "Explore a saved illustrated lesson and create a lesson script.",
        "fixture",
        "Fixed replay",
        "Show WhyBuddy replay",
    ),
    ExampleSpec(
        "case_loop_agent",
        "Loop Tool Agent overview",
        "Case studies",
        "Explore an agent tool loop and try bounded arithmetic.",
        "fixture",
        "Fixed illustration",
        "Show tool loop overview",
    ),
)
INDEX = {example.id: example for example in EXAMPLES}


def fetch_free_models() -> list[dict[str, str]]:
    import httpx

    response = httpx.get("https://openrouter.ai/api/v1/models", timeout=10.0)
    response.raise_for_status()
    models = response.json()["data"]
    if not isinstance(models, list):
        raise ValueError("Invalid model catalog")
    free = []
    for item in models:
        if not isinstance(item, dict):
            continue
        model_id, pricing = item.get("id"), item.get("pricing")
        if not isinstance(model_id, str) or not isinstance(pricing, dict):
            continue
        if not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+:free", model_id):
            continue
        try:
            free_tokens = (
                Decimal(str(pricing["prompt"])) == 0 and Decimal(str(pricing["completion"])) == 0
            )
        except (KeyError, InvalidOperation):
            continue
        if free_tokens:
            free.append({"id": model_id, "name": str(item.get("name") or model_id)[:200]})
    return free


def lesson_overview(markdown: str) -> str:
    """Remove the repeated title and run sections from a normalized lesson."""
    result: list[str] = []
    skipping_run = False
    in_fence = False
    for line in markdown.splitlines():
        if line.startswith("```") or line.startswith("~~~"):
            in_fence = not in_fence
        if not in_fence and re.match(r"^#\s+", line):
            continue
        if not in_fence and re.match(r"^##\s+", line):
            skipping_run = bool(re.match(r"^##\s+run\b", line, re.IGNORECASE))
            if skipping_run:
                continue
        if not skipping_run:
            result.append(line)
    return "\n".join(result).strip()


def discover_patterns() -> list[dict[str, Any]]:
    """Read handbook manifests for discovery only; never execute their entrypoints."""
    results: list[dict[str, Any]] = []
    category_order: dict[str, dict[str, int]] = {}
    for order_file in (ROOT / "engineering_patterns").glob("0[1-9]_*/learning_order.yaml"):
        try:
            config = yaml.safe_load(order_file.read_text(encoding="utf-8"))
        except (OSError, yaml.YAMLError):
            continue
        if not isinstance(config, dict) or not isinstance(config.get("patterns"), list):
            continue
        ids = config["patterns"]
        if not all(isinstance(item, str) for item in ids) or len(set(ids)) != len(ids):
            continue
        category_order[order_file.parent.name] = {item: index for index, item in enumerate(ids)}
    for path in sorted((ROOT / "engineering_patterns").glob("0[1-9]_*/**/pattern.yaml")):
        if path.parent.parent.name.startswith("_"):
            continue
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            continue
        entry = {
            "id": str(data.get("id", "")),
            "name": str(data.get("name", "")),
            "category": path.relative_to(ROOT / "engineering_patterns").parts[0],
            "status": str(data.get("status", "")),
            "offline": bool(data.get("supports_offline_testing", False)),
            "playground_example": next(
                (
                    e.id
                    for e in EXAMPLES
                    if (
                        (e.id == "generation" and path.parent.name == "basic_api_integration")
                        or (e.id == "prompt_template" and path.parent.name == "prompt_templates")
                        or (
                            e.id == "grounded_retrieval" and path.parent.name == "lexical_retrieval"
                        )
                    )
                ),
                None,
            ),
        }
        category = entry["category"]
        directory = path.parent.resolve()
        patterns_root = (ROOT / "engineering_patterns").resolve()
        root = (patterns_root / category).resolve()
        if root.parent == patterns_root and directory != root and directory.is_relative_to(root):
            for key, filename in (("lesson", "README.md"), ("source_code", "run.py")):
                source = directory / filename
                if source.is_file() and source.resolve().parent == directory:
                    entry[key] = source.read_text(encoding="utf-8")[:32000]
            if "lesson" in entry:
                entry["overview"] = lesson_overview(entry["lesson"])
        results.append(entry)
    results.sort(
        key=lambda entry: (
            entry["category"],
            category_order.get(entry["category"], {}).get(entry["id"], float("inf")),
            entry["name"].casefold(),
            entry["id"],
        )
    )
    return results


def _result(
    *,
    example: str,
    input_text: str,
    output: str,
    provider: str = "mock",
    model: str = "mock-model",
    attempts: int = 1,
    trace: list[dict[str, Any]] | None = None,
    validation: dict[str, Any] | None = None,
    tokens: dict[str, Any] | None = None,
    elapsed: float = 0.0,
    notes: str = "Synthetic offline demonstration",
) -> dict[str, Any]:
    return {
        "example": example,
        "input": input_text,
        "output": output,
        "provider": provider,
        "model": model,
        "attempts": attempts,
        "latency_ms": round(elapsed * 1000, 3),
        "latency_kind": "observed_wall",
        "trace": trace or [],
        "validation": validation or {"status": "not_evaluated"},
        "usage": tokens,
        "cost_usd": None,
        "cost_note": "Unavailable; not assumed zero",
        "notes": notes,
    }


def _live_generate(
    example: str, text: str, *, api_key: str | None = None, model: str | None = None
) -> dict[str, Any]:
    if api_key is None:
        selected = ProviderFactory(dotenv=ROOT / ".env").create(allow_live=True)
        provider, model_id = selected.provider, selected.model
    else:
        from applied_ai.providers.openrouter_provider import OpenRouterProvider

        model_id = model or "openrouter/free"
        if not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+:free|openrouter/free", model_id):
            raise ValueError("Choose the free router or a free model")
        if not api_key.strip() or len(api_key) > 512:
            raise ValueError("A valid OpenRouter key is required")
        provider = OpenRouterProvider(api_key=api_key)
    try:
        if provider.name == "mock":
            raise ValueError("Live mode requires a non-mock provider in .env")
        response = provider.generate(
            LLMRequest(
                model_id,
                (Message("user", text),),
                # Reasoning models may spend output budget before emitting text.
                # Keep enough headroom for both reasoning and the bounded reply.
                max_output_tokens=512,
                timeout_seconds=15,
            )
        )
        usage = asdict(response.usage) if response.usage is not None else None
        return _result(
            example=example,
            input_text=text,
            output=response.text,
            provider=response.provider,
            model=response.model,
            tokens=usage,
            elapsed=response.latency_seconds or 0,
            trace=[{"step": "provider.generate", "status": "completed", "kind": "live"}],
            notes="Opt-in live response; no quality guarantee. Cost not calculated.",
        )
    finally:
        close = getattr(provider, "close", None)
        if callable(close):
            close()


def execute(
    example_id: str,
    value: str,
    *,
    live: bool = False,
    api_key: str | None = None,
    model: str | None = None,
) -> dict[str, Any]:
    """Whitelisted, bounded SDK calls; never call arbitrary Python from user content."""
    if example_id == "case_workflow_step":
        from apps.playground.backend.case_workflows import prepare_step

        case, step, prompt, previous = prepare_step(value)
        if case == "autonomous_debate":
            from case_studies.autonomous_debate.run import (
                DebateTurn,
                ResearchBrief,
                TurnInstruction,
                _live_prompt,
            )

            motion_line, separator, source = prompt.partition("\nSource: ")
            if not separator or not motion_line.startswith("Motion: ") or not source.strip():
                raise ValueError("Provide both a debate motion and source brief")
            motion = motion_line.removeprefix("Motion: ").strip()
            if not motion:
                raise ValueError("Provide a debate motion")
            schedule = (
                TurnInstruction(
                    "Moderator", "OPENING", "Introduce the motion and the source neutrally."
                ),
                TurnInstruction(
                    "Speaker for", "BUILD", "Argue in favor using the supplied source."
                ),
                TurnInstruction(
                    "Speaker against", "CLASH", "Challenge the argument using the supplied source."
                ),
                TurnInstruction(
                    "Moderator", "CLOSING", "Summarize the positions and unresolved questions."
                ),
            )
            step_index = ("Moderator", "Speaker for", "Speaker against", "Moderator summary").index(
                step
            )
            if len(previous) != step_index:
                raise ValueError("Complete the earlier debate turns first")
            brief = ResearchBrief(
                "Learner brief", "Learner supplied", "", (source.strip(),), motion, source.strip()
            )
            transcript = tuple(
                DebateTurn(schedule[index].speaker, text, schedule[index].phase)
                for index, text in enumerate(previous)
            )
            if live:
                instruction = _live_prompt(brief, schedule[step_index], transcript)
                return _live_generate(example_id, instruction, api_key=api_key, model=model)
            snippets = (
                f"Motion: {motion}\nSource: {source.strip()}",
                f"For: Consider how the source might support '{motion}'. Evidence to examine: {source.strip()}",
                f"Against: Consider what the source leaves unresolved before accepting '{motion}'. Source: {source.strip()}",
                "Compare both positions against the source. Identify missing evidence before deciding.",
            )
            return _result(
                example=example_id,
                input_text=prompt,
                output=snippets[step_index],
                trace=[{"step": step, "status": "completed"}],
                notes="Offline debate guide based on the supplied source; no model was called.",
            )
        if case == "math_agent" and not live:
            raise ValueError(
                "The math agent requires live mode; use the offline calculator instead"
            )
        if live:
            if case == "math_agent":
                from apps.playground.backend.case_calculator import calculate

                if step == "Request calculation":
                    instruction = (
                        "Return one JSON object with key expression. Its value must be a single "
                        "arithmetic expression using numbers, parentheses and + - * / %. "
                        f"Do not use Python code. Problem: {prompt}"
                    )
                    response = _live_generate(example_id, instruction, api_key=api_key, model=model)
                    try:
                        action = json.loads(response["output"])
                        expression = action["expression"]
                        if not isinstance(expression, str):
                            raise ValueError
                    except (ValueError, TypeError, KeyError):
                        raise ValueError(
                            "The model did not return a valid calculator expression"
                        ) from None
                    answer, steps = calculate(expression)
                    # Keep the handoff compact: the next request validates this JSON,
                    # while the full operation list is returned separately for display.
                    response["output"] = json.dumps({"expression": expression, "result": answer})
                    response["trace"].extend(
                        {"step": calculation, "status": "completed"} for calculation in steps
                    )
                    response["trace"].append({"step": "bounded calculator", "status": "completed"})
                    return response
                if len(previous) != 1:
                    raise ValueError("Complete the calculator step before submitting an answer")
                try:
                    calculation = json.loads(previous[0])
                    expression = calculation["expression"]
                    verified, _ = calculate(expression)
                    if verified != calculation["result"]:
                        raise ValueError
                except (ValueError, TypeError, KeyError, json.JSONDecodeError):
                    raise ValueError("Invalid previous calculator result") from None
                payload = json.loads(value)
                dataset_id = payload.get("dataset_id")
                question = None
                if dataset_id is not None:
                    from case_studies.loop_tool_agent.data import load_questions

                    if type(dataset_id) is not int:
                        raise ValueError("Invalid practice problem")
                    question = next(
                        (item for item in load_questions() if item.index == dataset_id), None
                    )
                    if question is None or question.problem != prompt:
                        raise ValueError(
                            "The selected practice problem does not match the question"
                        )
                instruction = (
                    f"Solve this problem: {prompt}. A calculator verified {expression} = {verified}. "
                    + (
                        "Return only the final numerical answer; do not include explanation."
                        if question
                        else "Give your final answer and explain any limitations. Do not claim other tools ran."
                    )
                )
                response = _live_generate(example_id, instruction, api_key=api_key, model=model)
                if question:
                    try:
                        candidate = response["output"].strip()
                        if not re.fullmatch(r"[+-]?[0-9]+(?:\.[0-9]+)?", candidate):
                            raise ValueError
                        matches = Decimal(candidate) == Decimal(question.expected)
                    except (InvalidOperation, ValueError):
                        response["validation"] = {
                            "status": "unavailable",
                            "check": "dataset_answer",
                        }
                    else:
                        response["validation"] = {
                            "status": "passed" if matches else "failed",
                            "check": "dataset_answer",
                            "problem_id": dataset_id,
                        }
                return response
            if case in {"prompt_forge_single", "whybuddy", "citizen_assist"}:
                from case_studies.prompt_forge.run import analyze_prompt

                if api_key is None:
                    selected = ProviderFactory(dotenv=ROOT / ".env").create(allow_live=True)
                    provider, model_id = selected.provider, selected.model
                else:
                    from applied_ai.providers.openrouter_provider import OpenRouterProvider

                    model_id = model or "openrouter/free"
                    if not re.fullmatch(
                        r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+:free|openrouter/free", model_id
                    ):
                        raise ValueError("Choose the free router or a free model")
                    if not api_key.strip() or len(api_key) > 512:
                        raise ValueError("A valid OpenRouter key is required")
                    # Leave time for validation and cleanup within the public worker deadline.
                    provider = OpenRouterProvider(api_key=api_key, timeout_seconds=15)
                try:
                    if provider.name == "mock":
                        raise ValueError("Live mode requires a non-mock provider")
                    start = perf_counter()
                    if case == "whybuddy":
                        from case_studies.whybuddy.run import generate_lesson

                        analysis = asdict(generate_lesson(provider, model_id, prompt))
                        trace_step = "generate_lesson"
                    elif case == "citizen_assist":
                        from case_studies.citizen_assist.run import (
                            _load_routes,
                            _resolve_route,
                            generate_decision,
                        )

                        routes = _load_routes()
                        decision = generate_decision(provider, model_id, prompt, routes)
                        route, status = _resolve_route(decision, routes)
                        analysis = {
                            "decision": asdict(decision),
                            "route": asdict(route) if route else None,
                            "routing_status": status,
                        }
                        trace_step = "generate_decision and _resolve_route"
                    else:
                        analysis = analyze_prompt(provider, model_id, prompt)
                        trace_step = "analyze_prompt"
                    return _result(
                        example=example_id,
                        input_text=prompt,
                        output=json.dumps(analysis, ensure_ascii=False, indent=2),
                        provider=provider.name,
                        model=model_id,
                        elapsed=perf_counter() - start,
                        trace=[{"step": trace_step, "status": "completed"}],
                        notes="Live structured case-study result.",
                    )
                finally:
                    close = getattr(provider, "close", None)
                    if callable(close):
                        close()
            if case != "prompt_forge":
                raise ValueError("Unknown live case study workflow")
            from apps.playground.backend.case_workflows import promptforge_agent_instruction

            instruction = promptforge_agent_instruction(prompt, step, previous)
            return _live_generate(example_id, instruction, api_key=api_key, model=model)
        start = perf_counter()
        if case == "citizen_assist":
            from case_studies.citizen_assist.run import _load_routes

            routes = _load_routes()
            report, separator, location = prompt.partition("\nLocation: ")
            category = next(
                (
                    route
                    for route in routes
                    if route.category.lower().replace("_", " ") in report.lower()
                ),
                None,
            )
            ready = bool(category and separator and location.strip())
            if not category:
                question = "Is this about a streetlight, waste collection, or road hazard?"
            elif not ready:
                question = "Where is the issue located?"
            else:
                question = None
            output = json.dumps(
                {
                    "decision": {
                        "category": category.category if category else "NONE",
                        "ready_for_submission": ready,
                        "follow_up_question": question,
                    },
                    "route": asdict(category) if ready and category else None,
                    "routing_status": "READY_FOR_REVIEW" if ready else "NEEDS_MORE_INFORMATION",
                },
                ensure_ascii=False,
                indent=2,
            )
        elif case in {"prompt_forge", "prompt_forge_single"}:
            from apps.playground.backend.case_workflows import review_prompt_offline

            output = review_prompt_offline(prompt, step, previous)
        else:
            from case_studies.whybuddy.run import DEFAULT_QUESTION, REPLAY_PATH, replay

            if prompt.casefold().rstrip("? ") != DEFAULT_QUESTION.casefold().rstrip("? "):
                raise ValueError(
                    "The offline lesson uses the saved bee question; use live mode for a new question"
                )
            lesson = replay()
            capture = json.loads(REPLAY_PATH.read_text(encoding="utf-8"))
            output = {
                "Outline lesson": f"Question: {lesson.question}\nThe saved lesson includes seven illustrated scenes and narration.",
                "Write slide scripts": lesson.script,
                "Suggest image prompts": json.dumps(
                    capture["imagePrompts"], ensure_ascii=False, indent=2
                ),
            }[step]
        return _result(
            example=example_id,
            input_text=prompt,
            output=output,
            elapsed=perf_counter() - start,
            trace=[{"step": step, "status": "completed"}],
            notes="Guided offline illustration; no model call was made.",
        )
    if example_id == "case_math_calculator":
        if live:
            raise ValueError("The calculator runs offline")
        from apps.playground.backend.case_calculator import calculate

        start = perf_counter()
        dataset_id = None
        expression = value
        if value.lstrip().startswith("{"):
            try:
                payload = json.loads(value)
                expression = payload["expression"]
                dataset_id = payload["dataset_id"]
                if not isinstance(expression, str) or type(dataset_id) is not int:
                    raise ValueError
            except (ValueError, TypeError, KeyError):
                raise ValueError("Invalid practice problem or expression") from None
        answer, steps = calculate(expression)
        validation = None
        if dataset_id is not None:
            from case_studies.loop_tool_agent.data import load_questions

            question = next((item for item in load_questions() if item.index == dataset_id), None)
            if question is None:
                raise ValueError("Unknown dataset practice problem")
            try:
                matches = Decimal(str(answer)) == Decimal(question.expected)
            except InvalidOperation:
                raise ValueError("The practice answer cannot be checked") from None
            validation = {
                "status": "passed" if matches else "failed",
                "check": "dataset_answer",
                "problem_id": dataset_id,
            }
        return _result(
            example=example_id,
            input_text=expression,
            output=str(answer),
            elapsed=perf_counter() - start,
            trace=[{"step": step, "status": "completed"} for step in steps],
            validation=validation,
            notes="Bounded arithmetic calculator; no model-generated code is executed.",
        )
    if example_id not in INDEX:
        raise ValueError("Unknown executable example")
    if not isinstance(value, str) or not value.strip() or len(value) > 500:
        raise ValueError("Input must contain 1–500 characters")
    value = value.strip()
    if live:
        if not INDEX[example_id].live_supported:
            raise ValueError("Live mode is not supported for this example")
        text = (
            PromptTemplate("Explain {topic} in one concise sentence.").render({"topic": value})
            if example_id == "prompt_template"
            else value
        )
        if api_key is None:
            return _live_generate(example_id, text)
        return _live_generate(example_id, text, api_key=api_key, model=model)

    start = perf_counter()
    if example_id.startswith("case_"):
        if value != INDEX[example_id].default:
            raise ValueError("This demo only shows its fixed replay; use the displayed input")
        payload: dict[str, Any]
        if example_id == "case_prompt_forge":
            from case_studies.prompt_forge.run import DEFAULT_PROMPT, captured_portfolio_analysis

            payload = {"prompt": DEFAULT_PROMPT, "analysis": captured_portfolio_analysis()}
        elif example_id == "case_citizen_assist":
            from case_studies.citizen_assist.run import replay as citizen_replay

            citizen = citizen_replay()
            payload = {
                "message": citizen.message,
                "decision": asdict(citizen.decision),
                "route": asdict(citizen.route) if citizen.route else None,
                "routing_status": citizen.routing_status,
            }
        elif example_id == "case_debate":
            from case_studies.autonomous_debate.run import RESEARCH_PATH, _read_object
            from case_studies.autonomous_debate.run import replay as debate_replay

            debate = debate_replay()
            research = _read_object(RESEARCH_PATH, "research")
            payload = {
                "sample_input": {
                    "signal": {
                        key: research["signal"][key] for key in ("title", "source", "publishedAt")
                    },
                    "facts": {"facts": research["facts"]["facts"]},
                    "debate": {key: research["debate"][key] for key in ("topic", "background")},
                },
                "metadata": {
                    "signal": {"description": research["signal"]["description"]},
                    "facts": {key: research["facts"][key] for key in ("entities", "themes")},
                    "mode": research["mode"],
                    "intensity": research["intensity"],
                    "debate": {
                        key: research["debate"][key]
                        for key in ("framing", "emotion", "controversy")
                    },
                    "evaluation": research["evaluation"],
                    "average_eval": research["average_eval"],
                },
                "topic": debate.topic,
                "transcript": [asdict(turn) for turn in debate.transcript],
            }
        elif example_id == "case_whybuddy":
            from case_studies.whybuddy.run import replay as whybuddy_replay

            lesson = whybuddy_replay()
            payload = {"question": lesson.question, "script": lesson.script}
        elif example_id == "case_loop_agent":
            payload = {
                "example": "A model requests a calculation and receives tool feedback.",
                "sequence": ["request verification", "tool step omitted", "answer after feedback"],
                "execution": "Illustration only; no model or Python execution occurred.",
            }
        else:
            raise ValueError("Unknown executable example")
        return _result(
            example=example_id,
            input_text=value,
            output=json.dumps(payload, ensure_ascii=False, indent=2),
            provider="illustration" if example_id == "case_loop_agent" else "replay",
            model="static" if example_id == "case_loop_agent" else "stored-fixture",
            elapsed=perf_counter() - start,
            trace=[{"step": "load fixed replay", "status": "completed"}],
            notes=(
                "Fixed illustration; no model or code was run."
                if example_id == "case_loop_agent"
                else "Fixed replay; no user input was sent to a model or external service."
            ),
        )
    if example_id == "generation":
        response = MockProvider(
            default_text="A language model uses retrieved passages to ground its reply."
        ).generate(LLMRequest("mock-model", (Message("user", value),)))
        return _result(
            example=example_id,
            input_text=value,
            output=response.text,
            elapsed=perf_counter() - start,
            trace=[{"step": "MockProvider.generate", "status": "completed"}],
            validation={"status": "passed", "check": "response_nonempty"},
        )

    if example_id == "prompt_template":
        prompt = PromptTemplate("Explain {topic} in one concise sentence.").render({"topic": value})
        response = MockProvider(
            default_text="Templates separate reusable instructions from task variables."
        ).generate(LLMRequest("mock-model", (Message("user", prompt),)))
        return _result(
            example=example_id,
            input_text=prompt,
            output=response.text,
            elapsed=perf_counter() - start,
            trace=[
                {"step": "PromptTemplate.render", "status": "completed"},
                {"step": "MockProvider.generate", "status": "completed"},
            ],
        )

    if example_id == "grounded_retrieval":
        retriever = LexicalRetriever(
            (
                Document(
                    "HELP-1", "Passport renewal requires an appointment and identity verification."
                ),
                Document("HELP-2", "Lost cards should be reported to the issuing bank promptly."),
                Document("HELP-3", "Permit applications require supporting documents."),
            )
        )
        matched = retriever.search(value)
        if not matched:
            raise LookupError("No matching source documents")
        fixture_reply = f"{matched[0].text} [{matched[0].id}]"
        answer = answer_with_context(
            MockProvider(default_text=fixture_reply), "mock-model", retriever, value
        )
        citations = re.findall(r"\[(HELP-\d+)\]", answer.response.text)
        valid_ids = bool(citations) and all(c in answer.retrieved_ids for c in citations)
        return _result(
            example=example_id,
            input_text=value,
            output=answer.response.text,
            elapsed=perf_counter() - start,
            trace=[
                {
                    "step": "LexicalRetriever.search",
                    "status": "completed",
                    "source_ids": list(answer.retrieved_ids),
                },
                {"step": "MockProvider.generate", "status": "completed"},
            ],
            validation={
                "status": "passed" if valid_ids else "failed",
                "source_ids": list(answer.retrieved_ids),
                "cited_ids": citations,
                "note": "Citation ID check only; semantic grounding not established",
            },
        )

    if example_id == "state_graph":
        graph = StateGraph(
            {
                "opening": GraphNode(
                    lambda state: ({"opening": f"Opening question: {state['topic']}"}, "counter")
                ),
                "counter": GraphNode(
                    lambda _: (
                        {"counter": "Counterpoint: consider potential drawbacks."},
                        "summary",
                    )
                ),
                "summary": GraphNode(
                    lambda _: (
                        {"summary": "Compare the strongest arguments before deciding."},
                        None,
                    )
                ),
            },
            start="opening",
        )
        snapshot = graph.execute({"topic": value}, max_steps=3)
        return _result(
            example=example_id,
            input_text=value,
            output="\n".join(snapshot.data[node] for node in snapshot.history),
            elapsed=perf_counter() - start,
            trace=[{"step": step, "status": "completed"} for step in snapshot.history],
            validation={
                "status": "passed" if snapshot.completed else "failed",
                "check": "graph_completion",
            },
        )

    if example_id == "verification":
        # Deliberately scoped to a fixed, independent arithmetic fixture.
        # No user-supplied Python or model-generated code executes in the server.
        if value not in {"Compute 17 * 23 + 9", "Compute 17 * 23 + 9."}:
            raise ValueError("This demonstration supports only: Compute 17 * 23 + 9")

        class ScriptedMock(MockProvider):
            def generate(self, request: LLMRequest) -> Any:
                self.call_count += 1
                from applied_ai.core.responses import LLMResponse

                return LLMResponse(
                    "401" if self.call_count == 1 else "400", request.model, self.name
                )

        provider = ScriptedMock()
        outcome = VerificationLoop(provider, "mock-model", max_attempts=2).solve(
            "Compute 17 * 23 + 9; output only the integer.", lambda s: s.strip() == "400"
        )
        return _result(
            example=example_id,
            input_text=value,
            output=outcome.answer,
            elapsed=perf_counter() - start,
            attempts=outcome.attempts,
            trace=[
                {"step": "verify", "status": "rejected", "attempt": 1},
                {"step": "verify", "status": "accepted", "attempt": 2},
            ],
            validation={
                "status": "passed" if outcome.accepted else "failed",
                "check": "fixed_math_oracle",
                "expected": "400",
            },
            notes="Fixed synthetic math fixture; input text does not change the problem.",
        )
    raise AssertionError("Unreachable example")

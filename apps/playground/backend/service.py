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
        "Read a fixed debate transcript; no media is served.",
        "fixture",
        "Fixed replay",
        "Show Debate replay",
    ),
    ExampleSpec(
        "case_whybuddy",
        "WhyBuddy replay",
        "Case studies",
        "Read a fixed lesson; no media is served or generated.",
        "fixture",
        "Fixed replay",
        "Show WhyBuddy replay",
    ),
    ExampleSpec(
        "case_loop_agent",
        "Loop Tool Agent overview",
        "Case studies",
        "Illustrate the bounded tool loop; no Python or model-generated code runs.",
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
            from case_studies.autonomous_debate.run import replay as debate_replay

            debate = debate_replay()
            payload = {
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

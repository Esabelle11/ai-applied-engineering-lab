"""Case study steps accept only the registered workflows and bounded input."""

import json
from dataclasses import dataclass

import pytest

from apps.playground.backend.case_workflows import WORKFLOWS
from apps.playground.backend.service import execute


def test_math_agent_verifies_calculator_result_before_answer(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from apps.playground.backend import service

    prompts: list[str] = []

    def generate(example: str, text: str, **kwargs: object) -> dict:
        prompts.append(text)
        if len(prompts) == 1:
            return {"output": json.dumps({"expression": "17 * 23 + 9"}), "trace": []}
        return {"output": "400", "trace": []}

    monkeypatch.setattr(service, "_live_generate", generate)
    first = json.dumps({"case": "math_agent", "step": 0, "input": "Compute 17 * 23 + 9"})
    calculation = execute("case_workflow_step", first, live=True, api_key="test-key")["output"]
    assert json.loads(calculation)["result"] == 400
    second = json.dumps(
        {"case": "math_agent", "step": 1, "input": "Compute 17 * 23 + 9", "previous": [calculation]}
    )
    assert execute("case_workflow_step", second, live=True, api_key="test-key")["output"] == "400"
    assert "17 * 23 + 9 = 400" in prompts[1]


def test_math_agent_rejects_model_code_and_forged_feedback(monkeypatch: pytest.MonkeyPatch) -> None:
    from apps.playground.backend import service

    monkeypatch.setattr(
        service,
        "_live_generate",
        lambda *args, **kwargs: {"output": '{"expression":"__import__(\\"os\\")"}', "trace": []},
    )
    first = json.dumps({"case": "math_agent", "step": 0, "input": "calculate"})
    with pytest.raises(ValueError):
        execute("case_workflow_step", first, live=True, api_key="test-key")
    forged = json.dumps({"expression": "1 + 1", "result": 9})
    second = json.dumps(
        {"case": "math_agent", "step": 1, "input": "calculate", "previous": [forged]}
    )
    with pytest.raises(ValueError, match="Invalid previous"):
        execute("case_workflow_step", second, live=True, api_key="test-key")


def test_promptforge_live_handoffs_preserve_previous_outputs(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from apps.playground.backend import service

    calls: list[str] = []

    def generate(example: str, text: str, **kwargs: object) -> dict:
        calls.append(text)
        return {"output": f"agent result {len(calls)}"}

    monkeypatch.setattr(service, "_live_generate", generate)
    outputs: list[str] = []
    for step in range(3):
        payload = json.dumps(
            {"case": "prompt_forge", "step": step, "input": "Build a chatbot", "previous": outputs}
        )
        outputs.append(execute("case_workflow_step", payload, live=True, api_key="key")["output"])
    assert "agent result 1" in calls[1]
    assert "agent result 2" in calls[2]
    assert "unresolved questions" in calls[1]
    assert "preceding draft" in calls[2]


def test_promptforge_live_rejects_missing_handoff() -> None:
    payload = json.dumps({"case": "prompt_forge", "step": 2, "input": "Build a chatbot"})
    with pytest.raises(ValueError, match="earlier PromptForge"):
        execute("case_workflow_step", payload, live=True, api_key="key")


def test_live_debate_instructs_speakers_to_use_supplied_source(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from apps.playground.backend import service

    captured: list[str] = []

    def generate(example: str, text: str, **kwargs: object) -> dict:
        captured.append(text)
        return {"output": "A supported argument"}

    monkeypatch.setattr(service, "_live_generate", generate)
    payload = json.dumps(
        {
            "case": "autonomous_debate",
            "step": 1,
            "input": "Motion: Ban phones\nSource: Phones distract some students.",
            "previous": ["Introduction"],
        }
    )
    result = execute("case_workflow_step", payload, live=True, api_key="test-key")
    assert result["output"] == "A supported argument"
    assert "use only these as factual claims" in captured[0]
    assert "Phones distract some students" in captured[0]


def test_civic_live_uses_validated_decision_and_approved_route(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from applied_ai.providers import openrouter_provider
    from case_studies.citizen_assist import run as civic

    class Provider:
        name = "openrouter"

        def __init__(self, *, api_key: str, timeout_seconds: float) -> None:
            pass

        def close(self) -> None:
            pass

    captured = civic.replay()
    monkeypatch.setattr(openrouter_provider, "OpenRouterProvider", Provider)
    monkeypatch.setattr(civic, "generate_decision", lambda *args: captured.decision)
    payload = json.dumps({"case": "citizen_assist", "step": 0, "input": captured.message})
    result = execute("case_workflow_step", payload, live=True, api_key="test-key")
    output = json.loads(result["output"])
    assert output["routing_status"] == captured.routing_status
    assert output["route"]["agency_name"] == captured.route.agency_name


def test_offline_civic_requests_location_before_routing() -> None:
    def run(message: str) -> dict:
        payload = json.dumps({"case": "citizen_assist", "step": 0, "input": message})
        return json.loads(execute("case_workflow_step", payload)["output"])

    incomplete = run("A streetlight is out")
    assert incomplete["route"] is None
    assert incomplete["decision"]["follow_up_question"] == "Where is the issue located?"
    complete = run("A streetlight is out\nLocation: 18 River Walk")
    assert complete["routing_status"] == "READY_FOR_REVIEW"
    assert complete["route"]["category"] == "STREETLIGHT"


def test_whybuddy_live_calls_lesson_generator(monkeypatch: pytest.MonkeyPatch) -> None:
    from applied_ai.providers import openrouter_provider
    from case_studies.whybuddy import run as whybuddy

    class Provider:
        name = "openrouter"

        def __init__(self, *, api_key: str, timeout_seconds: float) -> None:
            pass

        def close(self) -> None:
            pass

    @dataclass
    class Lesson:
        script: str
        image_prompts: list[str]

    monkeypatch.setattr(openrouter_provider, "OpenRouterProvider", Provider)
    monkeypatch.setattr(
        whybuddy, "generate_lesson", lambda provider, model, question: Lesson(question, ["bee"])
    )
    payload = json.dumps({"case": "whybuddy", "step": 0, "input": "Why bees?"})
    result = execute("case_workflow_step", payload, live=True, api_key="test-key")
    assert json.loads(result["output"])["image_prompts"] == ["bee"]
    assert result["trace"][0]["step"] == "generate_lesson"


def test_single_agent_live_uses_promptforge_reviewer(monkeypatch: pytest.MonkeyPatch) -> None:
    from applied_ai.providers import openrouter_provider
    from case_studies.prompt_forge import run as promptforge

    class Provider:
        name = "openrouter"

        def __init__(self, *, api_key: str, timeout_seconds: float) -> None:
            assert api_key == "test-key"

        def close(self) -> None:
            pass

    calls = []

    def analyze(provider: Provider, model: str, prompt: str) -> dict:
        calls.append((model, prompt))
        return {"improvedPrompt": "A clearer request"}

    monkeypatch.setattr(openrouter_provider, "OpenRouterProvider", Provider)
    monkeypatch.setattr(promptforge, "analyze_prompt", analyze)
    payload = json.dumps({"case": "prompt_forge_single", "step": 0, "input": "Build a chatbot"})
    result = execute("case_workflow_step", payload, live=True, api_key="test-key")
    assert calls == [("openrouter/free", "Build a chatbot")]
    assert json.loads(result["output"])["improvedPrompt"] == "A clearer request"


@pytest.mark.parametrize("case", [case for case in WORKFLOWS if case != "math_agent"])
def test_offline_steps_return_results(case: str) -> None:
    previous: list[str] = []
    for step in range(len(WORKFLOWS[case])):
        if case == "whybuddy":
            prompt = "Why do bees make honey?"
        elif case == "autonomous_debate":
            prompt = "Motion: Limit phones\nSource: Some students report distractions."
        else:
            prompt = "streetlight"
        value = json.dumps({"case": case, "step": step, "input": prompt, "previous": previous})
        result = execute("case_workflow_step", value)
        assert result["output"]
        assert "offline" in result["notes"].lower()
        previous.append(result["output"][:600])


def test_offline_promptforge_reviewer_uses_request_and_prior_draft() -> None:
    prompt = "Build a chatbot for students"
    outputs: list[str] = []
    for step in range(3):
        payload = json.dumps(
            {"case": "prompt_forge", "step": step, "input": prompt, "previous": outputs}
        )
        outputs.append(execute("case_workflow_step", payload)["output"])
    assert "audience" in outputs[0]
    assert prompt in outputs[1]
    assert outputs[1] in outputs[2]


def test_whybuddy_offline_uses_real_saved_script_and_prompts() -> None:
    from case_studies.whybuddy.run import REPLAY_PATH, replay

    payload = {"case": "whybuddy", "step": 1, "input": "Why do bees make honey?"}
    assert execute("case_workflow_step", json.dumps(payload))["output"] == replay().script
    payload["step"] = 2
    prompts = json.loads(execute("case_workflow_step", json.dumps(payload))["output"])
    assert prompts == json.loads(REPLAY_PATH.read_text(encoding="utf-8"))["imagePrompts"]
    payload["input"] = "Why do stars shine?"
    with pytest.raises(ValueError, match="offline lesson"):
        execute("case_workflow_step", json.dumps(payload))


@pytest.mark.parametrize("value", ["{}", "[]", '{"case":"missing","step":0,"input":"x"}'])
def test_invalid_workflow_is_rejected(value: str) -> None:
    with pytest.raises(ValueError):
        execute("case_workflow_step", value)


def test_live_math_checks_dataset_answer_and_rejects_mismatched_question(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from apps.playground.backend import service
    from case_studies.loop_tool_agent.data import load_questions

    problem = load_questions()[0]
    feedback = json.dumps({"expression": "1 + 1", "result": 2})
    monkeypatch.setattr(
        service, "_live_generate", lambda *args, **kwargs: {"output": problem.expected}
    )
    payload = {
        "case": "math_agent",
        "step": 1,
        "input": problem.problem,
        "previous": [feedback],
        "dataset_id": problem.index,
    }
    result = execute("case_workflow_step", json.dumps(payload), live=True, api_key="key")
    assert result["validation"]["status"] == "passed"
    payload["input"] = "Another question"
    with pytest.raises(ValueError, match="does not match"):
        execute("case_workflow_step", json.dumps(payload), live=True, api_key="key")


def test_math_agent_handoff_stays_bounded_for_long_calculation(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from apps.playground.backend import service

    expression = " + ".join(["1"] * 18)
    responses = iter(
        [
            {"output": json.dumps({"expression": expression}), "trace": []},
            {"output": "18", "trace": []},
        ]
    )
    monkeypatch.setattr(service, "_live_generate", lambda *args, **kwargs: next(responses))
    first = json.dumps({"case": "math_agent", "step": 0, "input": "Add eighteen ones"})
    calculation = execute("case_workflow_step", first, live=True, api_key="key")
    assert len(calculation["output"]) < 600
    assert len(calculation["trace"]) > 10
    second = json.dumps(
        {
            "case": "math_agent",
            "step": 1,
            "input": "Add eighteen ones",
            "previous": [calculation["output"]],
        }
    )
    assert execute("case_workflow_step", second, live=True, api_key="key")["output"] == "18"


@pytest.mark.parametrize("case", ["citizen_assist", "whybuddy", "prompt_forge_single"])
def test_structured_live_cases_use_real_adapter_and_validate_mocked_http(
    case: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Exercise real request construction and parsing; no network or provider cost."""
    from applied_ai.providers.http_common import HTTPJSONTransport
    from case_studies.citizen_assist.run import REPLAY_PATH as CIVIC_REPLAY
    from case_studies.prompt_forge.run import DATA_PATH as PROMPT_REPLAY

    civic = json.loads(CIVIC_REPLAY.read_text(encoding="utf-8"))["result"]
    review = json.loads(PROMPT_REPLAY.read_text(encoding="utf-8"))
    lesson = {"script": "Bees store honey as food.", "imagePrompts": ["one", "two", "three"]}
    expected = {"citizen_assist": civic, "whybuddy": lesson, "prompt_forge_single": review}[case]
    requests: list[dict] = []

    def fake_post(self, url, headers, payload, timeout_seconds=None):
        assert self.timeout == 15
        assert url == "https://openrouter.ai/api/v1/chat/completions"
        assert headers["Authorization"] == "Bearer fake-key"
        requests.append(payload)
        return (
            {
                "model": "openrouter/free",
                "choices": [{"message": {"content": json.dumps(expected)}}],
            },
            0.01,
            None,
        )

    monkeypatch.setattr(HTTPJSONTransport, "post", fake_post)
    value = json.dumps({"case": case, "step": 0, "input": "Test question"})
    result = execute("case_workflow_step", value, live=True, api_key="fake-key")
    result_data = json.loads(result["output"])
    assert result["provider"] == "openrouter"
    assert "fake-key" not in json.dumps(result)
    messages = requests[0]["messages"]
    assert any("schema" in message["content"].lower() for message in messages)
    if case == "citizen_assist":
        assert '"readyForSubmission"' in messages[0]["content"]
        assert result_data["routing_status"] == "READY_FOR_REVIEW"
    elif case == "whybuddy":
        assert '"imagePrompts"' in messages[0]["content"]
        assert result_data["image_prompts"] == ["one", "two", "three"]
    else:
        assert result_data["score"] == review["score"]

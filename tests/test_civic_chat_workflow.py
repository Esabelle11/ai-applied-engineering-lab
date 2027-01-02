from __future__ import annotations

import json

import pytest

from applied_ai.core import LLMResponse
from applied_ai.core.exceptions import InvalidStructuredOutputError
from case_studies.citizen_assist import chat_workflow


class Provider:
    name = "fake"

    def __init__(self, decision, reply="Hello from the demo."):
        self.decision = decision
        self.reply = reply
        self.requests = []

    def generate(self, request):
        self.requests.append(request)
        text = json.dumps(self.decision) if len(self.requests) == 1 else self.reply
        return LLMResponse(text, "test-model", self.name)


def decision(intent, knowledge_id=None, category=None, location=None, description=None):
    return dict(
        intent=intent,
        knowledge_id=knowledge_id,
        category=category,
        location=location,
        description=description,
    )


def test_information_path_passes_only_selected_entry_to_answer() -> None:
    provider = Provider(decision("INFORMATION", knowledge_id="TRANSIT"), "Demo transit answer.")
    result = chat_workflow.respond(provider, "model", "How can I travel?")
    assert result["metadata"]["information_id"] == "TRANSIT"
    assert result["reply"] == "Demo transit answer."
    assert "Demo city transit" in provider.requests[1].messages[0].content
    assert "Mosquito prevention" not in provider.requests[1].messages[0].content


def test_report_followup_and_route_never_submits() -> None:
    first = Provider(decision("REPORT", category="STREETLIGHT", description="Broken light"))
    result = chat_workflow.respond(first, "model", "The streetlight is broken.")
    assert result["metadata"]["missing_fields"] == ["location"]
    assert "no report has been submitted" in result["reply"].lower()
    follow = Provider(
        decision(
            "REPORT", category="STREETLIGHT", location="18 River Walk", description="Broken light"
        )
    )
    history = [
        {"role": "user", "content": "The streetlight is broken."},
        {"role": "assistant", "content": result["reply"]},
    ]
    result = chat_workflow.respond(follow, "model", "At 18 River Walk.", history)
    assert "streetlight is broken" in follow.requests[0].messages[1].content
    assert result["metadata"]["status"] == "ready_for_review"
    assert result["metadata"]["route"]["category"] == "STREETLIGHT"
    assert "no report has been submitted" in result["reply"].lower()


def test_chat_and_unknown_information() -> None:
    bot = Provider(decision("CHAT"), "Hello!")
    assert chat_workflow.respond(bot, "model", "Hi")["reply"] == "Hello!"
    unknown = Provider(decision("INFORMATION"))
    assert "don't have" in chat_workflow.respond(unknown, "model", "Unknown topic")["reply"]
    assert len(unknown.requests) == 1


def test_invalid_model_route_is_rejected() -> None:
    bot = Provider(decision("REPORT", category="MADE_UP"))
    with pytest.raises(InvalidStructuredOutputError):
        chat_workflow.respond(bot, "model", "Report a problem")

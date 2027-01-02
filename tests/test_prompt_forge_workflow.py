from __future__ import annotations

import json

import pytest

from applied_ai.core import LLMResponse
from applied_ai.core.capabilities import ProviderCapabilities
from applied_ai.core.exceptions import InvalidStructuredOutputError
from case_studies.prompt_forge import prompt_workflow
from case_studies.prompt_forge.run import captured_portfolio_analysis


class Provider:
    name = "fake"
    capabilities = ProviderCapabilities()

    def __init__(self, payload):
        self.payload = payload
        self.requests = []

    def generate(self, request):
        self.requests.append(request)
        return LLMResponse(json.dumps(self.payload), "model", self.name)


def test_review_sends_request_and_validates_captured_shape() -> None:
    expected = captured_portfolio_analysis()
    provider = Provider(expected)
    result = prompt_workflow.review_prompt(provider, "Build a portfolio")
    assert result == expected
    assert len(provider.requests) == 1
    assert provider.requests[0].model == "openrouter/free"
    assert "Build a portfolio" in provider.requests[0].messages[1].content
    assert "improvedPrompt" in provider.requests[0].messages[1].content


def test_invalid_review_is_rejected() -> None:
    with pytest.raises(InvalidStructuredOutputError):
        prompt_workflow.review_prompt(Provider({"score": 999}), "A request")


def test_parsed_provider_output_is_also_validated() -> None:
    class ParsedProvider(Provider):
        def generate(self, request):
            return LLMResponse("", "model", self.name, parsed_output={"score": 999})

    with pytest.raises(InvalidStructuredOutputError):
        prompt_workflow.review_prompt(ParsedProvider({}), "A request")


def test_blank_request_does_not_call_the_provider() -> None:
    provider = Provider({})
    with pytest.raises(ValueError):
        prompt_workflow.review_prompt(provider, "   ")
    assert not provider.requests

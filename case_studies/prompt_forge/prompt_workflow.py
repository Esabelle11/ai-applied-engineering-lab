"""Analyze one request and return a schema-validated prompt review.

Run: python -m case_studies.prompt_forge.prompt_workflow --prompt "Build a portfolio"
Set OPENROUTER_API_KEY in the environment or .env. This makes one live call.
"""

from __future__ import annotations

import argparse
import json
import os
from collections.abc import Sequence
from typing import Any

from applied_ai.core import LLMProvider, LLMRequest, Message, StructuredOutputSpec
from applied_ai.core.structured import parse_structured_output
from applied_ai.providers.factory import read_dotenv
from applied_ai.providers.openrouter_provider import OpenRouterProvider
from case_studies.prompt_forge.run import ANALYSIS_SCHEMA, PROMPT_LINTER_SYSTEM

MODEL = "openrouter/free"


def review_prompt(provider: LLMProvider, prompt: str, *, model: str = MODEL) -> dict[str, Any]:
    """Send one request to a model and validate the structured review locally."""
    if not prompt.strip() or len(prompt) > 2000:
        raise ValueError("Enter a request of at most 2000 characters")
    spec = StructuredOutputSpec("prompt_linter_analysis", ANALYSIS_SCHEMA)
    response = provider.generate(
        LLMRequest(
            model,
            (
                Message("system", PROMPT_LINTER_SYSTEM),
                Message(
                    "user",
                    "Developer prompt:\n\n"
                    + prompt.strip()
                    + "\n\nReturn only valid JSON matching this schema:\n"
                    + json.dumps(ANALYSIS_SCHEMA),
                ),
            ),
            max_output_tokens=2000,
            temperature=0.1,
            response_format=spec if provider.capabilities.structured_output else None,
        )
    )
    text = (
        json.dumps(response.parsed_output) if response.parsed_output is not None else response.text
    )
    return parse_structured_output(text, spec, provider=provider.name)


def main(argv: Sequence[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Review one developer request with PromptForge.")
    parser.add_argument("--prompt", required=True, help="The developer request to improve.")
    args = parser.parse_args(argv)
    env = {**read_dotenv(), **os.environ}
    with OpenRouterProvider(api_key=env.get("OPENROUTER_API_KEY")) as provider:
        result = review_prompt(provider, args.prompt)
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()

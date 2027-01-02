"""Create a narrated lesson script and scene prompts from one question.

Run: python -m case_studies.whybuddy.lesson_workflow --question "Why do bees make honey?"
Set OPENROUTER_API_KEY in the environment or .env. One live model call is made.
"""

from __future__ import annotations

import argparse
import json
import os
from collections.abc import Sequence
from dataclasses import asdict

from applied_ai.core import LLMProvider
from applied_ai.providers.factory import read_dotenv
from applied_ai.providers.openrouter_provider import OpenRouterProvider
from case_studies.whybuddy.run import Lesson, generate_lesson

MODEL = "openrouter/free"


def create_lesson(provider: LLMProvider, question: str, *, model: str = MODEL) -> Lesson:
    """Generate and validate narration and 3–7 visual scene prompts."""
    if not question.strip() or len(question) > 500:
        raise ValueError("Enter a question of at most 500 characters")
    return generate_lesson(provider, model, question.strip())


def main(argv: Sequence[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Create a WhyBuddy lesson script and storyboard.")
    parser.add_argument("--question", required=True, help="The learner's question.")
    args = parser.parse_args(argv)
    env = {**read_dotenv(), **os.environ}
    with OpenRouterProvider(api_key=env.get("OPENROUTER_API_KEY")) as provider:
        lesson = create_lesson(provider, args.question)
    print(json.dumps(asdict(lesson), indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()

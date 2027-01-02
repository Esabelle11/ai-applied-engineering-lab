"""Bounded steps for the interactive case study demonstrations."""

from __future__ import annotations

import json
from typing import Any

WORKFLOWS = {
    "autonomous_debate": ("Moderator", "Speaker for", "Speaker against", "Moderator summary"),
    "citizen_assist": ("Identify the issue", "Check for missing details", "Suggest a route"),
    "prompt_forge": ("Clarify requirements", "Draft prompt", "Review prompt"),
    "prompt_forge_single": ("Review prompt",),
    "whybuddy": ("Outline lesson", "Write slide scripts", "Suggest image prompts"),
    "math_agent": ("Request calculation", "Submit answer"),
}


def prepare_step(value: str) -> tuple[str, str, str, list[str]]:
    """Validate a learner-controlled case, its step, and previous output."""
    try:
        payload: Any = json.loads(value)
        case = payload["case"]
        step = payload["step"]
        prompt = payload["input"]
        previous = payload.get("previous", [])
        if (
            case not in WORKFLOWS
            or type(step) is not int
            or not 0 <= step < len(WORKFLOWS[case])
            or not isinstance(prompt, str)
            or not prompt.strip()
            or len(prompt) > 1000
            or not isinstance(previous, list)
            or len(previous) > 4
            or any(not isinstance(item, str) or len(item) > 600 for item in previous)
        ):
            raise ValueError
    except (ValueError, TypeError, KeyError, json.JSONDecodeError):
        raise ValueError("Invalid case study step or input") from None
    return case, WORKFLOWS[case][step], prompt.strip(), previous


def review_prompt_offline(prompt: str, step: str, previous: list[str]) -> str:
    """Demonstrate a deterministic prompt review without claiming a model ran."""
    areas = {
        "audience": ("user", "audience", "customer"),
        "output format": ("format", "json", "markdown", "table"),
        "constraints": ("constraint", "limit", "must", "avoid"),
    }
    missing = [name for name, terms in areas.items() if not any(t in prompt.lower() for t in terms)]
    if step == "Clarify requirements":
        if not missing:
            return "The request mentions an audience, output format and constraints. Verify their details."
        return "Questions to resolve: " + "; ".join(f"What is the {name}?" for name in missing)
    if step == "Draft prompt":
        if not previous:
            raise ValueError("Complete the clarification step first")
        return f"Task: {prompt}\n\nOpen questions: {previous[-1]}"
    if step == "Review prompt":
        if previous:
            draft = previous[-1]
            return f"Draft reviewed:\n{draft}\n\nCheck that the open questions are answered before implementation."
        return review_prompt_offline(prompt, "Clarify requirements", [])
    raise ValueError("Unknown PromptForge step")


def promptforge_agent_instruction(prompt: str, step: str, previous: list[str]) -> str:
    """Build one bounded agent handoff from the original request and earlier outputs."""
    roles = {
        "Clarify requirements": (
            0,
            "Clarifier",
            "Identify missing decisions and state questions without inventing answers.",
        ),
        "Draft prompt": (
            1,
            "Drafter",
            "Write a practical prompt using the original request and the previous clarification. Preserve unresolved questions.",
        ),
        "Review prompt": (
            2,
            "Reviewer",
            "Review the preceding draft against the original request. Identify omissions and propose precise corrections.",
        ),
    }
    if step not in roles or len(previous) != roles[step][0]:
        raise ValueError("Complete earlier PromptForge steps first")
    _, role, task = roles[step]
    return (
        f"You are the {role} agent in a prompt engineering workflow. {task} "
        f"Original request: {prompt}. Previous agent outputs: {json.dumps(previous)}. "
        "Keep the response under 120 words. Identify uncertainty. Do not claim external actions occurred."
    )

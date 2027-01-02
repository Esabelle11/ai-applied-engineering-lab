"""Solve one math question with a bounded model → calculator → model loop.

Run: python -m case_studies.loop_tool_agent.one_question --question 1
Set OPENROUTER_API_KEY in the environment or .env. This browser-friendly
variant evaluates arithmetic expressions, not arbitrary Python code.
"""

from __future__ import annotations

import argparse
import ast
import json
import operator
import os
import re
from collections.abc import Sequence
from typing import Any

from applied_ai.core import LLMProvider, LLMRequest, Message
from applied_ai.providers.factory import read_dotenv
from applied_ai.providers.openrouter_provider import OpenRouterProvider
from case_studies.loop_tool_agent.data import load_questions

MODEL = "openrouter/free"
MAX_TURNS = 4
OPERATIONS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.Mod: operator.mod,
}


def calculate(expression: str) -> int | float:
    """Evaluate only basic arithmetic; never execute model-generated Python."""
    if not expression or len(expression) > 200:
        raise ValueError("Expression must contain at most 200 characters")
    try:
        tree = ast.parse(expression, mode="eval")
    except SyntaxError:
        raise ValueError("Invalid arithmetic expression") from None
    if sum(1 for _ in ast.walk(tree)) > 60:
        raise ValueError("Expression is too complex")

    def evaluate(node: ast.AST) -> int | float:
        if isinstance(node, ast.Constant) and type(node.value) in (int, float):
            value = node.value
        elif isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.UAdd, ast.USub)):
            operand = evaluate(node.operand)
            value = operand if isinstance(node.op, ast.UAdd) else -operand
        elif isinstance(node, ast.BinOp) and type(node.op) in OPERATIONS:
            try:
                value = OPERATIONS[type(node.op)](evaluate(node.left), evaluate(node.right))
            except ZeroDivisionError:
                raise ValueError("Division by zero") from None
        else:
            raise ValueError("Use only numbers, parentheses, +, -, *, / and %")
        if abs(value) > 10**12:
            raise ValueError("Result exceeds the calculator limit")
        return value

    return evaluate(tree.body)


def run_question(
    provider: LLMProvider, problem: str, *, model: str = MODEL, expected: str | None = None
) -> dict[str, Any]:
    """Run one solution attempt and return the actual model/tool event log."""
    if not problem.strip() or len(problem) > 1000:
        raise ValueError("Enter a question of at most 1000 characters")
    instruction = (
        "Solve the math problem. Use the calculator at least once before answering. "
        "The calculator accepts only numeric arithmetic with parentheses and + - * / %. "
        "Respond with exactly one JSON object: either "
        '{"action":"calculate","expression":"2+2"} or '
        '{"action":"answer","answer":"4"}. '
        "Do not request Python, variables, functions, or unsupported operations. "
        "If the calculator is insufficient, use the final answer action to say you cannot solve it."
    )
    messages = [Message("system", instruction), Message("user", problem.strip())]
    events: list[dict[str, Any]] = []
    answer: str | None = None
    tool_calls = 0
    for turn in range(1, MAX_TURNS + 1):
        response = provider.generate(
            LLMRequest(model, tuple(messages), max_output_tokens=300, temperature=0)
        )
        try:
            raw = response.text.strip()
            fenced = re.fullmatch(r"```(?:json)?\s*(.*?)\s*```", raw, flags=re.DOTALL)
            action = json.loads(fenced.group(1) if fenced else raw)
            if not isinstance(action, dict):
                raise ValueError
        except (ValueError, json.JSONDecodeError):
            events.append(
                {"turn": turn, "event": "invalid_action", "detail": "Model returned invalid JSON."}
            )
            messages.append(Message("user", "Return only a valid JSON action object."))
            continue
        messages.append(Message("assistant", response.text))
        if action.get("action") == "answer" and isinstance(action.get("answer"), (str, int)):
            proposed = str(action["answer"]).strip()
            if not proposed:
                events.append({"turn": turn, "event": "invalid_action", "detail": "Empty answer."})
                messages.append(Message("user", "Provide a non-empty answer."))
                continue
            answer = proposed
            events.append({"turn": turn, "event": "final_answer", "detail": answer})
            break
        if action.get("action") == "calculate" and isinstance(action.get("expression"), str):
            expression = action["expression"]
            try:
                value = calculate(expression)
                tool_calls += 1
                events.append(
                    {"turn": turn, "event": "calculator", "expression": expression, "result": value}
                )
                messages.append(
                    Message("user", f"Calculator result: {value}. Continue with a JSON action.")
                )
            except (ValueError, OverflowError) as exc:
                events.append({"turn": turn, "event": "calculator_error", "detail": str(exc)})
                messages.append(
                    Message(
                        "user",
                        f"Calculator error: {exc}. Try a supported expression or explain that you cannot solve it.",
                    )
                )
            continue
        events.append({"turn": turn, "event": "invalid_action", "detail": "Unsupported action."})
        messages.append(Message("user", "Return a calculate or answer JSON action."))
    return {
        "problem": problem.strip(),
        "events": events,
        "answer": answer,
        "tool_calls": tool_calls,
        "verification": "calculator_used" if tool_calls else "not_used",
        "termination": "answer" if answer is not None else "turn_limit",
        "expected": expected,
        "matches_expected": answer == expected
        if answer is not None and expected is not None
        else None,
    }


def main(argv: Sequence[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        description="Run one dataset question with a bounded calculator."
    )
    parser.add_argument("--question", type=int, default=1, help="Dataset question number (1–50).")
    args = parser.parse_args(argv)
    question = next((item for item in load_questions() if item.index == args.question), None)
    if question is None:
        parser.error("Question number is not in the dataset")
    env = {**read_dotenv(), **os.environ}
    with OpenRouterProvider(api_key=env.get("OPENROUTER_API_KEY")) as provider:
        result = run_question(provider, question.problem, expected=question.expected)
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()

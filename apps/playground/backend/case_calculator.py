"""Bounded arithmetic for the case-study math experience."""

from __future__ import annotations

import ast
import operator

OPERATIONS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.Mod: operator.mod,
}


def calculate(expression: str) -> tuple[float | int, list[str]]:
    """Evaluate arithmetic and return the operations in execution order."""
    if not expression or len(expression) > 200:
        raise ValueError("Enter an arithmetic expression of at most 200 characters")
    try:
        tree = ast.parse(expression, mode="eval")
    except SyntaxError:
        raise ValueError("Enter an arithmetic expression, such as 17 * 23 + 9") from None
    if sum(1 for _ in ast.walk(tree)) > 60:
        raise ValueError("The expression is too complex")
    steps: list[str] = []

    def evaluate(node: ast.AST) -> float | int:
        if isinstance(node, ast.Constant) and type(node.value) in (int, float):
            result = node.value
        elif isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.UAdd, ast.USub)):
            value = evaluate(node.operand)
            result = value if isinstance(node.op, ast.UAdd) else -value
        elif isinstance(node, ast.BinOp) and type(node.op) in OPERATIONS:
            left = evaluate(node.left)
            right = evaluate(node.right)
            try:
                result = OPERATIONS[type(node.op)](left, right)
            except ZeroDivisionError:
                raise ValueError("Division by zero is not supported") from None
            steps.append(f"{ast.unparse(node)} = {result}")
        else:
            raise ValueError("Supported operations are +, -, *, /, %, and parentheses")
        if abs(result) > 10**12:
            raise ValueError("The result exceeds the calculator limit")
        return result

    result = evaluate(tree.body)
    return result, steps

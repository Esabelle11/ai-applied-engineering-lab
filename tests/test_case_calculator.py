"""Tests for the case-study calculator's supported input boundary."""

import pytest

from apps.playground.backend.case_calculator import calculate


def test_calculator_records_nested_steps() -> None:
    result, steps = calculate("17 * 23 + 9")
    assert result == 400
    assert steps == ["17 * 23 = 391", "17 * 23 + 9 = 400"]


@pytest.mark.parametrize("expression", ["2 ** 100", "__import__('os')", "1 / 0", "1e999"])
def test_calculator_rejects_unsupported_inputs(expression: str) -> None:
    with pytest.raises(ValueError):
        calculate(expression)

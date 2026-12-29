# Reasoning Budget Control

## What it does

Check whether a count of used steps fits within a supplied budget.

## How to interpret the example

The sample checks that three units of work are within a limit of five. It does not measure a model's internal reasoning.

## Observed offline example

With the example’s fixed inputs, the offline run produces the following output:

```text
True
```

## Run offline

```bash
uv run --offline --locked python engineering_patterns/08_reasoning_and_execution/reasoning_budget_control/run.py
```

## Example and notes

Generated code is never executed in the application process; use the isolated sandbox boundary for execution workloads.

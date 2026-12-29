# Iterative Reasoning

## What it does

Repeat a state update until a stop condition or step limit is reached.

## How to interpret the example

The counter increments until it reaches three, within a five-step budget. The output includes the final value and number of steps.

## Observed offline example

With the example’s fixed inputs, the offline run produces the following output:

```text
(3, 3)
```

## Run offline

```bash
uv run --offline --locked python engineering_patterns/08_reasoning_and_execution/iterative_reasoning/run.py
```

## Example and notes

Generated code is never executed in the application process; use the isolated sandbox boundary for execution workloads.

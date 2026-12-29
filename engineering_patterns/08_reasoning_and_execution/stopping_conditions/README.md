# Stopping Conditions

## What it does

Stop an iterative process when its step budget is exhausted or a condition is met.

## How to interpret the example

The increment loop reaches its maximum of two steps before its target of five. The result reports the steps taken.

## Observed offline example

With the example’s fixed inputs, the offline run produces the following output:

```text
2
```

## Run offline

```bash
uv run --offline --locked python engineering_patterns/08_reasoning_and_execution/stopping_conditions/run.py
```

## Example and notes

Generated code is never executed in the application process; use the isolated sandbox boundary for execution workloads.

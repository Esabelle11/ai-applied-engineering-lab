# Execution Failure Recovery

## What it does

Run an explicit fallback when a local operation raises an error.

## How to interpret the example

A local function raises a simulated error and an explicit fallback returns fallback. It does not retry an external action.

## Observed offline example

With the example’s fixed inputs, the offline run produces the following output:

```text
fallback
```

## Run offline

```bash
uv run --offline --locked python engineering_patterns/08_reasoning_and_execution/execution_failure_recovery/run.py
```

## Example and notes

Generated code is never executed in the application process; use the isolated sandbox boundary for execution workloads.

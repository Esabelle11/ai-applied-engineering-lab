# Execution Feedback

## What it does

Check an answer against a list of required terms.

## How to interpret the example

The sample answer contains source but lacks number, so the critique reports number as missing. This is a keyword check, not semantic verification.

## Observed offline example

With the example’s fixed inputs, the offline run produces the following output:

```text
('number',)
```

## Run offline

```bash
uv run --offline --locked python engineering_patterns/08_reasoning_and_execution/execution_feedback/run.py
```

## Example and notes

Generated code is never executed in the application process; use the isolated sandbox boundary for execution workloads.

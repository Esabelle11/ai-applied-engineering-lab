# Mathematical Verification

## What it does

Check a fixed arithmetic expression against an expected value.

## How to interpret the example

The fixed arithmetic expression 6 * 7 is checked against 42. The example is a narrow deterministic calculation.

## Observed offline example

With the example’s fixed inputs, the offline run produces the following output:

```text
True
```

## Run offline

```bash
uv run --offline --locked python engineering_patterns/08_reasoning_and_execution/mathematical_verification/run.py
```

## Example and notes

Generated code is never executed in the application process; use the isolated sandbox boundary for execution workloads.

# Independent Verification

## What it does

Apply multiple caller-supplied checks to a candidate answer.

## How to interpret the example

Two fixed predicates check that the answer is numeric and equals 42. The result reflects only those supplied checks.

## Observed offline example

With the example’s fixed inputs, the offline run produces the following output:

```text
True
```

## Run offline

```bash
uv run --offline --locked python engineering_patterns/08_reasoning_and_execution/independent_verification/run.py
```

## Example and notes

Generated code is never executed in the application process; use the isolated sandbox boundary for execution workloads.

# Self Correction

## What it does

Apply a fixed correction when an explicit critique finds a missing marker.

## How to interpret the example

The sample answer lacks the required source marker, so the fixed correction appends one. The marker does not establish that a real source supports the answer.

## Observed offline example

With the example’s fixed inputs, the offline run produces the following output:

```text
Answer [source]
```

## Run offline

```bash
uv run --offline --locked python engineering_patterns/08_reasoning_and_execution/self_correction/run.py
```

## Example and notes

Generated code is never executed in the application process; use the isolated sandbox boundary for execution workloads.

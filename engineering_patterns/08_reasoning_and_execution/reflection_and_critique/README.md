# Reflection And Critique

## What it does

Identify required terms missing from an answer.

## How to interpret the example

A keyword critique finds that citation is missing while concise is present. It is a simple explicit check rather than a model critique.

## Observed offline example

With the example’s fixed inputs, the offline run produces the following output:

```text
('citation',)
```

## Run offline

```bash
uv run --offline --locked python engineering_patterns/08_reasoning_and_execution/reflection_and_critique/run.py
```

## Example and notes

Generated code is never executed in the application process; use the isolated sandbox boundary for execution workloads.

# Tool Augmented Reasoning

## What it does

Call a named tool from an explicitly supplied local registry.

## How to interpret the example

A named local lookup tool returns a fixed-format definition for RAG. No external search or model call occurs.

## Observed offline example

With the example’s fixed inputs, the offline run produces the following output:

```text
definition for RAG
```

## Run offline

```bash
uv run --offline --locked python engineering_patterns/08_reasoning_and_execution/tool_augmented_reasoning/run.py
```

## Example and notes

Generated code is never executed in the application process; use the isolated sandbox boundary for execution workloads.

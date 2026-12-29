# Prompt Compression

## What it does

Shorten a prompt to a fixed word limit.

## How to interpret the example

The helper keeps the first three words of the instruction. This demonstrates truncation, which can also remove essential requirements.

## Observed offline example

With the example’s fixed inputs, the offline run produces the following output:

```text
Explain retrieval augmented
```

## Run offline

```bash
uv run --offline --locked python engineering_patterns/07_optimization/prompt_compression/run.py
```

## Example and notes

Production decisions require measured model quality, latency, cost, and workload data.

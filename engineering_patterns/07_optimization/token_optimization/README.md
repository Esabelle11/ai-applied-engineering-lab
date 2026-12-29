# Token Optimization

## What it does

Estimate the token count of a text using a local heuristic.

## How to interpret the example

A local heuristic estimates the token count for a short sentence. Its result is not an exact provider tokenizer count.

## Observed offline example

With the example’s fixed inputs, the offline run produces the following output:

```text
5
```

## Run offline

```bash
uv run --offline --locked python engineering_patterns/07_optimization/token_optimization/run.py
```

## Example and notes

Production decisions require measured model quality, latency, cost, and workload data.

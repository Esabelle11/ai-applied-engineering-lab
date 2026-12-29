# Semantic Caching

## What it does

Store and retrieve a cached response through a similarity-based interface.

## How to interpret the example

The example stores and retrieves the same phrase at threshold one. It does not demonstrate a semantically similar but different query.

## Observed offline example

With the example’s fixed inputs, the offline run produces the following output:

```text
RAG retrieves context
```

## Run offline

```bash
uv run --offline --locked python engineering_patterns/07_optimization/semantic_caching/run.py
```

## Example and notes

Production decisions require measured model quality, latency, cost, and workload data.

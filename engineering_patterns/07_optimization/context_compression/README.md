# Context Compression

## What it does

Shorten a context string to a fixed word limit.

## How to interpret the example

The helper keeps the first four words of the sample context. Simple truncation can discard important information.

## Observed offline example

With the example’s fixed inputs, the offline run produces the following output:

```text
Older conversation context contains
```

## Run offline

```bash
uv run --offline --locked python engineering_patterns/07_optimization/context_compression/run.py
```

## Example and notes

Production decisions require measured model quality, latency, cost, and workload data.

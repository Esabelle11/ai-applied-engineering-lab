# Concurrency Control

## What it does

Bound how many asynchronous operations can run concurrently.

## How to interpret the example

Two asynchronous operations double their inputs with maximum concurrency one; the output preserves input order. It is not a throughput benchmark.

## Observed offline example

With the example’s fixed inputs, the offline run produces the following output:

```text
[2, 4]
```

## Run offline

```bash
uv run --offline --locked python engineering_patterns/07_optimization/concurrency_control/run.py
```

## Example and notes

Production decisions require measured model quality, latency, cost, and workload data.

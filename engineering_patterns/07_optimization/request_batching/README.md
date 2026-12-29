# Request Batching

## What it does

Split a sequence into bounded groups.

## How to interpret the example

Five numbers are grouped into batches of two, two and one. This only groups items; it does not send a provider batch request.

## Observed offline example

With the example’s fixed inputs, the offline run produces the following output:

```text
((1, 2), (3, 4), (5,))
```

## Run offline

```bash
uv run --offline --locked python engineering_patterns/07_optimization/request_batching/run.py
```

## Example and notes

Production decisions require measured model quality, latency, cost, and workload data.

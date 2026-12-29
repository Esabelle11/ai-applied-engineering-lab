# Latency Optimization

## What it does

Select the lowest-latency option that meets a supplied quality threshold.

## How to interpret the example

Both candidates pass the quality threshold and the lower declared latency wins. These latency values are not measured by the example.

## Observed offline example

With the example’s fixed inputs, the offline run produces the following output:

```text
fast
```

## Run offline

```bash
uv run --offline --locked python engineering_patterns/07_optimization/latency_optimization/run.py
```

## Example and notes

Production decisions require measured model quality, latency, cost, and workload data.

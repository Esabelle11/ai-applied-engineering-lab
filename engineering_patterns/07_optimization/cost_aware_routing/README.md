# Cost Aware Routing

## What it does

Select the least expensive option that meets a supplied quality threshold.

## How to interpret the example

Both candidates meet the sample quality threshold, so the cheaper declared option is chosen. The quality and cost values are supplied fixtures.

## Observed offline example

With the example’s fixed inputs, the offline run produces the following output:

```text
cheap
```

## Run offline

```bash
uv run --offline --locked python engineering_patterns/07_optimization/cost_aware_routing/run.py
```

## Example and notes

Production decisions require measured model quality, latency, cost, and workload data.

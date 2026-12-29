# Quality Cost Tradeoffs

## What it does

Identify options that are not dominated on both quality and cost.

## How to interpret the example

The sample frontier retains cheap and better while removing bad, which has worse quality and cost than another option. The scores are illustrative inputs.

## Observed offline example

With the example’s fixed inputs, the offline run produces the following output:

```text
['cheap', 'better']
```

## Run offline

```bash
uv run --offline --locked python engineering_patterns/07_optimization/quality_cost_tradeoffs/run.py
```

## Example and notes

Production decisions require measured model quality, latency, cost, and workload data.

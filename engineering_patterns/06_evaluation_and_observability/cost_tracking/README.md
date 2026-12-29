# Cost Tracking

## What it does

Calculate an illustrative request cost from token counts and caller-supplied rates.

## How to interpret the example

Three input tokens at 0.01 and two output tokens at 0.02 produce an illustrative total of 0.07. The rates are sample numbers, not provider prices.

## Observed offline example

With the example’s fixed inputs, the offline run produces the following output:

```text
0.07
```

## Run offline

```bash
uv run --offline --locked python engineering_patterns/06_evaluation_and_observability/cost_tracking/run.py
```

## Example and notes

Use representative datasets and controlled conditions before drawing production-quality conclusions.

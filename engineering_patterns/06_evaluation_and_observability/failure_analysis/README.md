# Failure Analysis

## What it does

Count recorded failures by category to see which types appear in a sample.

## How to interpret the example

The sample events contain two timeouts and one rate limit; the result counts each category. It does not diagnose their root causes.

## Observed offline example

With the example’s fixed inputs, the offline run produces the following output:

```text
{'timeout': 2, 'rate_limit': 1}
```

## Run offline

```bash
uv run --offline --locked python engineering_patterns/06_evaluation_and_observability/failure_analysis/run.py
```

## Example and notes

Use representative datasets and controlled conditions before drawing production-quality conclusions.

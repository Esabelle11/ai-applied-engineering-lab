# Error Classification

## What it does

Classifies normalized exceptions into explicit categories and retryability decisions.

## How to interpret the example

A simulated rate-limit exception is classified as rate_limit and retryable; invalid requests and other categories need separate decisions.

## Observed offline example

With the example’s fixed inputs, the offline run produces the following output:

```text
ErrorClassification(category='rate_limit', retryable=True)
```

## Run offline

```bash
uv run --offline --locked python engineering_patterns/05_reliability_engineering/error_classification/run.py
```

## Example and notes

The example is deterministic and local. Production use needs durable coordination, metrics, and policies appropriate to its external side effects.

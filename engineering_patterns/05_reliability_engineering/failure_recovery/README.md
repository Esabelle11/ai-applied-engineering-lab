# Failure Recovery

## What it does

Uses the shared reliable-provider wrapper to retry a bounded transient provider failure.

## How to interpret the example

A mock provider fails once with a retryable error and returns recovered on the second attempt. No network request is made.

## Observed offline example

With the example’s fixed inputs, the offline run produces the following output:

```text
recovered
```

## Run offline

```bash
uv run --offline --locked python engineering_patterns/05_reliability_engineering/failure_recovery/run.py
```

## Example and notes

The example is deterministic and local. Production use needs durable coordination, metrics, and policies appropriate to its external side effects.

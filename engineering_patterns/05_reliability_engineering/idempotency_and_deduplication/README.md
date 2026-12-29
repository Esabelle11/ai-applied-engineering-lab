# Idempotency And Deduplication

## What it does

Caches successful work under a caller-owned key to prevent duplicate in-process side effects.

## How to interpret the example

Calling the same operation twice with one key returns the cached result and executes the local action once. The guard is neither durable nor distributed.

## Observed offline example

With the example’s fixed inputs, the offline run produces the following output:

```text
created 1
```

## Run offline

```bash
uv run --offline --locked python engineering_patterns/05_reliability_engineering/idempotency_and_deduplication/run.py
```

## Example and notes

The example is deterministic and local. Production use needs durable coordination, metrics, and policies appropriate to its external side effects.

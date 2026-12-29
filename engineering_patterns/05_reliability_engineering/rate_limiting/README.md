# Rate Limiting

## What it does

Applies a process-local token bucket before a request is admitted.

## How to interpret the example

A local token bucket admits one request from its initial burst. This example does not show a delayed request or distributed coordination.

## Observed offline example

With the example’s fixed inputs, the offline run produces the following output:

```text
request admitted
```

## Run offline

```bash
uv run --offline --locked python engineering_patterns/05_reliability_engineering/rate_limiting/run.py
```

## Example and notes

The example is deterministic and local. Production use needs durable coordination, metrics, and policies appropriate to its external side effects.

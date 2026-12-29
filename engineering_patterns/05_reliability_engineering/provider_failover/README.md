# Provider Failover

## What it does

Moves from a uniquely named failed provider to an explicitly configured fallback provider.

## How to interpret the example

A named primary mock reports an outage and the wrapper uses a separately named fallback mock. Both responses are local fixtures.

## Observed offline example

With the example’s fixed inputs, the offline run produces the following output:

```text
fallback answer
```

## Run offline

```bash
uv run --offline --locked python engineering_patterns/05_reliability_engineering/provider_failover/run.py
```

## Example and notes

The example is deterministic and local. Production use needs durable coordination, metrics, and policies appropriate to its external side effects.

# Timeout Handling

## What it does

Passes a total request deadline through the existing reliable-provider wrapper.

## How to interpret the example

A mock provider returns within the wrapper's one-second deadline. The example does not demonstrate interrupting a blocking provider.

## Observed offline example

With the example’s fixed inputs, the offline run produces the following output:

```text
within deadline
```

## Run offline

```bash
uv run --offline --locked python engineering_patterns/05_reliability_engineering/timeout_handling/run.py
```

## Example and notes

The example is deterministic and local. Production use needs durable coordination, metrics, and policies appropriate to its external side effects.

# Graceful Degradation

## What it does

Uses an explicitly supplied fallback only for caller-selected recoverable exceptions.

## How to interpret the example

A simulated connection error triggers the explicitly supplied cached-summary fallback. Other exception types are not automatically caught.

## Observed offline example

With the example’s fixed inputs, the offline run produces the following output:

```text
cached summary
```

## Run offline

```bash
uv run --offline --locked python engineering_patterns/05_reliability_engineering/graceful_degradation/run.py
```

## Example and notes

The example is deterministic and local. Production use needs durable coordination, metrics, and policies appropriate to its external side effects.

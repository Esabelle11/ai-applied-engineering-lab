# Jitter Strategies

## What it does

Calculates bounded full jitter from an explicit deterministic random fraction.

## How to interpret the example

A maximum delay of four seconds multiplied by a fixed fraction of 0.25 yields one second. A real deployment must choose its own randomness and retry policy.

## Observed offline example

With the example’s fixed inputs, the offline run produces the following output:

```text
1.0
```

## Run offline

```bash
uv run --offline --locked python engineering_patterns/05_reliability_engineering/jitter_strategies/run.py
```

## Example and notes

The example is deterministic and local. Production use needs durable coordination, metrics, and policies appropriate to its external side effects.

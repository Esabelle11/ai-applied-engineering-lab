# Circuit Breakers

## What it does

Tracks transient failures and opens a circuit to reject calls during a configured recovery window.

## How to interpret the example

One simulated failure reaches the configured threshold and opens the circuit. The example does not wait for or demonstrate the half-open recovery probe.

## Observed offline example

With the example’s fixed inputs, the offline run produces the following output:

```text
open
```

## Run offline

```bash
uv run --offline --locked python engineering_patterns/05_reliability_engineering/circuit_breakers/run.py
```

## Example and notes

The example is deterministic and local. Production use needs durable coordination, metrics, and policies appropriate to its external side effects.

# Request Queuing

## What it does

Provides a bounded in-memory FIFO queue that the caller drains explicitly.

## How to interpret the example

A bounded in-memory FIFO queue processes two items, then a later item, through an uppercase handler. It does not persist work across restarts.

## Observed offline example

With the example’s fixed inputs, the offline run produces the following output:

```text
['FIRST', 'SECOND']
['FORTH']
```

## Run offline

```bash
uv run --offline --locked python engineering_patterns/05_reliability_engineering/request_queuing/run.py
```

## Example and notes

The example is deterministic and local. Production use needs durable coordination, metrics, and policies appropriate to its external side effects.

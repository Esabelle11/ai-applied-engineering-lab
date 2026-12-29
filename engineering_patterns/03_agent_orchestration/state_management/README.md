# State management

## What it does

Demonstrates that orchestration transitions produce a new state snapshot without mutating the prior state.

## How to interpret the example

A transition creates a new snapshot with status ready while the original state remains unchanged. The example is local and does not persist state.

## Observed offline example

With the example’s fixed inputs, the offline run produces the following output:

```text
initial={'task': 'answer'}; next={'task': 'answer', 'status': 'ready'}
```

## Run offline

```bash
uv run --offline --locked python engineering_patterns/03_agent_orchestration/state_management/run.py
```

## Example and notes

This is a deterministic, offline implementation. Production workflows should add durable storage, idempotency, authorization, and observability around any external side effects.

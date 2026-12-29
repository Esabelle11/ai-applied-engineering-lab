# Manual agent loop

## What it does

Runs a caller-controlled decision loop with a fixed step budget and an explicit completed result.

## How to interpret the example

A bounded decision loop increments a counter until it reaches three, then stops. Its action history makes the steps visible.

## Observed offline example

With the example’s fixed inputs, the offline run produces the following output:

```text
result:  LoopResult(state=mappingproxy({'count': 3, 'answer': 3}), actions=('increment', 'increment', 'increment', 'finish'), completed=True)
3
```

## Run offline

```bash
uv run --offline --locked python engineering_patterns/03_agent_orchestration/manual_agent_loop/run.py
```

## Example and notes

This is a deterministic, offline implementation. Production workflows should add durable storage, idempotency, authorization, and observability around any external side effects.

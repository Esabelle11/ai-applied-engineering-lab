# Tool orchestration

## What it does

Uses an explicitly registered tool boundary; unregistered tools cannot be invoked.

## How to interpret the example

An explicitly registered calculator tool handles a bounded local request and returns 4. No arbitrary code is evaluated.

## Observed offline example

With the example’s fixed inputs, the offline run produces the following output:

```text
4
```

## Run offline

```bash
uv run --offline --locked python engineering_patterns/03_agent_orchestration/tool_orchestration/run.py
```

## Example and notes

This is a deterministic, offline implementation. Production workflows should add durable storage, idempotency, authorization, and observability around any external side effects.

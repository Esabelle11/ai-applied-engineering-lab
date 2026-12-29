# Single agent

## What it does

Runs one named agent against an immutable input-state snapshot and returns a fresh state with its updates.

## How to interpret the example

One agent receives a question and returns a fixed-format research result. It demonstrates the state boundary, not external research.

## Observed offline example

With the example’s fixed inputs, the offline run produces the following output:

```text
Research result for: What is RAG?
```

## Run offline

```bash
uv run --offline --locked python engineering_patterns/03_agent_orchestration/single_agent/run.py
```

## Example and notes

This is a deterministic, offline implementation. Production workflows should add durable storage, idempotency, authorization, and observability around any external side effects.

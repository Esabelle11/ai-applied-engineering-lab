# Conditional routing

## What it does

Selects exactly one branch from explicit state predicates, failing closed for zero or multiple matches.

## How to interpret the example

A deterministic predicate selects the urgent queue for the sample ticket. It demonstrates a branch decision without sending a ticket externally.

## Observed offline example

With the example’s fixed inputs, the offline run produces the following output:

```text
urgent_queue
```

## Run offline

```bash
uv run --offline --locked python engineering_patterns/03_agent_orchestration/conditional_routing/run.py
```

## Example and notes

This is a deterministic, offline implementation. Production workflows should add durable storage, idempotency, authorization, and observability around any external side effects.

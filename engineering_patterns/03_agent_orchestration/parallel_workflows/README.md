# Parallel workflows

## What it does

Runs independent agents with bounded concurrency and merges only non-conflicting outputs.

## How to interpret the example

Independent facts and risk branches run concurrently and merge their non-conflicting updates. Conflicting state requires an explicit policy.

## Observed offline example

With the example’s fixed inputs, the offline run produces the following output:

```text
{'question': 'Should we cache this response?', 'facts': 'facts for Should we cache this response?', 'risks': 'risks for Should we cache this response?'}
```

## Run offline

```bash
uv run --offline --locked python engineering_patterns/03_agent_orchestration/parallel_workflows/run.py
```

## Example and notes

This is a deterministic, offline implementation. Production workflows should add durable storage, idempotency, authorization, and observability around any external side effects.

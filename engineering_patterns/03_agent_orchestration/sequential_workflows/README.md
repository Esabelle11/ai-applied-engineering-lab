# Sequential workflows

## What it does

Executes dependent agents in declared order, passing each update to the next step.

## How to interpret the example

The second step consumes the first step's output to build a summary. The sample text is locally supplied.

## Observed offline example

With the example’s fixed inputs, the offline run produces the following output:

```text
Summary: RAG retrieves context
```

## Run offline

```bash
uv run --offline --locked python engineering_patterns/03_agent_orchestration/sequential_workflows/run.py
```

## Example and notes

This is a deterministic, offline implementation. Production workflows should add durable storage, idempotency, authorization, and observability around any external side effects.

# Planner executor

## What it does

Separates a declared plan from deterministic execution, preserving the state produced by each plan step.

## How to interpret the example

A declared research plan is executed through deterministic steps before the answer is returned. It is not an open-ended autonomous planner.

## Observed offline example

With the example’s fixed inputs, the offline run produces the following output:

```text
Answer using sources for What is retrieval?
```

## Run offline

```bash
uv run --offline --locked python engineering_patterns/03_agent_orchestration/planner_executor/run.py
```

## Example and notes

This is a deterministic, offline implementation. Production workflows should add durable storage, idempotency, authorization, and observability around any external side effects.

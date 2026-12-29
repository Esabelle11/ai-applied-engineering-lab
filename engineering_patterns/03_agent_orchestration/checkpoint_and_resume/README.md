# Checkpoint and resume

## What it does

Stores an immutable in-memory checkpoint under a caller-provided ID and resumes from a copy.

## How to interpret the example

The example saves a state snapshot in an in-memory store, loads a copy and changes its stage to complete. This store does not survive process restart.

## Observed offline example

With the example’s fixed inputs, the offline run produces the following output:

```text
complete
```

## Run offline

```bash
uv run --offline --locked python engineering_patterns/03_agent_orchestration/checkpoint_and_resume/run.py
```

## Example and notes

This is a deterministic, offline implementation. Production workflows should add durable storage, idempotency, authorization, and observability around any external side effects.

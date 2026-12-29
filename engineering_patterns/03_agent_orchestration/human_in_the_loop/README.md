# Human in the loop

## What it does

Requires a recorded approve/reject decision before a sensitive action can proceed.

## How to interpret the example

The approval gate records a sample approval and the example prints applied. The example does not deploy anything or provide durable human authentication.

## Observed offline example

With the example’s fixed inputs, the offline run produces the following output:

```text
applied
```

## Run offline

```bash
uv run --offline --locked python engineering_patterns/03_agent_orchestration/human_in_the_loop/run.py
```

## Example and notes

This is a deterministic, offline implementation. Production workflows should add durable storage, idempotency, authorization, and observability around any external side effects.

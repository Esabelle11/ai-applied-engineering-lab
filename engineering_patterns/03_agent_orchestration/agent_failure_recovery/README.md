# Agent failure recovery

## What it does

Retries only caller-selected exception types within a bounded attempt budget and records prior error types.

## How to interpret the example

A simulated connection failure is recorded before a second attempt returns the answer. The recovery history is local to the example.

## Observed offline example

With the example’s fixed inputs, the offline run produces the following output:

```text
result:  RecoveryResult(value='recovered answer', attempts=2, errors=('ConnectionError',))
recovered answer after 2 attempts
```

## Run offline

```bash
uv run --offline --locked python engineering_patterns/03_agent_orchestration/agent_failure_recovery/run.py
```

## Example and notes

This is a deterministic, offline implementation. Production workflows should add durable storage, idempotency, authorization, and observability around any external side effects.

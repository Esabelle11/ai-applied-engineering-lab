# Bounded recovery loop graph

## What it does

Use this pattern when output must be validated, retried a small number of
times, then escalated. The conditional edge makes the recovery policy visible
and prevents an unbounded self-correction loop.

## How to interpret the example

The offline replay reports acceptance after two attempts using fixed values. The separate framework path illustrates a bounded conditional loop.

## Observed offline example

With the example’s fixed inputs, the offline run produces the following output:

```text
{
  "attempts": 2,
  "offline": true,
  "outcome": "ACCEPTED",
  "value": "valid"
}
```

## Run locally

```bash
uv run --offline --locked python engineering_patterns/09_langchain_and_langgraph/langgraph/recovery_loop/run.py
uv sync --extra agent-frameworks
uv run --extra agent-frameworks python engineering_patterns/09_langchain_and_langgraph/langgraph/recovery_loop/run.py --framework
```

## Example and notes

Production retries also need timeouts, idempotency, provider-error handling,
and a persistent escalation queue.

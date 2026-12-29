# Agent handoffs

## What it does

Runs a small two-agent handoff: the triage agent creates a transfer containing the question and reason, a dispatcher looks up the destination agent, and the billing specialist receives that transferred state and produces the final response.

## How to interpret the example

Triage passes a billing question and reason to a named specialist, which returns a fixed acknowledgement. No customer communication is sent.

## Observed offline example

With the example’s fixed inputs, the offline run produces the following output:

```text
[handoff] triage -> billing_specialist
[handoff state] {'question': 'Why was I charged twice?', 'reason': 'billing'}
Billing specialist received the case and will investigate: Why was I charged twice?
```

## Run offline

```bash
uv run --offline --locked python engineering_patterns/03_agent_orchestration/agent_handoffs/run.py
```
## Example and notes

Advance: 
## Run locally

```bash
uv run --offline --locked python engineering_patterns/03_agent_orchestration/agent_handoffs/run_advance.py
```

## Example and notes

This is a deterministic, offline implementation. The agent registry and dispatcher are deliberately explicit so the execution effect is visible. Production workflows should add durable storage, idempotency, authorization, and observability around any external side effects.

# Multi-agent

## What it does

Composes a researcher and reviewer through explicit state passing, so ownership and dependencies remain visible.

## How to interpret the example

Research and review agents share an explicit state handoff, with each outcome shown. The example uses local deterministic functions.

## Observed offline example

With the example’s fixed inputs, the offline run produces the following output:

```text
outcomes:  (AgentOutcome(agent='researcher', state=mappingproxy({'question': 'Explain retrieval', 'draft': 'Draft: Explain retrieval'})), AgentOutcome(agent='reviewer', state=mappingproxy({'question': 'Explain retrieval', 'draft': 'Draft: Explain retrieval', 'answer': 'Reviewed Draft: Explain retrieval'})))
Reviewed Draft: Explain retrieval
```

## Run offline

```bash
uv run --offline --locked python engineering_patterns/03_agent_orchestration/multi_agent/run.py
```

## Example and notes

This is a deterministic, offline implementation. Production workflows should add durable storage, idempotency, authorization, and observability around any external side effects.

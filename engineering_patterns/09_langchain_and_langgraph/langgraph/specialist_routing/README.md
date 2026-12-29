# Specialist routing graph

## What it does

Use this when each intake should reach one of a small number of approved
specialist queues. The classification function is deterministic here; replace
it only with a validated classifier and a clear fallback policy.

## How to interpret the example

The offline replay classifies a duplicate-charge message as billing and identifies the billing-review queue. It does not submit a case.

## Observed offline example

With the example’s fixed inputs, the offline run produces the following output:

```text
{
  "message": "I was charged twice.",
  "offline": true,
  "queue": "billing-review",
  "route": "billing"
}
```

## Run locally

```bash
uv run --offline --locked python engineering_patterns/09_langchain_and_langgraph/langgraph/specialist_routing/run.py
uv sync --extra agent-frameworks
uv run --extra agent-frameworks python engineering_patterns/09_langchain_and_langgraph/langgraph/specialist_routing/run.py --framework
```

## Example and notes

The graph sends only a queue recommendation. It performs no external handoff.

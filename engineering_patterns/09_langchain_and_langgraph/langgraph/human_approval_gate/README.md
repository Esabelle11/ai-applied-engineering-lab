# Human approval gate graph

## What it does

Use this when a generated draft must stop at a review boundary before any
consequential action. The graph emits `AWAITING_HUMAN_REVIEW` unless an
application provides a reviewer decision.

## How to interpret the example

The offline replay stops at AWAITING_HUMAN_REVIEW for a sample refund draft. It does not contact a reviewer or execute a refund.

## Observed offline example

With the example’s fixed inputs, the offline run produces the following output:

```text
{
  "draft": "Request a refund for duplicate charge.",
  "offline": true,
  "outcome": "AWAITING_HUMAN_REVIEW"
}
```

## Run locally

```bash
uv run --offline --locked python engineering_patterns/09_langchain_and_langgraph/langgraph/human_approval_gate/run.py
uv sync --extra agent-frameworks
uv run --extra agent-frameworks python engineering_patterns/09_langchain_and_langgraph/langgraph/human_approval_gate/run.py --framework
```

## Example and notes

The approval value is synthetic. A real implementation needs authenticated
reviewers, persistent state, audit logging, and a separate submission boundary.

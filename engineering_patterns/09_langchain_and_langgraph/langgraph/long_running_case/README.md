# Long-running case workflow graph

## What it does

Use this when a case proceeds through intake, research, review, and follow-up,
and state must remain understandable at every stage. The replay shows the state
shape and stage history without requiring a persistent store.

## How to interpret the example

The offline replay lists the intake, research, review and follow-up stages for a sample case. Durable storage is not part of this replay.

## Observed offline example

With the example’s fixed inputs, the offline run produces the following output:

```text
{
  "case_id": "case-104",
  "history": [
    "intake",
    "research",
    "review",
    "follow_up"
  ],
  "offline": true,
  "outcome": "READY_FOR_FOLLOW_UP"
}
```

## Run locally

```bash
uv run --offline --locked python engineering_patterns/09_langchain_and_langgraph/langgraph/long_running_case/run.py
uv sync --extra agent-frameworks
uv run --extra agent-frameworks python engineering_patterns/09_langchain_and_langgraph/langgraph/long_running_case/run.py --framework
```

## Example and notes

Use a LangGraph checkpointer and an application-owned case store before making
the workflow durable. Keep external communication in a reviewed final step.

# Controlled calculator tool loop

## What it does

Use this when a workflow has a fixed, reviewable plan of safe tool calls. The
example runs two calculator calls and summarizes them; it never permits an
unbounded model-directed loop.

## How to interpret the example

The offline replay lists two calculator inputs and a fixed answer with a two-step bound. The optional framework mode must be installed separately.

## Observed offline example

With the example’s fixed inputs, the offline run produces the following output:

```text
{
  "answer": "6 + 7 = 13",
  "max_steps": 2,
  "offline": true,
  "steps": [
    6,
    7
  ]
}
```

## Run locally

```bash
uv run --offline --locked python engineering_patterns/09_langchain_and_langgraph/langchain/controlled_tool_loop/run.py
uv sync --extra agent-frameworks
uv run --extra agent-frameworks python engineering_patterns/09_langchain_and_langgraph/langchain/controlled_tool_loop/run.py --framework
```

## Example and notes

Set maximum iterations, validate arguments, and use idempotency controls before
adapting a tool loop to side-effecting operations.

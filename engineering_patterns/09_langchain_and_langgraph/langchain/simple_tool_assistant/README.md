# Bounded policy tool assistant

## What it does

Use this when an assistant needs one approved lookup before drafting a helpdesk
reply. The tool is local and read-only; a hosted model is deliberately absent.

## How to interpret the example

The offline replay shows a fixed policy lookup result and draft. The optional framework mode defines a local tool separately.

## Observed offline example

With the example’s fixed inputs, the offline run produces the following output:

```text
{
  "draft": "Policy result: refunds are available within 30 days with proof of purchase.",
  "evidence": "Refunds are available within 30 days with proof of purchase.",
  "offline": true,
  "tool": "search_policy"
}
```

## Run locally

```bash
uv run --offline --locked python engineering_patterns/09_langchain_and_langgraph/langchain/simple_tool_assistant/run.py
uv sync --extra agent-frameworks
uv run --extra agent-frameworks python engineering_patterns/09_langchain_and_langgraph/langchain/simple_tool_assistant/run.py --framework
```

## Example and notes

The framework path declares a LangChain `@tool` and composes its output with a
`RunnableLambda`. In production, allowlist tools and validate drafts before
sending them to a customer.

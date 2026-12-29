# Provider-neutral local RAG

## What it does

Use this pattern to retrieve a small approved corpus and preserve evidence IDs
with the answer. It uses LangChain documents and runnables, but no embedding
provider or hosted model.

## How to interpret the example

The offline replay returns a fixed refund-policy answer and its source ID. It does not evaluate a live model or a production retrieval index.

## Observed offline example

With the example’s fixed inputs, the offline run produces the following output:

```text
{
  "answer": "Within 30 days with proof of purchase [refund-policy].",
  "offline": true,
  "question": "When can I request a refund?",
  "sources": [
    "refund-policy"
  ]
}
```

## Run locally

```bash
uv run --offline --locked python engineering_patterns/09_langchain_and_langgraph/langchain/provider_neutral_rag/run.py
uv sync --extra agent-frameworks
uv run --extra agent-frameworks python engineering_patterns/09_langchain_and_langgraph/langchain/provider_neutral_rag/run.py --framework
```

## Example and notes

For production, add a tested retrieval index, citation checks, and access
control before introducing model-generated prose.

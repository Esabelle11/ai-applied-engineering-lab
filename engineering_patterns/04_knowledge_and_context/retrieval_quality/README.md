# Retrieval Quality

## What it does

Calculates labelled precision@k and recall@k for a retrieval result.

## How to interpret the example

One of two retrieved IDs is relevant and one of two relevant IDs is retrieved, producing precision and recall of 0.5 at two.

## Observed offline example

With the example’s fixed inputs, the offline run produces the following output:

```text
RetrievalMetrics(precision_at_k=0.5, recall_at_k=0.5)
```

## Run offline

```bash
uv run --offline --locked python engineering_patterns/04_knowledge_and_context/retrieval_quality/run.py
```

## Example and notes

The implementation is deterministic and dependency-light. Production systems need appropriate tokenizers, semantic embedding models, durable storage, access control, and privacy policies.

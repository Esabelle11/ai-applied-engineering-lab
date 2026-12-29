# Retrieval Reranking

## What it does

Reranks candidates by explicit query-term overlap with stable tie-breaking.

## How to interpret the example

Candidates are sorted by query-term overlap with stable ties. The two equally matching documents are ordered by ID, not by semantic meaning.

## Observed offline example

With the example’s fixed inputs, the offline run produces the following output:

```text
['notsure', 'strong', 'weak']
```

## Run offline

```bash
uv run --offline --locked python engineering_patterns/04_knowledge_and_context/retrieval_reranking/run.py
```

## Example and notes

The implementation is deterministic and dependency-light. Production systems need appropriate tokenizers, semantic embedding models, durable storage, access control, and privacy policies.

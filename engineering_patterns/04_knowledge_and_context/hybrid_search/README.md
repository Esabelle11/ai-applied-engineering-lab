# Hybrid Search

## What it does

Fuses lexical and vector rankings using deterministic reciprocal-rank fusion.

## How to interpret the example

The example merges lexical and deterministic hash-vector rankings for the query retrieval. Its ranking is a local fixture, not a relevance benchmark.

## Observed offline example

With the example’s fixed inputs, the offline run produces the following output:

```text
['rag', 'cache', 'dsad']
```

## Run offline

```bash
uv run --offline --locked python engineering_patterns/04_knowledge_and_context/hybrid_search/run.py
```

## Example and notes

The implementation is deterministic and dependency-light. Production systems need appropriate tokenizers, semantic embedding models, durable storage, access control, and privacy policies.

# Embedding Generation

## What it does

Creates deterministic hash embeddings for offline experiments; it is not a semantic embedding model.

## How to interpret the example

The four-dimensional vector comes from deterministic token hashing. It is useful for a repeatable exercise, not a semantic embedding model.

## Observed offline example

With the example’s fixed inputs, the offline run produces the following output:

```text
(0.0, 0.4472135954999579, 0.0, 0.8944271909999159)
```

## Run offline

```bash
uv run --offline --locked python engineering_patterns/04_knowledge_and_context/embedding_generation/run.py
```

## Example and notes

The implementation is deterministic and dependency-light. Production systems need appropriate tokenizers, semantic embedding models, durable storage, access control, and privacy policies.

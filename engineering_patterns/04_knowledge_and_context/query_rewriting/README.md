# Query Rewriting

## What it does

Removes common conversational filler while preserving concrete retrieval terms.

## How to interpret the example

A fixed rule strips conversational filler and punctuation from the sample question. It is not a model-based query rewrite.

## Observed offline example

With the example’s fixed inputs, the offline run produces the following output:

```text
retrieval augmented generation
```

## Run offline

```bash
uv run --offline --locked python engineering_patterns/04_knowledge_and_context/query_rewriting/run.py
```

## Example and notes

The implementation is deterministic and dependency-light. Production systems need appropriate tokenizers, semantic embedding models, durable storage, access control, and privacy policies.

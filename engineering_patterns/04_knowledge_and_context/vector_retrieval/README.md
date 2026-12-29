# Vector Retrieval

## What it does

Retrieves documents by cosine similarity over deterministic hash embeddings.

## How to interpret the example

Documents are ranked with deterministic hashed-token vectors. The nonmatching documents can still appear because the search returns a fixed number of results.

## Observed offline example

With the example’s fixed inputs, the offline run produces the following output:

```text
['rag', 'apples', 'cats']
```

## Run offline

```bash
uv run --offline --locked python engineering_patterns/04_knowledge_and_context/vector_retrieval/run.py
```

## Example and notes

The implementation is deterministic and dependency-light. Production systems need appropriate tokenizers, semantic embedding models, durable storage, access control, and privacy policies.

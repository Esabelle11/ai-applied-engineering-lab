# Long Term Memory

## What it does

Stores explicit facts in an in-memory lexical retrieval store without hidden persistence.

## How to interpret the example

Two facts are stored in memory and a lexical query finds the technical-explanations preference. The facts do not survive process restart.

## Observed offline example

With the example’s fixed inputs, the offline run produces the following output:

```text
['preference']
```

## Run offline

```bash
uv run --offline --locked python engineering_patterns/04_knowledge_and_context/long_term_memory/run.py
```

## Example and notes

The implementation is deterministic and dependency-light. Production systems need appropriate tokenizers, semantic embedding models, durable storage, access control, and privacy policies.

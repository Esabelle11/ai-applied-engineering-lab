# Citation And Grounding

## What it does

Checks that bracketed answer citations name a supplied source ID.

## How to interpret the example

The check returns True because the bracketed citation names a supplied source ID. It does not verify that the source supports the claim.

## Observed offline example

With the example’s fixed inputs, the offline run produces the following output:

```text
True
```

## Run offline

```bash
uv run --offline --locked python engineering_patterns/04_knowledge_and_context/citation_and_grounding/run.py
```

## Example and notes

The implementation is deterministic and dependency-light. Production systems need appropriate tokenizers, semantic embedding models, durable storage, access control, and privacy policies.

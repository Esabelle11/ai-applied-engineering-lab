# Text Chunking

## What it does

Creates bounded, overlapping character chunks so source text is not silently discarded.

## How to interpret the example

The string is split into four-character chunks with one-character overlap. The last short chunk is retained.

## Observed offline example

With the example’s fixed inputs, the offline run produces the following output:

```text
('abcd', 'defg', 'ghij', 'j')
```

## Run offline

```bash
uv run --offline --locked python engineering_patterns/04_knowledge_and_context/text_chunking/run.py
```

## Example and notes

The implementation is deterministic and dependency-light. Production systems need appropriate tokenizers, semantic embedding models, durable storage, access control, and privacy policies.

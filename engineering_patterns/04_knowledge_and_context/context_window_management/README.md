# Context Window Management

## What it does

Builds a fixed-size context window and reports exactly which sources were omitted.

## How to interpret the example

Only the first document fits the 30-character budget; the result records the second document as omitted. The budget is character-based.

## Observed offline example

With the example’s fixed inputs, the offline run produces the following output:

```text
ContextWindow(text='[a] short source', included_ids=('a',), omitted_ids=('b',))
```

## Run offline

```bash
uv run --offline --locked python engineering_patterns/04_knowledge_and_context/context_window_management/run.py
```

## Example and notes

The implementation is deterministic and dependency-light. Production systems need appropriate tokenizers, semantic embedding models, durable storage, access control, and privacy policies.

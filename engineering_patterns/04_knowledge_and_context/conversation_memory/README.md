# Conversation Memory

## What it does

Uses bounded in-memory recent-message context through the shared memory SDK.

## How to interpret the example

A two-message buffer discards the oldest of three messages and returns the most recent two. It is in-memory and not durable.

## Observed offline example

With the example’s fixed inputs, the offline run produces the following output:

```text
['hi', 'follow up']
```

## Run offline

```bash
uv run --offline --locked python engineering_patterns/04_knowledge_and_context/conversation_memory/run.py
```

## Example and notes

The implementation is deterministic and dependency-light. Production systems need appropriate tokenizers, semantic embedding models, durable storage, access control, and privacy policies.

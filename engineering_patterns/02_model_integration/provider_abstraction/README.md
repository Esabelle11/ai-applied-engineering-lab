# Provider abstraction

## What it does

Shows application code depending only on `LLMProvider.generate(LLMRequest)`, with concrete providers registered at composition time. The same `generate_reply()` function works with each registered implementation.

## How to interpret the example

The same application function uses a provider-neutral request and response interface. The displayed answer is supplied by a local mock.

## Observed offline example

With the example’s fixed inputs, the offline run produces the following output:

```text
Concise answer
```

## Run offline

```bash
uv run --offline --locked python engineering_patterns/02_model_integration/provider_abstraction/run.py
```

## Example and notes

Provider abstraction normalizes the call boundary, not every capability. Streaming, tools, and multimodal input need explicit capability-aware paths.

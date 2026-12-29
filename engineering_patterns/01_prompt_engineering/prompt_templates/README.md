# Prompt Templates — Offline Demonstration

## What it does

**Goal:** demonstrate deterministic prompt composition independently from any
paid model or provider. This is **not a live LLM call**.

## Run locally

```bash
uv run --offline --locked python engineering_patterns/01_prompt_engineering/prompt_templates/run.py
```

## How to interpret the example

The template substitutes a topic, audience and sentence count into a fixed instruction. It constructs text locally and does not call a model.

## Observed offline example

Expected output:

```text
Explain retrieval-augmented generation to a beginner in 2 sentences.
```

## Tradeoffs and limitations

Python's `string.Template` is useful for simple placeholders but does not
validate a complete schema or protect against untrusted prompt injection.
Additional prompt orchestration and output-validation patterns are future work.

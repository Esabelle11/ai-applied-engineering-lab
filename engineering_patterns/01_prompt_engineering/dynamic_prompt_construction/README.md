# Dynamic prompt construction

## What it does

Builds a prompt from named, prioritized context sections under a fixed character budget. `DynamicPrompt` records both included and omitted section names, so context loss is visible instead of silent.

## How to interpret the example

The character budget includes the goal and higher-priority policy section; the lower-priority history is omitted and reported. The budget is based on characters, not model tokens.

## Observed offline example

With the example’s fixed inputs, the offline run produces the following output:

```text
Goal:
Answer using the most relevant context.

[policy]
Cite source IDs.
Omitted: history
```

## Run offline

```bash
uv run --offline --locked python engineering_patterns/01_prompt_engineering/dynamic_prompt_construction/run.py
```

## Example and notes

This demonstrates character budgeting, not model-token counting. A production integration should use the target model's tokenizer.

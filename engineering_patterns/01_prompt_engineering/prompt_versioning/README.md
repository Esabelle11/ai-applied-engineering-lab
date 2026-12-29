# Prompt versioning

## What it does

Stores immutable named prompt versions and requires an explicit activation step before rendering. `PromptRegistry` prevents accidental overwrite of a published version and reuses the SDK's strict `PromptTemplate` renderer.

## How to interpret the example

A named prompt version is activated before rendering with a topic. The example registry is local to the running process.

## Observed offline example

With the example’s fixed inputs, the offline run produces the following output:

```text
Summarize retrieval-augmented generation in one sentence.
```

## Run offline

```bash
uv run --offline --locked python engineering_patterns/01_prompt_engineering/prompt_versioning/run.py
```

## Example and notes

The registry is intentionally in-memory. Production deployments should persist versions, review changes, and associate evaluations with the selected version.

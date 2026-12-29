# Prompt evaluation

## What it does

Runs a prompt builder against labelled test cases through the common provider interface and reports passed cases, failures, and accuracy. The offline example uses `MockProvider`, so it is repeatable without API credentials.

## How to interpret the example

The fixed labelled cases are checked against mock responses. The reported accuracy is for this small fixture and does not measure a live model.

## Observed offline example

With the example’s fixed inputs, the offline run produces the following output:

```text
accuracy=100%
```

This result uses a small deterministic example; it does not establish real-world model quality.

## Run offline

```bash
uv run --offline --locked python engineering_patterns/01_prompt_engineering/prompt_evaluation/run.py
```

## Example and notes

Exact-match evaluation is useful for deterministic tasks but is not a general measure of factuality, safety, or response quality.

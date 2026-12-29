# Llm As Judge

## What it does

Apply a supplied evaluation predicate to an answer.

## How to interpret the example

The supplied Python predicate accepts an answer of at most four words. Despite the pattern name, this offline example does not call an LLM judge.

## Observed offline example

With the example’s fixed inputs, the offline run produces the following output:

```text
True
```

This result uses a small deterministic example; it does not establish real-world model quality.

## Run offline

```bash
uv run --offline --locked python engineering_patterns/06_evaluation_and_observability/llm_as_judge/run.py
```

## Example and notes

Use representative datasets and controlled conditions before drawing production-quality conclusions.

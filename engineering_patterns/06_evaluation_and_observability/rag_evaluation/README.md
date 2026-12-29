# Rag Evaluation

## What it does

Calculate retrieval recall for a set of relevant source IDs.

## How to interpret the example

The relevant ID rag appears in the top two retrieved IDs, producing recall 1.0 for this single fixture. It does not measure answer faithfulness.

## Observed offline example

With the example’s fixed inputs, the offline run produces the following output:

```text
1.0
```

This result uses a small deterministic example; it does not establish real-world model quality.

## Run offline

```bash
uv run --offline --locked python engineering_patterns/06_evaluation_and_observability/rag_evaluation/run.py
```

## Example and notes

Use representative datasets and controlled conditions before drawing production-quality conclusions.

# Hallucination Detection

## What it does

Check whether an answer contains the supplied citation markers as a narrow grounding signal.

## How to interpret the example

The check finds that the bracketed source ID is in the supplied allowlist. It does not determine whether the statement is true or supported by the source.

## Observed offline example

With the example’s fixed inputs, the offline run produces the following output:

```text
True
```

This result uses a small deterministic example; it does not establish real-world model quality.

## Run offline

```bash
uv run --offline --locked python engineering_patterns/06_evaluation_and_observability/hallucination_detection/run.py
```

## Example and notes

Use representative datasets and controlled conditions before drawing production-quality conclusions.

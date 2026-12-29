# Token Usage Tracking

## What it does

Read the total from an explicit token usage record.

## How to interpret the example

The sample usage record has three input tokens and two output tokens, with an explicit total of five. It does not estimate missing provider usage.

## Observed offline example

With the example’s fixed inputs, the offline run produces the following output:

```text
5
```

## Run offline

```bash
uv run --offline --locked python engineering_patterns/06_evaluation_and_observability/token_usage_tracking/run.py
```

## Example and notes

Use representative datasets and controlled conditions before drawing production-quality conclusions.

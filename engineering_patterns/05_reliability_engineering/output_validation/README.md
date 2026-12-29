# Output Validation

## What it does

Rejects empty or out-of-policy text output before it reaches the next workflow step.

## How to interpret the example

The sample positive label is accepted because it belongs to the explicitly allowed set. This validates the label, not whether the classification is correct.

## Observed offline example

With the example’s fixed inputs, the offline run produces the following output:

```text
positive
```

## Run offline

```bash
uv run --offline --locked python engineering_patterns/05_reliability_engineering/output_validation/run.py
```

## Example and notes

The example is deterministic and local. Production use needs durable coordination, metrics, and policies appropriate to its external side effects.

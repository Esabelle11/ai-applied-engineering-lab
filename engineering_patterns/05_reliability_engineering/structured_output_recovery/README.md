# Structured Output Recovery

## What it does

Decodes JSON and verifies required keys without unsafe repair or execution.

## How to interpret the example

The helper parses valid JSON and verifies the required answer key. It rejects invalid input; the example does not repair malformed JSON.

## Observed offline example

With the example’s fixed inputs, the offline run produces the following output:

```text
{'answer': '42'}
```

## Run offline

```bash
uv run --offline --locked python engineering_patterns/05_reliability_engineering/structured_output_recovery/run.py
```

## Example and notes

The example is deterministic and local. Production use needs durable coordination, metrics, and policies appropriate to its external side effects.

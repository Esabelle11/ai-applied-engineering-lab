# Regression Testing

## What it does

Compare current results with a labelled baseline and list changed cases.

## How to interpret the example

The current and expected labels match, so the regression list is empty. This checks only the supplied case.

## Observed offline example

With the example’s fixed inputs, the offline run produces the following output:

```text
()
```

## Run offline

```bash
uv run --offline --locked python engineering_patterns/06_evaluation_and_observability/regression_testing/run.py
```

## Example and notes

Use representative datasets and controlled conditions before drawing production-quality conclusions.

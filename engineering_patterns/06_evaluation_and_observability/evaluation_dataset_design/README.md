# Evaluation Dataset Design

## What it does

Define a labelled evaluation item with an identifier, input, and expected output.

## How to interpret the example

The example constructs one identified sentiment case with input great and expected label positive. It does not establish dataset coverage.

## Observed offline example

With the example’s fixed inputs, the offline run produces the following output:

```text
DatasetItem(identifier='sentiment-1', input='great', expected='positive')
```

## Run offline

```bash
uv run --offline --locked python engineering_patterns/06_evaluation_and_observability/evaluation_dataset_design/run.py
```

## Example and notes

Use representative datasets and controlled conditions before drawing production-quality conclusions.

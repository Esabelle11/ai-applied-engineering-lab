# Parallel model execution

## What it does

Executes independent synchronous provider calls through bounded worker threads and returns results in the original call order. It makes concurrency a caller-specified limit rather than an accidental side effect.

## How to interpret the example

Independent mock calls run concurrently while results are returned in their original input order. It does not compare real model performance.

## Observed offline example

With the example’s fixed inputs, the offline run produces the following output:

```text
['fast', 'careful']
```

## Run offline

```bash
uv run --offline --locked python engineering_patterns/02_model_integration/parallel_model_execution/run.py
```

## Example and notes

Providers must be thread-safe before they are used here. Parallel calls can increase rate-limit pressure and cost.

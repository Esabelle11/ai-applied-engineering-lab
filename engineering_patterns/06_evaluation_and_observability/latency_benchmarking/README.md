# Latency Benchmarking

## What it does

Measure elapsed time for a local callable using a clock.

## How to interpret the example

The helper times a small local sum operation. The measured duration varies by machine and is not an AI-provider benchmark.

## Observed offline example

The example prints a measured duration in seconds. Its value varies between runs and is not a production benchmark.

## Run offline

```bash
uv run --offline --locked python engineering_patterns/06_evaluation_and_observability/latency_benchmarking/run.py
```

## Example and notes

Use representative datasets and controlled conditions before drawing production-quality conclusions.

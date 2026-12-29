# Deterministic evaluation dataset

## What it does
Illustrate a reusable evaluation and observability engineering capability without paid API calls. The example uses deterministic offline data and the shared `applied_ai` SDK.

## How it works
Compare predictions to a small labeled dataset using deterministic case/whitespace-normalized exact match. Report the numerator and denominator alongside accuracy.

## How to interpret the example

Two of three fixed answers match after the evaluator's normalization, so the reported exact-match accuracy is 0.667. This is a toy dataset.

## Observed offline example

With the example’s fixed inputs, the offline run produces the following output:

```text
Exact match: 2/3; accuracy=0.667
```

## Run offline

```bash
uv run --locked python engineering_patterns/06_evaluation_and_observability/response_quality/run.py
```

## Tradeoffs and limitations
The dataset is synthetic and tiny. Exact match does not measure semantic correctness or actual model quality. Benchmark conclusions require representative datasets and uncertainty analysis.

## Failure modes
Invalid configuration or unsupported capabilities raise exceptions. No hidden network calls, retries or quality guarantees are introduced in these demonstrations. Refer to the runnable tests for the negative paths.

## Validation and comparison
- Contract, success and failure tests: `tests/test_patterns.py`.
- No measured performance comparison is claimed.
- CLI example should run without credentials after project installation.

## Reuse
Uses canonical code in `src/applied_ai/` rather than maintaining duplicate implementation logic in the handbook.

# Task-based model routing

## What it does
Illustrate a reusable model integration engineering capability without paid API calls. The example uses deterministic offline data and the shared `applied_ai` SDK.

## How it works
Explicit routes assign a provider and its model ID to each task. The common request is copied with the selected model; no inference capability is invented. Unknown tasks fail closed.

## How to interpret the example

The task name selects either the fast mock target or the precise mock target. The labels are configured choices, not measurements of model speed or quality.

## Observed offline example

With the example’s fixed inputs, the offline run produces the following output:

```text
summarize: mock-fast -> Fast summary
analyze: mock-precise -> Detailed analysis
```

## Run offline

```bash
uv run --locked python engineering_patterns/02_model_integration/multi_model_routing/run.py
```

## Tradeoffs and limitations
Route choice is caller-defined, not an automatic quality or cost optimizer. Providers can have differing capabilities. The router rejects unsupported structured output instead of silently falling back.

## Failure modes
Invalid configuration or unsupported capabilities raise exceptions. No hidden network calls, retries or quality guarantees are introduced in these demonstrations. Refer to the runnable tests for the negative paths.

## Validation and comparison
- Contract, success and failure tests: `tests/test_patterns.py`.
- No measured performance comparison is claimed.
- CLI example should run without credentials after project installation.

## Reuse
Uses canonical code in `src/applied_ai/` rather than maintaining duplicate implementation logic in the handbook.

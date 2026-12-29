# Retry backoff policy comparison

## What it does
Illustrate a reusable reliability engineering engineering capability without paid API calls. The example uses deterministic offline data and the shared `applied_ai` SDK.

## How it works
Compare fixed versus exponential waiting schedules using the same synthetic error and bounded policy settings. It reuses the canonical `RetryPolicy` implementation.

## How to interpret the example

A fixed schedule remains at 0.5 seconds while exponential delays rise to a three-second cap. These values are calculated, not slept.

## Observed offline example

With the example’s fixed inputs, the offline run produces the following output:

```text
fixed: [0.5, 0.5, 0.5, 0.5]
exponential: [0.5, 1.0, 2.0, 3]
```

## Run offline

```bash
uv run --locked python engineering_patterns/05_reliability_engineering/exponential_backoff/run.py
```

## Tradeoffs and limitations
These are **analytical delays**, not latency measurements or live success rates. Jitter and server Retry-After can change actual waits. Increasing retries can increase cost and latency.

## Failure modes
Invalid configuration or unsupported capabilities raise exceptions. No hidden network calls, retries or quality guarantees are introduced in these demonstrations. Refer to the runnable tests for the negative paths.

## Validation and comparison
- Contract, success and failure tests: `tests/test_patterns.py`.
- No measured performance comparison is claimed.
- CLI example should run without credentials after project installation.

## Reuse
Uses canonical code in `src/applied_ai/` rather than maintaining duplicate implementation logic in the handbook.

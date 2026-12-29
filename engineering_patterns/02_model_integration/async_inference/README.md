# Concurrent synchronous calls

## What it does
Illustrate a reusable model integration engineering capability without paid API calls. The example uses deterministic offline data and the shared `applied_ai` SDK.

## How it works
A bounded semaphore and asyncio.to_thread allow calls to an existing synchronous provider without blocking the event loop. Results retain input ordering.

## How to interpret the example

Two fixed mock requests are processed concurrently with a limit of two and returned in their input order. The example does not benchmark a live provider.

## Observed offline example

With the example’s fixed inputs, the offline run produces the following output:

```text
['A', 'B']
```

## Run offline

```bash
uv run --locked python engineering_patterns/02_model_integration/async_inference/run.py
```

## Tradeoffs and limitations
This is a threaded adapter, **not native async HTTP**; do not claim improved throughput without measuring. Real providers must be thread safe and must enforce timeouts. No streaming capability is claimed.

## Failure modes
Invalid configuration or unsupported capabilities raise exceptions. No hidden network calls, retries or quality guarantees are introduced in these demonstrations. Refer to the runnable tests for the negative paths.

## Validation and comparison
- Contract, success and failure tests: `tests/test_patterns.py`.
- No measured performance comparison is claimed.
- CLI example should run without credentials after project installation.

## Reuse
Uses canonical code in `src/applied_ai/` rather than maintaining duplicate implementation logic in the handbook.

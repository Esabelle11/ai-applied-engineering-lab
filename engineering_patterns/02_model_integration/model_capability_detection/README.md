# Explicit capability detection

## What it does
Illustrate a reusable model integration engineering capability without paid API calls. The example uses deterministic offline data and the shared `applied_ai` SDK.

## How it works
Check provider advertised capabilities before requesting schema-enforced output; fail rather than silently reducing correctness guarantees.

## How to interpret the example

The mock provider declares structured output unsupported, so the request fails explicitly instead of silently returning an unconstrained answer.

## Observed offline example

With the example’s fixed inputs, the offline run produces the following output:

```text
Structured output rejected: unsupported capability
```

## Run offline

```bash
uv run --locked python engineering_patterns/02_model_integration/model_capability_detection/run.py
```

## Tradeoffs and limitations
A provider-level capability flag does not guarantee every model or schema is supported. Actual model compatibility may only be established by an API error.

## Failure modes
Invalid configuration or unsupported capabilities raise exceptions. No hidden network calls, retries or quality guarantees are introduced in these demonstrations. Refer to the runnable tests for the negative paths.

## Validation and comparison
- Contract, success and failure tests: `tests/test_patterns.py`.
- No measured performance comparison is claimed.
- CLI example should run without credentials after project installation.

## Reuse
Uses canonical code in `src/applied_ai/` rather than maintaining duplicate implementation logic in the handbook.

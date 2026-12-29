# Model response normalization

## What it does

Converts a provider payload into the shared `LLMResponse` and `TokenUsage` contracts only after validating observed field types. It keeps provider and model identifiers explicit instead of hiding where a response came from.

## How to interpret the example

A small example payload is converted to the common response type, including token totals when available. The mapping is a demonstration for that input shape.

## Observed offline example

With the example’s fixed inputs, the offline run produces the following output:

```text
response: LLMResponse(text='Normalized answer', model='example-model', provider='example', request_id=None, finish_reason=None, usage=TokenUsage(input_tokens=4, output_tokens=2, total_tokens=6), latency_seconds=None, parsed_output=None, reliability=None)
example/example-model: Normalized answer
```

## Run offline

```bash
uv run --offline --locked python engineering_patterns/02_model_integration/model_response_normalization/run.py
```

## Example and notes

Normalization makes response handling consistent; it does not prove that provider usage or finish reasons are comparable across APIs.

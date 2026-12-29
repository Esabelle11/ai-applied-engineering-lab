# Basic API Integration — Provider-neutral generation

## What it does
A demonstration should not need to rewrite its prompt or response-processing code
when switching from an offline fake model to a live provider.

## How it works
Both adapters implement `LLMProvider.generate(LLMRequest) -> LLMResponse`.
The SDK normalizes token usage, request ID, provider name, and latency when available.

## How to interpret the example

The default run sends one request to the mock provider and shows normalized response fields. Optional live behavior requires separate provider configuration and authorization.

## Observed offline example

With the example’s fixed inputs, the offline run produces the following output:

```text
Provider: mock | Model: mock-model
Response: RAG grounds a model's answer in retrieved documents.
Usage: None | Latency: 0.0s
```

## Run offline

```bash
uv run --locked python engineering_patterns/02_model_integration/basic_api_integration/run.py
```

## Example and notes

Expected response: `RAG grounds a model's answer in retrieved documents.`

## Run (live; opt-in and may incur API charges)

```bash
export OPENAI_API_KEY="YOUR_KEY"  # configure locally, NEVER commit this value
uv run --locked python engineering_patterns/02_model_integration/basic_api_integration/run.py --provider openai --model gpt-4.1-mini
```

## Example and notes

The live adapter uses the OpenAI **Responses API** (`POST /v1/responses`)
with `store=false`. It needs the optional `openai` project extra (`httpx`).
No `.env` is automatically loaded.

## Variations
Use `StructuredOutputSpec` for a JSON schema, supported only by capable providers/models.
Unsupported capabilities raise `CapabilityNotSupportedError` instead of downgrading silently.
SDK-level retries, streaming, async generation, and tools are outside this basic example.

## Validation & limits
- Tests: `tests/test_provider_contract.py`, `tests/test_openai_http.py`.
- Offline HTTP tests use `httpx.MockTransport`; they never make API calls.
- The live smoke test is opt-in and requires a separate environment flag.
- An OpenAI model may reject unsupported sampling/schema options even when the
  provider supports them in general; an HTTP 400 becomes `InvalidRequestError`.
- Backend usage may be unavailable; do not estimate token counts as if observed.
- Latency measures client-side wall time, not model-internal generation time.

## Reuse
Import `applied_ai.LLMRequest`, `applied_ai.Message`, and `applied_ai.MockProvider`,
or `applied_ai.providers.openai_provider.OpenAIProvider` for the live implementation.

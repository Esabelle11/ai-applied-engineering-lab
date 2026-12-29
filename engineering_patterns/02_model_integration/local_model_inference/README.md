# Local model inference

## What it does

Uses the existing Ollama adapter behind the common `LLMProvider` contract. The default is an offline `MockProvider`; a local HTTP server is contacted only when a caller explicitly requests live mode.

## How to interpret the example

The default uses an offline mock response. Selecting the local Ollama path requires an available local service and explicit configuration.

## Observed offline example

With the example’s fixed inputs, the offline run produces the following output:

```text
Local-model demonstration response
```

## Run offline

```bash
uv run --offline --locked python engineering_patterns/02_model_integration/local_model_inference/run.py
```

## Example and notes

A production caller should set a model ID, time budget, and explicit local-server policy. Local hosting does not itself make inference private or safe.

# Streaming responses

## What it does

Defines a small `TextStreamingProvider` protocol and `StreamChunk` contract. `collect_stream()` rejects out-of-order or unterminated streams, while `MockStreamingProvider` provides a deterministic offline source for tests.

## How to interpret the example

A mock stream emits numbered text chunks and a final marker; the collector joins them into the complete text. No live streaming provider is contacted.

## Observed offline example

With the example’s fixed inputs, the offline run produces the following output:

```text
Received chunk 0: 'strea' (final=False)
Received chunk 1: 'med r' (final=False)
Received chunk 2: 'espon' (final=False)
Received chunk 3: 'se' (final=True)
streamed response
```

## Run offline

```bash
uv run --offline --locked python engineering_patterns/02_model_integration/streaming_responses/run.py
```

## Example and notes

This establishes the streaming contract but does not yet add server-sent-event transport to the live provider adapters. That integration should preserve provider cancellation, timeout, and final usage semantics.

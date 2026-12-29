# Tracing And Logging

## What it does

Record named events and attributes in a local trace.

## How to interpret the example

The in-memory trace records two named events and their source attributes. The example does not export traces or redact arbitrary production data.

## Observed offline example

With the example’s fixed inputs, the offline run produces the following output:

```text
(TraceEvent(name='retrieve', attributes={'source': 'rag'}), TraceEvent(name='genetative', attributes={'source': 'llm'}))
```

## Run offline

```bash
uv run --offline --locked python engineering_patterns/06_evaluation_and_observability/tracing_and_logging/run.py
```

## Example and notes

Use representative datasets and controlled conditions before drawing production-quality conclusions.

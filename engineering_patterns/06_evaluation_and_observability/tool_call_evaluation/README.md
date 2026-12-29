# Tool Call Evaluation

## What it does

Check whether a tool name is allowed and its argument mapping is non-empty.

## How to interpret the example

The sample lookup call has an ID argument and an allowed tool name. A True result does not guarantee that executing a tool is safe.

## Observed offline example

With the example’s fixed inputs, the offline run produces the following output:

```text
True
```

## Run offline

```bash
uv run --offline --locked python engineering_patterns/06_evaluation_and_observability/tool_call_evaluation/run.py
```

## Example and notes

Use representative datasets and controlled conditions before drawing production-quality conclusions.

# Function calling

## What it does

Defines an allowlisted `ToolSpec`, validates model-supplied JSON arguments against its schema, and invokes only the matching registered callable. Unknown tool names and invalid arguments fail before execution.

## How to interpret the example

A declared tool specification validates an allowlisted weather lookup and its arguments before executing a fixed local function; the temperature is sample data.

## Observed offline example

With the example’s fixed inputs, the offline run produces the following output:

```text
Kuala Lumpur: 31°C
```

## Run offline

```bash
uv run --offline --locked python engineering_patterns/02_model_integration/function_calling/run.py
```

## Example and notes

This is the execution boundary after a provider has produced a tool call. It does not grant a model arbitrary process, network, or filesystem access.

# Sandboxed Python Execution

## What it does

Introduce the Docker-backed execution boundary available to a local application.

## How to interpret the example

The offline example identifies the Docker sandbox class; it does not start Docker or execute generated code.

## Observed offline example

With the example’s fixed inputs, the offline run produces the following output:

```text
DockerPythonSandbox is the isolated execution boundary; configure Docker before live execution.
DockerPythonSandbox
```

## Run offline

```bash
uv run --offline --locked python engineering_patterns/08_reasoning_and_execution/sandboxed_python_execution/run.py
```

## Example and notes

Generated code is never executed in the application process; use the isolated sandbox boundary for execution workloads.

# Parallel Tool-Augmented Solver

## What it does

This pattern composes independent solver attempts, a bounded model/tool
feedback loop, pooled execution resources, and deterministic consensus.

## How to interpret the example

Three scripted tool-assisted attempts yield two verified:42 answers and one verified:35; majority consensus returns verified:42. Agreement alone does not prove correctness.

## Observed offline example

With the example’s fixed inputs, the offline run produces the following output:

```text
Attempts: ('verified:42', 'verified:42', 'verified:35')
Consensus: verified:42
```

## Run offline

```bash
uv run --offline --locked python engineering_patterns/08_reasoning_and_execution/parallel_tool_augmented_solver/run.py
```

## Example and notes

The example uses a deterministic calculator executor and never executes model
generated Python. `LocalKernelSandbox` is available for trusted local
experiments; it is not a security boundary. Use `DockerPythonSandbox` when the
execution boundary must be isolated.

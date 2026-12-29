# Agent Evaluation

## What it does

Score a fixed example by comparing a supplied answer with an expected result.

## How to interpret the example

One fixed arithmetic case matches the fixed evaluator response, giving a score of 1.0. This single local fixture does not evaluate a real agent.

## Observed offline example

With the example’s fixed inputs, the offline run produces the following output:

```text
1.0
```

## Run offline

```bash
uv run --offline --locked python engineering_patterns/06_evaluation_and_observability/agent_evaluation/run.py
```

## Example and notes

Use representative datasets and controlled conditions before drawing production-quality conclusions.

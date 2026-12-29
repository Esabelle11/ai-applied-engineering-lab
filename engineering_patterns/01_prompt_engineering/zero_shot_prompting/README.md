# Zero-shot prompting

## What it does

Builds a provider-neutral system instruction and user task without demonstrations. `build_zero_shot_messages()` validates required text and makes the desired output format explicit; `execute_zero_shot()` performs exactly one provider call.

## How to interpret the example

The example constructs an instruction and a task without demonstrations, then obtains a fixed positive label from a mock provider. It is not evidence that zero-shot prompting always succeeds.

## Observed offline example

With the example’s fixed inputs, the offline run produces the following output:

```text
positive
```

## Run offline

```bash
uv run --offline --locked python engineering_patterns/01_prompt_engineering/zero_shot_prompting/run.py
```

## Example and notes

The example uses `MockProvider`. It does not claim that zero-shot prompts are reliable for every task; evaluate them before using them in a workflow.

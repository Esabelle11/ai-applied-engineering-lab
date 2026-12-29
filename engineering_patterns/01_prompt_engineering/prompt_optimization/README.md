# Prompt optimization

## What it does

Compares explicit `PromptCandidate` values using a caller-supplied quality score and an explicit length penalty. It returns every score and the winning prompt, avoiding hidden optimizer behavior.

## How to interpret the example

Two candidates receive caller-provided quality scores and a length penalty; the higher combined score wins. The result depends on those supplied scores rather than testing a real model.

## Observed offline example

With the example’s fixed inputs, the offline run produces the following output:

```text
result: OptimizationResult(winner=PromptCandidate(name='specific', text='Classify this review as positive or negative. Return one lowercase label: {review}'), scores={'concise': 0.7879999999999999, 'specific': 0.8180000000000001})
specific
```

## Run offline

```bash
uv run --offline --locked python engineering_patterns/01_prompt_engineering/prompt_optimization/run.py
```

## Example and notes

The quality scorer is the important part of a real optimization loop: it should come from held-out evaluation cases, not a subjective one-off judgment.

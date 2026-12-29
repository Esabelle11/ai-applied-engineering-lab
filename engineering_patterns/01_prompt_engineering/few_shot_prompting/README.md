# Few-shot prompting

## What it does

Defines validated `Example` records and renders each demonstration inside an explicit XML-like boundary before presenting a new query. The delimiters make the example/input relationship inspectable and reduce accidental ambiguity.

## How to interpret the example

Two delimited examples map 1 and 2 to words, then the prompt asks for 3. The example constructs a prompt; the displayed text is not a model's answer.

## Observed offline example

With the example’s fixed inputs, the offline run produces the following output:

```text
Instruction:
Convert a number to an English word.

Examples:

<example id="1">
Input: 1
Output: one
</example>

<example id="2">
Input: 2
Output: two
</example>

Now solve this new input:
Input: 3
Output:
```

## Run offline

```bash
uv run --offline --locked python engineering_patterns/01_prompt_engineering/few_shot_prompting/run.py
```

## Example and notes

Examples can steer a model but consume context and may overfit it to the demonstrated format.

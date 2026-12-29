# Multimodal input

## What it does

Defines validated text and image parts, then serializes them to an explicit OpenAI-compatible content payload. Image references are limited to HTTPS URLs or data URLs, and image detail is constrained to known values.

## How to interpret the example

Text and an example image URL become typed provider payload parts. The example serializes the inputs and does not fetch or analyse the image.

## Observed offline example

With the example’s fixed inputs, the offline run produces the following output:

```text
[{'type': 'input_text', 'text': 'What is shown in this image?'}, {'type': 'input_image', 'image_url': 'https://example.test/cat.png', 'detail': 'low'}]
```

## Run offline

```bash
uv run --offline --locked python engineering_patterns/02_model_integration/multimodal_input/run.py
```

## Example and notes

The current core provider contract remains text-only. This pattern prepares and validates the payload boundary; a provider adapter must explicitly implement multimodal transport before it can send the payload.

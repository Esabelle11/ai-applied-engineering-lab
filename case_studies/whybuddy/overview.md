# WhyBuddy

WhyBuddy turns a learner's question into a simple explanation and a set of visual scenes. The saved example shows how those pieces can become an illustrated lesson video.

## Input and output

- **Input:** A question such as “Why do bees make honey?”
- **Lesson:** A short narration script and three to seven prompts describing visual scenes.
- **Saved example:** A finished bee lesson with video, narration, and seven illustrations.

## How it works

The model receives a teaching instruction and a question, then returns a narration and scene prompts. The application validates the response against a schema. The full local video workflow can then generate images, synthesize narration, and assemble the assets into an MP4.

## LLM engineering patterns

- **Role prompting:** The model is instructed to explain the topic as a patient science teacher.
- **Structured output and validation:** A schema separates narration from the visual prompts and bounds the number of scenes.
- **Multimodal pipeline:** The full local workflow passes the generated text to image and speech components, then combines their outputs into video.
- **Replayable artifacts:** The saved example keeps its original script, visual prompts, slides, narration, and finished video together.
- **Human review:** Generated explanations and images should be reviewed before sharing with children. The workflow is not a substitute for a child-safety system.

## Explore the case

The Sample result shows the captured bee lesson. Try it generates a new narration script and scene prompts with an OpenRouter key; it does not generate media. The complete media pipeline remains available as a local command in the Code tab and README.

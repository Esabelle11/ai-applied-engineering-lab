# Autonomous Debate

Explore how a structured conversation can examine a question from opposing perspectives. A moderator and two speakers use a research brief to build a debate, then the conversation can be rendered as audio.

## The input

- A **motion** states the question to debate.
- A **research brief** provides the source, background, and reviewed facts available to the speakers.

## How the workflow works

- The moderator introduces the question and its trade-offs.
- Two speakers make opposing cases and respond to each other in a fixed sequence.
- The moderator summarizes the positions and identifies a next step.
- TTS.ai gives each speaker a voice and combines the turns into an MP3 with a speaker timeline.

The live workflow in the Code tab uses OpenRouter to generate seven turns. Each prompt includes the motion, source facts, and recent conversation. The source-bound instructions ask speakers to label uncertainty; they do not independently verify the speakers' claims.

## LLM engineering patterns

- **Role prompting:** The same model is given a moderator or opposing-speaker role for each turn. These are prompted roles, not independently running agents.
- **Fixed workflow orchestration:** A predetermined seven-turn schedule controls who speaks, the debate phase, and each turn's task. The application directs the sequence rather than letting the model choose the next step.
- **Source-grounded prompting:** Each turn receives the supplied facts and instructions to avoid inventing unsupported claims. The workflow uses a prepared brief; it does not search for or retrieve sources automatically.
- **Conversation context:** Each prompt includes up to the four most recent turns so speakers can respond to earlier arguments. The application keeps the transcript and passes the relevant context to each model call.
- **Bounded generation and validation:** Prompts request short responses, model calls have an output-token limit, and the workflow rejects empty turns. These controls do not guarantee factual accuracy or enforce every prompt instruction.
- **Text-to-audio pipeline:** After the transcript is generated, each turn is sent to TTS.ai with its speaker's voice. The audio segments are combined, and measured segment durations form a speaker timeline.

## Sample result

The saved example asks whether open-source disk polishing should become a standard method for preserving optical media. Its historical recording has 15 turns and was produced separately from the current seven-turn workflow. Open **Sample result** to explore its input, transcript, and audio.

## Try it

Enter a motion, source material, an OpenRouter API key, and a TTS.ai API key to generate a new seven-turn debate and audio. The result includes a transcript and a speaker timeline for following along. Live generation requires the server to have live mode enabled; there is no mock mode for this workflow.

# PromptForge

Turn a rough software request into a structured prompt that is easier to review and give to a coding agent. The reviewer identifies gaps, suggests improvements, and explains the changes it makes.

## Input and output

- **Input:** A developer's request, such as an idea for a portfolio website.
- **Output:** A completeness score, identified issues, suggestions, an improved prompt, and explanations.

## How it works

The live workflow sends the request and a prompt-linter instruction to a model in one call. The model returns a structured review, and the application validates it against a JSON schema before displaying it. The result is a proposal: review the rewritten prompt and confirm any assumptions or technology choices before using it.

## LLM engineering patterns

- **Role prompting:** The model is instructed to act as a prompt linter for software requests.
- **Structured output:** A JSON schema defines the score, issues, suggestions, rewritten prompt, and explanations.
- **Output validation:** The application checks the response locally before using it; a malformed response is reported as an error.
- **Human review:** The rewritten prompt may suggest details that the original request did not specify. The user decides what to keep.

## Explore the case

The Sample result is a historical portfolio-prompt review. Try it runs the same one-agent pattern with your request and OpenRouter key. An optional guided multi-agent walkthrough remains available separately.

# Civic Chatbot

CitizenAssist is a small conversational example that interprets a resident's message and chooses how to help. Its information base and agency routes are fictional demonstration data.

## Three conversation paths

- **Information:** Find a relevant entry in the local information base and answer using that entry. If there is no match, the bot says so.
- **Report:** Identify the issue, ask for missing details, and prepare a report for a matching demo agency. Nothing is sent to an agency.
- **Chat:** Respond naturally to greetings and other general conversation.

## LLM engineering patterns

- **Intent routing and structured output:** A model interprets the conversation into a validated intent, knowledge entry, report category, and supplied details. Application code selects the next path.
- **Grounded responses:** Information answers use a selected local entry. The knowledge base is deliberately small and does not perform web search or verify current public information.
- **Conversation context:** Recent messages are passed back to the model so it can interpret follow-up answers and collect missing report details.
- **Deterministic routing:** Agency destinations come from a local allowlist. The application checks required details and never dispatches a report.
- **Inspectable decisions:** Each assistant message has metadata showing the selected path and, where relevant, its information entry or report status.

## Explore the case

The Sample result tab contains three illustrative conversations. Try it opens a live chat using a user-provided OpenRouter or Groq key. The provider's free-tier availability and limits may vary. Do not use this fictional demonstration as an official public service.

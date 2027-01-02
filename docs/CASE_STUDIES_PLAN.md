# Interactive Case Studies

Give learners a dedicated place to understand five AI applications, inspect their code, study sample results and try each workflow.

## In scope

- Add a Case Studies sidebar menu with a landing page and five case pages.
- Show five cards on All cases. Each card previews a sample result, describes what learners can try and links to the case overview.
- Open each case on Overview with a Try it shortcut, a workflow diagram and an example. Offer Code, Sample Result and Try it tabs.
- Use Autonomous Debate, Civic Chatbot, Loop Tool Agent, PromptForge and WhyBuddy in the sidebar. Show CitizenAssist as the project name on the Civic Chatbot page.
- Refine the source examples for readers and connect each case to its own interactive simulation.
- Show the relevant Python beside the selected simulation step so learners can inspect how the application produced that result.
- Open the Code tab with a guided walkthrough. Explain each decision beside the relevant source lines and link to the full file.
- Offer guided offline scenarios without a key and optional live runs with a learner-supplied key. Label saved samples and live output clearly.
- Run the first live step, then offer Next step and Play to end. Pause for learner input and keep completed steps available for inspection. Plan each request around the hosted 25-second job limit.
- Open PromptForge in multi-agent mode and let learners switch to the existing single-agent prompt reviewer.
- Support practice problems and custom math questions in Loop Tool Agent. Show calculator steps and check practice answers against the dataset.
- Let CitizenAssist ask follow-up questions in a short conversation. Use earlier answers to classify the report and show the suggested agency from the approved directory.
- Let learners choose a prepared brief or paste their own source text and enter a motion for a live Autonomous Debate.
- Generate a lesson script and slide-by-slide image prompts for custom WhyBuddy questions. Use the saved bee lesson to show finished images, narration and video.
- Remove the five case entries from the Playground selector once their dedicated pages are available.

## Proposed design

- Use the same four tabs across all cases. Give each simulation its own display for the transcript, chat, calculator steps, prompt revisions or lesson slides. Stack code below the selected step on narrow screens.
- Keep the current run available across tabs. Use the existing public session limits, cancellation and expiry for live steps.
- The Overview count and Playground selector both read the same example list. Check both when moving the five cases and preserve links to engineering demos.

## Implementation and verification

1. Add the Case Studies navigation, landing cards and shared case page with Overview, Code, Sample Result and Try it tabs. Verify navigation, keyboard access and responsive layouts.
2. Build Civic Chatbot's conversation and code walkthrough, using the existing structured decision and approved route lookup. Verify missing details, follow-ups and sample results in offline and live modes.
3. Add the other four experiences, including PromptForge's two workflows, debate source inputs, supported calculator operations, and WhyBuddy's script and image prompts. Explain unavailable operations and preserve saved media.
4. Add step-by-step and automatic live execution using bounded requests, session limits and cancellation. Check partial results, errors, expiry and model timeouts on the hosted runtime.
5. Remove case-study entries from the Playground selector and update affected counts and links. Keep case-study source and replay data available to the new pages.
6. Test each case locally and in a Vercel preview, including offline flows, code-to-step links, user-supplied-key handling, session isolation and relevant existing tests. Live model checks require a test key and availability of the provider.

The calculator's supported operations and the set of dataset problems they cover need an implementation audit. Learners must receive a clear explanation when a problem requires an unsupported operation.

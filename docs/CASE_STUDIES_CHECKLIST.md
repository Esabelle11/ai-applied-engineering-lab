# Case Studies completion checklist

This checklist tracks the requirements in `CASE_STUDIES_PLAN.md`. An item is complete only when its behavior and verification are both demonstrated.

- [ ] Navigation, five result-preview cards, responsive case pages and keyboard access.
- [ ] Four tabs, overview diagrams and preserving in-progress runs across tabs.
- [ ] Guided code walkthroughs, accurate step-to-source links and full files.
- [ ] Offline and live execution, step controls, user input pauses, cancellation and expiry.
- [ ] Civic Chatbot follow-up conversation and approved agency routing, offline and live.
- [ ] Autonomous Debate with prepared or learner-supplied source and motion.
- [ ] Loop Tool Agent practice problems from the dataset and custom questions with verified supported tools.
- [ ] PromptForge actual single-agent reviewer and multi-agent orchestration.
- [ ] WhyBuddy structured lesson, slide prompts and saved media playback.
- [ ] Remove old Playground entries without breaking catalog counts or links.
- [ ] Local browser and backend tests, public PostgreSQL session tests, and responsive checks for all five.
- [ ] Vercel preview and real live provider verification. Requires an approved deployment and test credentials; mocked tests alone are not evidence.

## Current implementation and evidence

- Navigation includes all five case studies. Each card has an example preview; each overview has a workflow outline and shortcuts. Tabs expose accessible selection state and arrow-key navigation. Simulation inputs and completed steps are kept when switching tabs.
- Case sources are available as guided references and full files. Simulation links show the relevant calculator, debate branch, offline prompt reviewer, or multi-agent instruction builder where available. Debate, calculator, math-agent, Civic Chatbot, WhyBuddy, and PromptForge links open case-specific implementation or reference functions; selected steps within a shared branch are not individually line-highlighted.
- Civic Chatbot uses the existing structured decision and approved agency lookup in live mode. The offline guide asks follow-up questions and routes a supported synthetic report. Local browser checks covered the offline conversation; live behavior is tested with a mocked provider.
- Autonomous Debate accepts a motion and prepared or pasted source and uses the original source-bound live prompt builder. Browser testing covered all four offline turns and preservation across tabs. Live turns are tested with a mocked provider.
- Loop Tool Agent exposes all 50 supplied dataset questions, a bounded calculator and answer checking. Its live workflow obtains and verifies a calculation before asking for an answer; dataset answers are checked when the model returns a plain number. Provider behavior is mocked, and the tool supports only arithmetic operators, not arbitrary Python or every operation needed by the dataset.
- PromptForge provides the existing structured single-agent reviewer and three explicit live agent handoffs. Its offline walkthrough is deterministic. Browser testing covered all offline multi-agent steps; live calls are mocked.
- WhyBuddy uses the saved bee script and illustration prompts offline, and the existing structured lesson generator for custom live questions. Saved media endpoints are allowlisted; the browser displayed the media controls and seven slides. Playback, live generation and hosted packaging have not been verified.
- Old case entries are filtered out of the Playground selector while retained for saved replays.

Latest full regression check: 311 tests passed against a disposable local PostgreSQL instance, including public-session tests; one opt-in live-provider test was skipped. Subsequent frontend changes passed JavaScript syntax and 68 focused backend tests. A phone-width browser check identified and verified a fix for the case navigation layout. No live provider request or deployment was made.

Remaining work: individual step line highlighting, comprehensive browser and responsive checks, and actual live-provider and Vercel-preview verification. Live-provider credentials and permission for any external cost, plus approval for deployment, are needed for the last two checks.

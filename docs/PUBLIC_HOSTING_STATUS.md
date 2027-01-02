# Public playground: database-free hosting

Public mode uses signed anonymous session tokens and does not need PostgreSQL or another shared state service. Patterns, case studies, and the SDK download are read from packaged project files. Provider keys and prompts are passed in requests, and the application does not persist them in a database.

## Important behavior

- A visitor's token is kept in page memory and renewed with successful authenticated requests. The page clears its state after 30 minutes of inactivity. An old signed token may remain valid until its own expiry, even after logout or an inactivity timeout, because there is no shared revocation list. Keep `PLAYGROUND_SESSION_SECRET` private and rotate it if compromised; rotation invalidates existing tokens.
- Usage budgets, request counters, concurrency and job state live in the memory of one server instance. They are **not global limits**, may reset, and may differ between requests sent to different instances. The UI labels the budget as approximate.
- Cancel immediately stops the browser from waiting and sends a best-effort cancellation request. A different instance may receive that request, and Vercel's Python runtime does not guarantee invocation cancellation on disconnect. A provider may continue or charge for an already submitted request. Job timeouts and process cleanup remain in place on the instance that runs the job.
- Configure Vercel Firewall rate limiting before public use; its IP counters are regional and do not replace global concurrency, session accounting, or cancellation.
- Live requests use a visitor-provided provider key. Debate uses both OpenRouter and TTS.ai; other cases use the configured provider. Limits and charges depend on the provider.

## Case-study live requests

- Autonomous Debate sends the supplied brief to OpenRouter for seven turns, then sends generated text to TTS.ai for audio. It reserves 14 instance-local units and allows up to 300 seconds; on Vercel the hosting deadline includes response time.
- Civic Chatbot sends the current message and recent conversation to the visitor's selected provider, OpenRouter or Groq. Its agency routes and information are fictional, and it does not submit reports.
- Loop Tool Agent sends a question to OpenRouter and uses a restricted arithmetic calculator, not a Python kernel. PromptForge performs a structured prompt review. WhyBuddy returns narration and visual scene prompts; its live playground flow does not produce media.
- The original saved case-study media remains available. Live audio is held in memory and uses MP3-frame timing instead of requiring a system `ffprobe` binary.

## Running behind HTTPS

Install `uv sync --locked --extra playground --extra providers`. Set `PLAYGROUND_SESSION_SECRET` to a securely generated random value shared by all instances in the same environment. Set `PLAYGROUND_PUBLIC_ORIGIN` to the exact HTTPS origin with no trailing slash. Keep the secret out of Git and logs.

```bash
uv run --locked --extra playground --extra providers \
  python -m apps.playground.backend --public --host 127.0.0.1 --port 8765
```

Public mode binds to loopback behind a trusted HTTPS reverse proxy. Apply edge request and connection limits and configure proxy/observability systems not to log authorization headers, provider keys, request or response bodies. See [Vercel deployment](VERCEL_DEPLOYMENT.md) for configuration and verification.

## Verification status

Local tests cover signed-token portability, origin checks, instance-local limits, best-effort cancellation, the public API and packaged content. Actual Vercel behavior, Firewall configuration, and live provider requests still require a controlled deployment test. The optional PostgreSQL-backed SDK workflow store is separate and remains supported.

# Public playground: setup and verification

Public mode provides anonymous, short-lived demo sessions backed by PostgreSQL. It is a deployment candidate, not an independently audited or already deployed service. Keep the default local mode for personal use.

## What public mode does

- A browser receives an opaque session token held in page memory. PostgreSQL stores only its digest and accounting metadata; session tokens, OpenRouter keys, prompts, and results are not intentionally persisted by the app. Sessions expire after 30 minutes without user activity.
- Admission, request rates and active-job limits are coordinated in PostgreSQL across instances. Default limits are 80 units per session, 120 work units per minute globally, four active jobs globally, one active job per session, and a 25-second worker deadline. Session creation and ordinary session requests also have shared rate limits. These are global protections; an anonymous visitor can start a new session, so they are not a reliable per-person quota.
- Approved operations run in separate short-lived processes. Cancellation, a disconnected client, a session end or expiry, and the job deadline stop the worker where possible and discard late results. An upstream provider may still complete and charge for a request it already received.
- Prompt Forge, CitizenAssist, Autonomous Debate, and WhyBuddy expose fixed, text-only replays. The Loop Tool Agent has a static explanation of its sequence. They do not run arbitrary code, submit reports, call a model, or serve audio/video; the local Jupyter executor remains excluded. Results remain in browser memory and can be downloaded by the visitor; the server does not retain result files.
- The model selector defaults to `openrouter/free` and can retrieve a current list of `:free` models with zero input/output token prices. No paid fallback or paid add-ons are configured for user-key requests. Provider availability and pricing can change; validate current provider terms.

## Running behind HTTPS

Install the optional dependencies from the repository:

```bash
uv sync --locked --extra playground --extra postgres --extra providers
```

Configure `PLAYGROUND_DATABASE_URL` for a dedicated PostgreSQL database and `PLAYGROUND_PUBLIC_ORIGIN` as the exact public HTTPS origin, for example `https://demo.example.com` without a trailing slash. For TCP database connections, the app requires an explicit hostname and `sslmode=verify-full`; a trusted local Unix socket is also supported. Use appropriate PostgreSQL credentials, TLS roots, permissions, and network policies. Do not put secrets in source control or command-line history.

```bash
uv run --locked --extra playground --extra postgres --extra providers \
  python -m apps.playground.backend --public --host 127.0.0.1 --port 8765
```

Public mode intentionally binds only to loopback. Place a trusted HTTPS reverse proxy on the same host or network namespace in front of it. The proxy must preserve the configured Host and browser Origin; the app does not trust forwarded client-IP headers. Prevent untrusted users from directly reaching the backend socket. Apply edge rate and connection limits, body/header limits, TLS configuration, and resource limits for the service and its child processes. Configure the proxy and observability systems **not to log Authorization, X-OpenRouter-Key, request/response bodies, or database credentials**. Disable core dumps for the parent process as well as the children. Review provider data handling and publish a privacy notice before accepting real user data.

Public mode requires POSIX process deadlines. On Linux, child workers also apply an address-space limit; use container or OS limits for the whole service. PostgreSQL stores temporary session digests and accounting rows. Expired rows are deleted periodically and on new admissions; cancellation reservations remain until their worker exits or its deadline expires. Do not use this database as durable storage for user content.

## Evidence and remaining work

Integration tests use an isolated PostgreSQL database to check session isolation and expiry, cross-instance admission limits, cancellation, and late-result rejection. The browser flow has been exercised through a local test ingress that simulated the public Host and Origin; it did not validate a real HTTPS proxy. No actual live OpenRouter credential or public deployment was tested. Run the complete CI matrix, dependency and secret scans, reverse-proxy and multi-instance deployment tests, and a security review for the actual hosting environment before accepting public traffic.

A locally present private `.env` can cause the project's release scanner to fail. Keep it out of release artifacts; do not publish or inspect its contents as part of a normal build.

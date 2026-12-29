# Optional Interactive Playground

**Version:** 0.8.0 · **Status:** Local reference implementation, not a hosted production application.

For the separate PostgreSQL-backed public mode, setup requirements, boundaries, and verification status, see [public hosting status](PUBLIC_HOSTING_STATUS.md).

## Purpose

The Pattern Library presents each category in its suggested learning order. Maintainers can edit the `patterns` list in that category's `learning_order.yaml` using the IDs from its pattern manifests. New or unlisted patterns appear after the ordered entries, sorted by name. If an order file is missing or invalid, the category falls back to name order. The ordering is a learning suggestion, not a runtime dependency between patterns.

A small optional UI makes the existing handbook and SDK more approachable. There is **no change** to the importable `applied_ai` API or case-study CLIs. Browser requests enter through a defined FastAPI boundary and can execute only named, preapproved SDK-backed examples.

## Setup

From the repository root, with Python 3.12+ and uv installed:

```bash
uv lock
uv sync --locked --group dev --extra playground --extra providers
uv run --locked python -m apps.playground.backend
```

Open **[http://127.0.0.1:8765](http://127.0.0.1:8765)**. The server binds to loopback by default. No API key, Docker, Node.js, or build step is necessary for the offline demos. Frontend assets are first-party static HTML/CSS/JS; they do not load external scripts.

Run all offline checks:

```bash
uv run --locked pytest -q
uv run --locked ruff check .
uv run --locked ruff format --check .
uv run --locked mypy src
uv run --locked python scripts/validate_patterns.py
uv run --offline --locked python scripts/run_all_patterns.py
uv run --offline --locked python scripts/run_all_case_studies.py
```



## UI navigation


| View            | Feature                                             | Source                                                 |
| --------------- | --------------------------------------------------- | ------------------------------------------------------ |
| Overview        | Status, demos, quota, architecture boundaries       | Whitelisted server registry                            |
| Pattern library | Search and filter handbook manifests                | `engineering_patterns/**/pattern.yaml` (metadata only) |
| Playground      | Run curated offline examples and fixed case-study replays                    | Existing `applied_ai.*` SDK utilities                  |


Available playground examples: provider-neutral generation; prompt-template rendering; lexical retrieval with source IDs; three-node state graph; and fixed-fixture math verification. The math example **only accepts** `Compute 17 * 23 + 9` and will reject other input, rather than claim general math accuracy. Retrieval is **lexical**, not embedding/vector retrieval.

## API boundaries


| Method | Path            | Policy                                                       |
| ------ | --------------- | ------------------------------------------------------------ |
| GET    | `/api/health`   | Minimal status only                                          |
| GET    | `/api/settings` | Authorization; returns flags and remaining quota, never keys |
| GET    | `/api/catalog`  | Authorization; read-only sanitized metadata, no file paths   |
| POST   | `/api/run`      | Authorization, input validation, allowlist, run-unit quota   |
| GET    | `/static/...`   | Only bundled frontend assets                                 |


`POST /api/run` JSON: `{"example_id":"generation", "value":"Explain RAG", "live":false}`. The response includes `result` and process-local `quota`. Inputs are at most 500 characters; response tokens on optional live generation are capped at 512. The budget leaves room for reasoning-model output before the bounded reply. The UI displays attempt counts, wall-clock sample latency, execution trace, validation outcomes and usage when available. **Missing measured cost is null, not $0.**

## Access & secrets

The server binds to `127.0.0.1` by default, and tokenless API calls are rejected for non-loopback clients. For shared-machine use or any non-loopback binding, set a secret `PLAYGROUND_TOKEN` of at least 16 random characters in your shell environment. Avoid exposing the app on a public network or placing it behind a proxy without additional TLS, authentication, per-user budgets, and request monitoring.

```bash
export PLAYGROUND_TOKEN="$(python -c 'import secrets; print(secrets.token_urlsafe(32))')"
uv run --locked python -m apps.playground.backend --host 127.0.0.1
```

Use the **Access** button to supply a token; the browser keeps it in JavaScript memory only, not in cookies, storage, or URL query strings. The server never returns provider credentials to the frontend. API write operations reject cross-origin requests, and pages set restrictive CSP and other security headers.

The workbench also has a separate **OpenRouter API key** field. With live mode enabled, enter your own key there, select `Automatic free model` or refresh the free model list, and run one of the two live-capable examples. The key is sent in a request header to this local server and is not saved by the application. The page clears the key and visible result after 30 minutes without keyboard or pointer activity and aborts its pending browser request. A request already received by the server or an external provider may continue. This browser timer is not server-side session isolation or a cancellation guarantee; do not expose this implementation publicly.

The free list is fetched from OpenRouter at request time, selecting `:free` IDs whose reported input and output token prices are zero. The server accepts only the free router or `:free` model IDs for user-key requests, with no paid fallback or paid add-ons. Model availability, rate limits, and upstream pricing may change. The app does not independently guarantee that the upstream provider will never charge; review OpenRouter's current terms and account settings.

## Live providers (explicit opt-in)

Offline mode remains available even if `.env` points at OpenRouter, OpenAI, Anthropic, Gemini, or Ollama. To authorize live generation of **only** the two supported text examples:

```bash
# .env (never commit it)
AI_LAB_PROVIDER=openrouter
AI_LAB_MODEL=nvidia/nemotron-3.5-lightning:free
OPENROUTER_API_KEY=...  # real secret

# shell environment: use a long random token
export PLAYGROUND_TOKEN="$(python -c 'import secrets; print(secrets.token_urlsafe(32))')"
export PLAYGROUND_TOKEN="$(uv run python -c 'import secrets; print(secrets.token_urlsafe(32))')"
printf %s "$PLAYGROUND_TOKEN" | pbcopy
printf 'token length: %s\n' "${#PLAYGROUND_TOKEN}"
uv run --locked python -m apps.playground.backend --allow-live

# or OPENROUTER_API_KEY is set in .env file
uv run --env-file .env --locked --extra playground python -m apps.playground.backend --allow-live
```



Use the **Access** button and enable the live toggle only after the server has started with `--allow-live`. The provider/model are read server-side from `.env`; the web client cannot change the provider endpoint, supply an arbitrary model, inspect keys, or run other arbitrary operations. Live calls may incur costs and quotas; even models with `:free` names can be unavailable or rate-limited. The server never makes live requests on page load. SDK provider-specific failures return normalized categories rather than upstream credential-bearing bodies.

**Budget limitations:** There is a process-local counter (80 execution units by default), per-request maximum 500 input characters, two concurrent handlers, and a per-attempt provider timeout. These are **not** distributed rate limits, a billing cap, or sufficient safeguards for a public multi-user service. Restart resets quotas. Requests already in flight may continue within provider timeouts. No background worker or persistent queue is shipped.

## Code execution policy

**The playground has no code-execution endpoint.** It never runs arbitrary scripts from `engineering_patterns/` or evaluates user/model Python. Generated code is *not* run inside the FastAPI worker. A future hosted execution system would require isolated sandbox workers, explicit tool policies, and per-user budgets.

## Architecture and test coverage

```text
Browser (static JS; no secrets)
    | GET catalog; POST approved examples
    v
FastAPI app (auth, same-origin checks, input contracts, quotas, concurrency)
    |
    +--> curated service.execute (explicit allowlist)
    |       +--> PromptTemplate / MockProvider / ReliableProvider
    |       +--> LexicalRetriever / StateGraph / VerificationLoop
    |       +--> optional provider factory, only after live opt-in
    |
    +--> read-only handbook metadata

NO subprocess, Docker, exec(), dynamic import, arbitrary script runner,
vector DB, secrets returned to browser, or SDK-to-UI dependency.
```

`tests/test_playground.py` covers offline execution, trace evidence, validation, catalog discovery, API status codes, access token checks, origin checks, process quotas, remote denial, and live opt-in. This is a local demo, not a third-party penetration test or production security audit.

## Definition of done

- [x] Metadata discovery API uses handbook manifests, not executed scripts.
- [x] Curated input parameters, predictable runs, traces, validation, and honest missing-cost labels.
- [x] Server-side keys, default-off live providers, process quota, concurrent execution limit.
- [x] No untrusted Python execution from the web server.
- [x] Existing SDK, CLI, patterns, and case studies unchanged.
- [ ] Optional live-provider interoperability verified with real credentials on a trusted local machine.
- [ ] Ruff, mypy, GitHub Actions and a real browser smoke check verified outside this environment.

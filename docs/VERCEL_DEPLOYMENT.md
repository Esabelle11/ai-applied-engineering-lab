# Vercel preview with Aiven PostgreSQL

The public playground can be prepared for a Vercel preview using the repository root and a dedicated Aiven PostgreSQL service. The entry point and configuration in this repository have local tests, but the Python worker processes and the complete application must still be verified on Vercel before a public launch.

## 1. Create the preview database

Create a dedicated Aiven for PostgreSQL service and database for the preview, in a region close to the Vercel function. The application connects directly with `psycopg`; it does not require an Aiven browser SDK. Obtain the service URI and the project's CA certificate from the Aiven console. Keep the URI and password private.

The database user must be able to create and modify the playground's tables and indexes and use PostgreSQL advisory locks. Use a separate preview database and restrict its network access and privileges as appropriate. Aiven Free has connection limits; this application opens short-lived connections and needs a deployed concurrency test before launch.

## 2. Configure Vercel

Import the repository into Vercel, using the **repository root** as Root Directory. The root `app.py` exposes the FastAPI application. `vercel.json` sets the function duration and instructs uv to install the locked playground, PostgreSQL and provider extras. Leave the dashboard install-command override disabled so the repository's command is used. Do not use `apps/playground` as the root: the catalog and SDK download need files elsewhere in the repository.

The install command uses `--no-editable` so the SDK is installed into the function's Python environment instead of depending on an editable-install path. Verify the function bundle on Vercel after deployment.

Add these **server-side** environment variables to the Preview environment in Vercel:

| Variable | Value |
| --- | --- |
| `PLAYGROUND_DATABASE_URL` | Aiven PostgreSQL service URI with `sslmode=verify-full` in its query parameters. |
| `PLAYGROUND_DATABASE_CA_PEM` | The complete Aiven project CA certificate, including the `BEGIN CERTIFICATE` and `END CERTIFICATE` lines. |
| `PLAYGROUND_PUBLIC_ORIGIN` | Optional for a preview using its generated Vercel URL; otherwise the exact HTTPS origin, without a trailing slash. Required for production. |

Enable Vercel's automatically exposed system environment variables. The app accepts its configured origin and the current deployment's exact `VERCEL_URL`; state-changing requests must originate from the same host they target. When `PLAYGROUND_PUBLIC_ORIGIN` is unset for a preview, its `VERCEL_URL` becomes the primary origin. Other aliases and custom domains need their own matching configuration; wildcard origins are not supported. Deployment Protection can still restrict access to generated URLs. Set secrets in Vercel, never in frontend code, Git, screenshots, or chat. The CA is materialized as a temporary file so PostgreSQL can verify the server certificate and hostname.

The function requires the repository's frontend, `engineering_patterns`, `case_studies`, `src/applied_ai`, `pyproject.toml`, `README.md` and `LICENSE`. `.vercelignore` excludes local secrets, caches and tests. Check the real deployment bundle and exercise the catalog and SDK ZIP; local packaging alone does not prove they are available on Vercel.

## 3. Verify a protected preview

Use a preview restricted to testers and a non-production database. Confirm Vercel's protection settings and verify all of the following in the deployed environment:

1. The Pattern Library, handbook examples, case-study replays, SDK source viewer and SDK ZIP work.
2. Offline examples run in the worker process, including timeout, cleanup, and explicit cancellation.
3. Separate anonymous sessions are isolated; shared limits work across instances; inactivity expires after 30 minutes and terminates active runs.
4. Disconnecting during a run stops the work. Vercel documents automatic request cancellation for Node.js, not Python, so this behavior must not be assumed. If it does not work, resolve the execution architecture or use a suitable backend host before launch.
5. OpenRouter's free-model list and a live request work with a tester's own key, and errors do not expose it. Check hosting, application and provider logging policies; do not log credentials, prompts or responses.
6. The database's TLS verification, connection usage, session cleanup, quotas and response times are acceptable under concurrent use. Review Vercel and Aiven plan limits.

Set the exact production origin and production-only database credentials separately only after the preview passes review. See [PUBLIC_HOSTING_STATUS.md](PUBLIC_HOSTING_STATUS.md) for the application's public-hosting behavior and limitations.

References: [Vercel Python runtime](https://vercel.com/docs/functions/runtimes/python), [Vercel request cancellation](https://vercel.com/docs/functions/functions-api-reference), [Vercel system environment variables](https://vercel.com/docs/environment-variables/system-environment-variables), and [Aiven TLS certificates](https://aiven.io/docs/platform/concepts/tls-ssl-certificates).

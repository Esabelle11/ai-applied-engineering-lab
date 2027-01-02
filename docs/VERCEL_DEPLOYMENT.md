# Database-free Vercel deployment

The public playground uses the repository root and does not need an Aiven database. Existing deployments continue using their old environment until a new version is deployed; do not delete an existing database until you have verified the new deployment.

## 1. Project settings

Import the repository with the **repository root** as Root Directory. Use the FastAPI preset and leave the install-command override disabled so `vercel.json` installs the locked playground and provider dependencies. Fluid compute must support the configured 300-second function duration; dashboard overrides can change this. The 300-second limit includes all execution and response time. A run approaching that limit can still time out.

Set these environment variables in Vercel:

| Variable | Value |
| --- | --- |
| `PLAYGROUND_SESSION_SECRET` | A securely generated random secret, at least 32 bytes. Use the same value for all instances of a given environment; use separate secrets for Production and Preview. |
| `PLAYGROUND_PUBLIC_ORIGIN` | The exact production HTTPS origin, without a trailing slash. For Preview it may be omitted to use the generated deployment URL. |

For example, run `python -c 'import secrets; print(secrets.token_urlsafe(32))'` locally and paste the result directly into Vercel as a sensitive environment variable. Never commit it or send it in chat. The app accepts the configured origin and the current deployment's exact Vercel URL; state-changing requests must match their target host.

After verifying a new deployment, `PLAYGROUND_DATABASE_URL` and `PLAYGROUND_DATABASE_CA_PEM` are no longer used by the playground and may be removed from Vercel. Keep the optional SDK PostgreSQL dependencies only if you use the SDK's separate durable workflow store.

## 2. Configure Vercel Firewall

In the project dashboard, open **Firewall**, add the **Rate Limit API Requests** template (or a custom rule matching paths beginning `/api/`), and choose an IP-based request limit. A starting point is 120 requests per 60 seconds per IP; use log mode first and adjust for real use, then select the rate-limit action and publish the rule. Users sharing an IP also share that limit. Vercel tracks counters per region; this is not a global quota or a cancellation mechanism. Check current plan limits and pricing before publishing changes.

## 3. Verify a controlled deployment

Check the Pattern Library, source viewer, SDK ZIP installation, all five case-study replays and simulations, visitor-provided live keys, long-running requests and browser cancellation. Check large debate audio and streaming in the actual hosting environment. Verify that environment secrets and provider keys do not appear in logs. Confirm Firewall behavior using a controlled test. Live provider requests and deployment may incur costs.

Vercel's Python runtime does not guarantee cancellation on disconnect, and a cancel request can land on a different instance. The browser discards a cancelled result, but an upstream provider may still finish or charge. Instance-local limits are approximate and are not substitutes for Firewall protection.

References: [Vercel Python runtime](https://vercel.com/docs/functions/runtimes/python), [Vercel Firewall rate limiting](https://vercel.com/docs/vercel-firewall/vercel-waf/rate-limiting), [Vercel function duration](https://vercel.com/docs/functions/configuring-functions/duration), and [Vercel request cancellation](https://vercel.com/docs/functions/functions-api-reference).

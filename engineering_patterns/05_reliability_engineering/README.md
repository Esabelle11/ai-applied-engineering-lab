# Reliability Engineering

These 14 offline examples explore how an AI application can handle failures, control load, and validate results. Each pattern can be studied on its own or combined with others. Start with error classification and bounded retries, then explore controls for persistent outages and uncertain side effects.

| Pattern | Question | Example |
| --- | --- | --- |
| [Error classification](error_classification/README.md) | What happened and is it retryable? | Classify a simulated rate limit. |
| [Timeout handling](timeout_handling/README.md) | How long should the application wait? | Apply a total deadline to a mock provider. |
| [Retry, deadline, and fallback](retry_mechanisms/README.md) | When should another attempt or fallback be tried? | Recover from a rate limit and demonstrate failover. |
| [Exponential backoff](exponential_backoff/README.md) | How should delays grow between attempts? | Compare fixed and exponential delay schedules. |
| [Jitter strategies](jitter_strategies/README.md) | How can clients avoid retrying together? | Calculate a full-jitter delay. |
| [Failure recovery](failure_recovery/README.md) | How can a transient provider error be handled? | Retry a mock provider failure. |
| [Circuit breakers](circuit_breakers/README.md) | When should calls to a failing dependency pause? | Open a circuit after a failure. |
| [Provider failover](provider_failover/README.md) | Can a different provider handle the request? | Use a named mock fallback. |
| [Graceful degradation](graceful_degradation/README.md) | What useful result remains during an outage? | Return a smaller fallback result. |
| [Rate limiting](rate_limiting/README.md) | How can request admission be controlled? | Admit a request through a local token bucket. |
| [Request queuing](request_queuing/README.md) | How can pending work be bounded and ordered? | Enqueue and drain an in-memory FIFO queue. |
| [Idempotency and deduplication](idempotency_and_deduplication/README.md) | How can a repeated action avoid duplication? | Reuse the result of a successful local action. |
| [Output validation](output_validation/README.md) | Does the result match the allowed values? | Validate a text label. |
| [Structured output recovery](structured_output_recovery/README.md) | Is structured output usable? | Decode JSON and check required keys. |

Run an individual pattern using the command in its lesson.

These utilities have different scopes. The sample queue and idempotency guard are in-memory and local to a process. A timeout does not establish whether a remote side effect happened. Check the external operation before retrying an uncertain submission, and use the destination's own idempotency guarantees when available. The structured-output example validates JSON; it does not automatically repair invalid output.

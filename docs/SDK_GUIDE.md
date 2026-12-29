# Using the Python SDK

The SDK is the importable `applied_ai` package. The playground is a separate demo application. Install the project, then import the supported names listed in [API_REFERENCE.md](API_REFERENCE.md). The package is pre-1.0; see the [compatibility policy](COMPATIBILITY.md) for its change guarantees.

| Task | Supported imports | Boundary |
| --- | --- | --- |
| Model requests | `AppliedAIClient`, `LLMRequest`, `Message`, `ProviderFactory` | Live providers need explicit configuration and authorization; provider capabilities vary. |
| Templates | `PromptTemplate` | Strict string substitution, not automatic prompt-injection prevention. |
| Document retrieval | `Document`, `LexicalRetriever` | Keyword-based local search; not semantic embeddings or a vector database. |
| Workflow graphs | `GraphNode`, `GraphSnapshot`, `StateGraph` | Sequential, bounded execution with developer-provided nodes. |
| Durable graph state | `WorkflowStore` | SQLite or PostgreSQL; see [workflow persistence](WORKFLOW_PERSISTENCE.md) for failure and recovery rules. |
| Reliability | `ReliableProvider`, `RetryPolicy` | Explicit opt-in and subject to provider timeout and error behavior. |

Other submodules include educational examples for evaluation, observability, memory and optimization. They remain experimental unless explicitly documented as supported. Test and review those APIs before relying on them for production behavior. The project does not claim that lexical retrieval independently verifies factual support or that in-memory helpers provide distributed coordination.

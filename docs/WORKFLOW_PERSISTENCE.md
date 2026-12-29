# Durable workflow snapshots

`WorkflowStore` saves `GraphSnapshot` state for an explicit developer-initiated resume. Use a trusted local path for SQLite; for shared PostgreSQL, install the optional driver with `uv sync --locked --extra postgres` and use `WorkflowStore.postgres(dsn)`. A PostgreSQL server and appropriate credentials must be provided separately.

```python
from applied_ai import GraphNode, GraphSnapshot, StateGraph, WorkflowStore

graph = StateGraph({"step": GraphNode(lambda state: ({"result": "done"}, None))}, "step")
store = WorkflowStore.sqlite("workflows.sqlite3")
store.create("example-1", "graph-v1", GraphSnapshot("step", {}))
result = store.resume("example-1", "graph-v1", graph)
print(result.data["result"])
```

Choose a unique run ID and keep the graph version stable while a run may be resumed. Register the same trusted Python node implementations in the application after restart; the store saves data and node names, not executable code. A mismatch in the supplied version is rejected. Protect stored data using the database's own access controls and retention policy; prompts and results may contain private information. Do not put API keys in workflow state.

The store marks a step as in progress before running it and saves its snapshot afterward. If an exception occurs in that interval, the run becomes `uncertain`; inspect the external operation before using `resolve_uncertain` with a reconciled snapshot. If the process dies, call `recover_interrupted` **only after verifying the previous worker has stopped**. An in-flight step becomes uncertain; the store cannot guarantee that external actions execute exactly once or undo an already sent request. Concurrent resumes are rejected. A workflow left marked running is not automatically recovered.

These APIs are separate from playground sessions. For the public playground's deployment requirements and verification status, see [public hosting status](PUBLIC_HOSTING_STATUS.md).

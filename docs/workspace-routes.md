# Local handbook routing and recall

Phases 52–53 run as independent local processes on one POSIX host. Use synthetic questions and IDs only. The directory owner can select either synthetic tenant. The tenant flag scopes recall and provides no authentication. This exercise leaves gateway, worker, HTTP, SDK and browser behavior unchanged. It does not read gateway history or demonstrate live gateway failover.

From the repository root, create a dedicated private directory. Keep the same directory for each invocation.

```sh
lab=$(mktemp -d)
python -m tools.workspace_routes --state-dir "$lab" --tenant red --thread demo 'Return my order'
python -m tools.workspace_routes --state-dir "$lab" --tenant red --thread demo 'How long?'
python -m tools.workspace_routes --state-dir "$lab" --tenant blue --thread demo 'How long?'
python -m tools.workspace_routes --state-dir "$lab" --tenant red --thread demo --fresh 'How long?'
```

Each command prints one JSON reply with an answer, source and trace. The first two answers cite Returns policy and include the 30-day limit. The last two ask for a topic. Inspect `trace.reason`, `trace.specialist`, `trace.operation` and `trace.fresh` to see why. The only available lookup is the built-in offline `handbook.lookup`. No model, external tool, approval or real order action runs.

| Reason | Behavior |
| --- | --- |
| matched | The handbook topic terms select sign-in recovery, returns policy or order tracking. Generic “order” and “orders” defer to a more specific request such as “refund”. |
| recalled | A recognized follow-up such as “How long?” or “Tell me more” retrieves the saved topic from the current handbook. |
| no-context | A follow-up has no saved topic or `--fresh` bypassed it. |
| ambiguous, unmatched, unsupported | Multiple specific topics, no matching terms or a slash command produce an uncited clarification. |

A match replaces the saved topic. Any clarification clears that scope so a later follow-up cannot silently reuse stale context. Use `--fresh` with an explicit topic to start again. Invalid inputs and busy state fail before a write.

## Local storage and limits

Use an empty owner-only directory (0700) on a trusted local filesystem. The private Workspace snapshot writer locks the directory and atomically replaces `workspace.json` (0600). The separate `routes-v1` payload stores only tenant and thread keys and the latest fixed article ID per scope. Never point this at a Workspace data directory. The checksum detects accidental changes and does not protect against the directory owner. Start with another empty directory to reset the lab while preserving evidence.

Tenants are `red` and `blue`, each with up to 50 active topics. Thread IDs use 1–64 ASCII letters, digits, underscores or hyphens. Questions allow up to 500 trimmed characters. Exit 0 includes clarifications. Exit 1 indicates storage or handbook failure, 2 invalid input or snapshot, 3 lock contention and 4 a full tenant. Wait for the local writer to finish on contention. Keep damaged state for inspection and use a new empty directory.

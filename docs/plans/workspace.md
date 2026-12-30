# Phase 46 frozen contracts

Base 30d59e23. Python 3.10+, standard library and existing MAPLE only, private development checkout. Black, isort, mypy, pytest -o addopts=. No imports between packages except as specified. No secrets in logs or storage. No third-party calls.

### Wire

Same-origin POST with Authorization Bearer key, application/json. GET /, /workspace.js, /workspace.css, /logo-light.png, /logo-dark.png are public static files. POST /state with {} returns {role,items} for that session, newest first. Roles author and reviewer. Only reviewer sees submitted and decided items, author sees all. POST /agent with RunAgentInput below is author-only. Returns text/event-stream. POST /decision with {threadId,revision,action} where action is approve or reject (reviewer), or {threadId,revision,action:"submit",draft} (author). Decisions return /state shape. Errors {"error":"invalid"|"denied"|"conflict"|"capacity"} at 400/403/409/429. Stale decisions require readback. A fresh page reauthenticates manually. No URL tokens, browser credential storage or cookies.

Item fields (all required): threadId,runId,question,draft,source,status,revision,receipt. Strings except revision (positive integer). Status draft, miss, pending, rejected or completed. Receipt empty except completed (opaque ID). Source is a plain label, empty on miss. From draft or rejected, submit edited text (1..1500 trimmed characters). Each mutation advances revision. Rejected proposals can be revised. No auto-retry or replay of actions. Items disappear on launcher exit. Run IDs and thread IDs distinct in purpose, client-generated UUIDs.

### A · Protocol

Only tools/_workspace_agui.py and tests/test_workspace_agui.py. Implement parse(body: dict[str, Any]) -> tuple[str,str,str] returning threadId,runId,question. Validate 1..64 ASCII safe IDs, one user message (id,role,content), 1..500 trimmed characters, no controls/surrogates, no executable extras. Standard empty tools,context,state,forwardedProps allowed. answer(question: str) -> tuple[str,str] returns draft text and source label from actual MAPLE lexical retrieval on fixed synthetic handbook. Include sign-in recovery, returns policy, order tracking. Verify miss with unrelated topic. events(item: dict[str, Any]) -> Iterator[bytes] generates AG-UI SSE RUN_STARTED, TEXT_MESSAGE_START, TEXT_MESSAGE_CONTENT (one or more deltas), TEXT_MESSAGE_END, RUN_FINISHED with matching IDs. No raw diagnostics. Invalid input raises ValueError. No knowledge of role or state layer. Tests include independent decoding and malformed inputs. Read spec link in ADR.

### B · State

Only tools/_workspace_state.py and tests/test_workspace_state.py. Implement Workspace() with state(role: str) -> dict[str, Any], create(role: str, thread_id: str, run_id: str, question: str, draft: str, source: str) -> dict[str, Any] returning item for SSE, decide(role: str, body: dict[str, Any]) -> dict[str, Any] returning state. Server calls parse and answer before create. Input identities already validated. Role comes only from server. Use PermissionError for denied, ValueError for invalid, module Conflict(Exception) for stale or reused IDs, OverflowError if over 50 threads. Exact duplicate create returns original immutable result, never duplicate work, including across later decisions. Isolate snapshots, serialize mutations, strict body shapes, bounded text, at most one local synthetic receipt per approved proposal. Tests include racing decisions, role and revision errors, refresh and replay. No disk or actual sending.

### C · Workspace

Only apps/maple-workspace/index.html, workspace.css, workspace.js. Dependency-free responsive UI per repository design guidance, two themes using logo-light.png (for light background) and logo-dark.png, keyboard, reduced motion, safe text. Sign in using private key POST /state, show role, refresh and sign out. Author chooses sample or types question, uses crypto.randomUUID and exactly {threadId,runId,messages:[{id,role:"user",content}],state:{},tools:[],context:[],forwardedProps:{}}. Consume SSE incrementally and validate terminal event and IDs, refresh via /state, support cited draft edit and submission. Reviewer inspects and approves or rejects exact revision. Clear sensitive content on logout, no credential persistence. Handle misses, empty, loading, error, lost response and narrow widths. Support browser flow by stable element ids: key, login (button), question, ask (button), draft (textarea), submit (button), approve, reject, refresh, logout, theme. No external resources. Parent handles browser tests.

### Verification amendment

The official client includes protocolVersion "1.0". The browser now sends this field alongside the Phase 46 request above. The parser also accepts the original example without that field.

### Integration

Parent owns private server, launcher, independent client check, browser tests, docs, qualification and review. Review workers together against this contract before publication. No deployment or merge in this phase.

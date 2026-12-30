# Phase 47 frozen private contracts

Base 706b6dd8. Python 3.10+, no new dependencies. Graphify unavailable. Local AST import graph shows tools.workspace calling _workspace_state and _workspace_agui, the latter uses maple.autonomy.retrieval. Limit changes to these private tools, browser, tests and docs. No public Core changes. Existing tests remain intact. Use PATH=/tmp/maple31/env/bin:$PATH PYTHONPATH=$PWD and pytest -o addopts=.

## Storage

Only tools/_workspace_state.py, optional tools/_workspace_store.py and tests/test_workspace_persistence.py. Workspace(directory: Path | None = None), close(), state and decide unchanged. Extend create with final optional parent: str | None = None. None creates initial run as before. Follow-up requires exact current parent run in same thread and draft or miss status. Increment revision and append prior original to history. Store history as list of {runId,question,draft,source} oldest first on author items and create result, absent or [] on first. Reviewer sees submitted question and answer only, no prior drafts. Limit 8 runs per thread and 50 threads. Exact retries return original run snapshot even after decisions. Keep Conflict and OverflowError. Deep isolate snapshots. Persist atomically before acknowledgment. Require existing owner-only private POSIX directory, exclusive use, fail closed on unsafe files, malformed data or write errors via OSError or ValueError on startup and OSError at runtime. No keys. Test restart after decisions, competing writers, corruption, atomic failure and follow-up races.

## Stream

Only tools/_workspace_agui.py and tests/test_workspace_stream.py. Preserve parse, answer, events. New parse_turn(body) returns (thread_id, run_id, question, parent_or_None) same strict one user message plus optional validated parentRunId. turn_events(item, parent) yields bytes SSE as before with RUN_STARTED, TOOL_CALL_START, TOOL_CALL_ARGS, TOOL_CALL_END, TOOL_CALL_RESULT, TEXT_MESSAGE_START, TEXT_MESSAGE_CONTENT+, TEXT_MESSAGE_END, STATE_SNAPSHOT, RUN_FINISHED. Fixed tool handbook_search. Args {}, result is source label or empty on miss. Snapshot {threadId,runId,revision,status,source} from original item. Check AG-UI schema with isolated /tmp/maple46/client/node_modules packages. Test independent decoding and ordering. No tool supplied by user.

## UI

Only apps/maple-workspace/index.html, workspace.css, workspace.js. Existing UI and test IDs preserved. Use POST /turn for initial and follow-up instead of /agent with same body plus parentRunId only on continuation. Validate new event sequence above, matching IDs and snapshot, display lookup and history. Shared state comes via /state after stream. Follow-up via #followup input and #continue button for author draft or miss below 8 runs. No silent loss of edits. GET /mode public JSON {persistent:boolean} for accurate footer. Authenticated POST /metrics {} returns {requests:number,errors:number,lookups:number} current session counts, show in #metrics. Preserve stale handling, signout clearing, accessibility, themes. Parent adapts browser intercept path and owns test.

## Integration

Parent implements listener, launcher --store DIRECTORY, Observe, HTTP, browser tests, independent official client check, docs and verification. Test real process kill and restart. Keep controls private. No automatic merge.

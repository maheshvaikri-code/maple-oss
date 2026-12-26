# HTTP request contracts · Phase 3

Use UTF-8 JSON objects for commands. Send one Content-Length in ASCII decimal bytes and one Content-Type of `application/json`. The Python servers reject Content-Encoding, Transfer-Encoding and Expect for JSON requests. Avoid duplicate headers and never send credentials in the URL. Authentication, origin checks or quota limits can reject a request before JSON processing.

| Service | Maximum bytes | Depth | Invalid JSON | Unsupported media | Oversize | Error value |
|---|---:|---:|---:|---:|---:|---|
| Local RunServer | 1 MiB by default | 64 | 400 | 400 | 413 | error.errorType |
| [EnterpriseRunServer](enterprise-identity.md) | 1 MiB by default | 64 | 400 | 400 | 413 | error.errorType |
| [Graph Designer](graph-designer.md) | 512 KiB | 64 | 400 | 400 | 400 | error string |
| [Web pilot](../apps/maple-web/CONNECTED.md) | 16 KiB | 32 | 400 | 415 | 413 | error.code |
| [Web platform](../apps/maple-web/PLATFORM.md) | 16 KiB | 32 | 400 | 415 | 413 | error.code |

These are normal JSON command responses with otherwise valid framing. Transport failures can interrupt a response. The RunServers take max_body_bytes from the host. Designer accepts up to six length digits, Web ten and RunServer twelve. Web requires the literal media type. Other listeners also accept a UTF-8 charset parameter. The root object is depth zero. Duplicate names after unescaping, non-finite numbers, overflow to infinity, invalid UTF-8 and unpaired surrogates are rejected at any level.

The [shared parser](../maple/_http_contract.py) checks input. Each listener retains its existing error representation. Malformed requests must be corrected before resubmission. A timeout or missing response does not establish whether an operation ran. Check the operation record before retrying a mutation.

## Enterprise POST routes

The [field table](../maple/autonomy/_request_fields.py) rejects missing required fields, extra fields and incompatible top-level types before final admission. The authenticated reviewer supplies actor_id implicitly on respond, reject and continue. A matching explicit ID is accepted. A conflicting ID or attempted edit during approval is forbidden. Approval decisions accept a boolean only. To change arguments submit a new request. Local RunServer retains legacy extension handling and allows no body for agent resume and cancel. Send an empty object for those enterprise operations.

| POST path | Required after actor binding | Optional |
|---|---|---|
| `/v1/workflows/{id}/runs` | state | run_id |
| `/v1/workflows/{id}/runs/{run_id}/resume` | — | value |
| `/v1/agents/{id}/runs` | task | context, session_id, run_id, idempotency_key |
| `/v1/agent-routes/runs` | capability, task | context, session_id, run_id, idempotency_key |
| `/v1/agents/{id}/runs/{run_id}/restore` | checkpoint | expected_version |
| `/v1/agents/{id}/runs/{run_id}/resume` | — | — |
| `/v1/agents/{id}/runs/{run_id}/cancel` | — | — |
| `/v1/events` | event_type, payload | run_id |
| `/v1/events/batch` | events | source_id |
| `/v1/tasks` | task_type | payload, priority, requirements, timeout_seconds, max_retries, metadata |
| `/v1/tasks/claim-next` | assigned_agent | capabilities |
| `/v1/tasks/{id}/claim` | assigned_agent | — |
| `/v1/tasks/{id}/start` | assigned_agent | — |
| `/v1/tasks/{id}/heartbeat` | assigned_agent | — |
| `/v1/tasks/{id}/retry` | assigned_agent | — |
| `/v1/tasks/{id}/cancel` | assigned_agent | — |
| `/v1/tasks/{id}/complete` | assigned_agent | result |
| `/v1/tasks/{id}/fail` | assigned_agent, error | — |
| `/v1/approvals/notifications` | notification | — |
| `/v1/approvals/{id}/decide` | approved | — |
| `/v1/interactions/notifications` | notification | — |
| `/v1/interactions/{id}/respond` | actor_id, response | — |
| `/v1/interactions/{id}/reject` | actor_id | reason |
| `/v1/interactions/{id}/continue` | actor_id, prompt, input_schema | — |
| `/v1/interactions/{id}/consume` | — | — |
| `/v1/handoffs` | record | — |
| `/v1/handoffs/{id}/accept` | target_agent_id | — |
| `/v1/handoffs/{id}/complete` | target_agent_id, target_goal_id | result |
| `/v1/handoffs/{id}/fail` | target_agent_id, error_type | — |

Task payloads, state, context, metadata, checkpoints, notifications, records and input schemas are objects. Capabilities and requirements are string lists. Priority, retries, timeouts and versions are integers. Event batches are arrays and retain the existing per-item success and error behavior. A batch can partially succeed. Event payloads, task results, human responses and workflow resume values can carry arbitrary JSON subject to domain checks. Handoff results use an object or null. The route handlers own semantic checks such as allowed identifiers, application schemas, ranges and state transitions. Admission records describe attempts, not guaranteed completion.

The Web pilot supports custom dispatch. The handler owns operation-specific fields, while the shared parser checks the JSON boundary. Designer still applies its operation and role checks in Studio. These contracts apply to incoming HTTP commands only. Token verification, event codecs, broker traffic and signed documents retain their own parsers.

## Verify a change

With the development and security extras installed, use a clean checkout. All listeners in this test run bind to loopback and use synthetic sessions.

```sh
python -m pytest -q -o addopts= --junitxml=contracts.xml tests/test_http_contract.py tests/test_request_contracts.py tests/autonomy/test_request_fields.py
python tools/check_test_evidence.py contracts contracts.xml
```

The [network suite](../tests/test_request_contracts.py) runs each body corpus against both RunServers, Designer and both Web gateways. It exercises the byte limit and the first byte over it. The [CI step](../.github/workflows/ci.yml) requires every named surface and rejects skipped evidence. See [ADR 221](adr/221-request-contracts.md) for the compatibility boundary.

# 259 · Private Workspace interaction boundary

Accepted for Phase 46. One private loopback process owns one synthetic workspace. Separate random bearer keys select the author and reviewer. The host keeps all draft, decision and receipt state in bounded memory. Private, ephemeral roles permit exercising review but the launcher operator can see both keys. Never treat this as independent production identity.

Use an optional AG-UI HTTP event producer for the draft step. Browser edits and decisions use separate same-origin host controls. A completed stream means the assistant finished its response. Only a matching human decision records an offline receipt. A truncated stream requires state lookup. Do not treat disconnect, correlation or tool output as authority. No client-supplied code, tools or remote resources. Discard all state at shutdown. See the [1.0 spec](https://docs.ag-ui.com/spec/1.0) and [SSE binding](https://docs.ag-ui.com/spec/1.0/basic/transports/http-sse).

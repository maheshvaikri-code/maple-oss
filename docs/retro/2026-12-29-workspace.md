# Phase 46 retrospective · 2026-12-29

The private Workspace preview brought one support question through MAPLE retrieval, a streamed reply and a separately keyed review. The [scope review](../reviews/workspace-scope.md) and [verification record](../qa/workspace.md) document the local gates. Nothing was published.

## What worked

Testing the official client exposed its version field before the integration was declared usable. The AG-UI stream ends at the assistant reply. The host alone owns decisions, so losing a reply never grants approval. The lost-acknowledgment browser test checks the actual number of approval requests.

## Failures and prevention

- Some denied requests reset before the client observed EOF. The host rejected the request before reading its body, the socket could close with unread bytes, and readers relied on connection closure for JSON boundaries. The original framing assumption came from the streaming path. Explicit lengths now delimit JSON responses. Keep the black-box negative cases in the application lane.
- The first browser test protected the submitted revision but missed lost edits. It used one author, so it never had a divergent local copy. On refresh the client treated server state as the only text worth retaining. A local edit shared the editor with the submitted version and the cleanup rule dropped the losing copy. The controller now preserves the last divergent edit separately. The browser lane runs two authors against one revision and checks both isolation and sign-out.

## Follow-up

Keep two-tab cases in the review checklist for future editors. Exercise official SDK clients against each proposed expansion before changing the supported subset. Production identity, durable state and real delivery need their own authorization and recovery design. No repository-wide doctrine changes were made.

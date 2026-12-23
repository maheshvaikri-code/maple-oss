# Recovering requests after a disconnect

The opt-in v1 exchange stores a request and its single reply in PostgreSQL.
Each operation opens a fresh transaction. Polling works without a broker,
notification, or a running sender. Existing Agent routing stays unchanged.

## Install and grant

Use the durable driver on Python 3.11+ and PostgreSQL READ COMMITTED.
Given an owner Database and two existing, distinct login configurations
`sender_db` and `recipient_db`, run this once as the schema owner. Repeat
the grants after adding the module to an existing installation so participants
can execute its new function.

```python
from maple.durable.exchange import Exchange, install_exchange

owner.install()
install_exchange(owner)
for login in (sender_db.user, recipient_db.user):
    owner.grant(login, "review", "worker", "continuity_mail")
```

Use dedicated logins. Keep owner credentials separate. Only grant trusted
participants permission to send requests to each other. Never recycle
login names while their records exist. Every operation checks the caller's
workspace grant using PostgreSQL session_user and holds it through commit.
Submit also checks recipient access, including on replay. A committed
grant removal blocks that login's next operation. Previously delivered
requests remain visible to their recipient, and the sender can still look
up an existing receipt if the recipient loses access.

## Submit, poll and recover

In an empty example workspace, these steps can run in separate processes.
Keep the key, target and payload durably available to the sender before
submission.

```python
sender = Exchange(sender_db, "review")
rid = sender.submit("job:1", recipient_db.user, {"x": 1})

recipient = Exchange(recipient_db, "review")
for request in recipient.pending():
    recipient.reply(request.request_id, {"y": request.payload["x"] + 1})

sender = Exchange(sender_db, "review")
rid = sender.submit("job:1", recipient_db.user, {"x": 1})
receipt = sender.status(rid)
assert receipt.replied and receipt.result == {"y": 2}
```

- `submit` returns a lowercase, hyphenated UUIDv4 string. Keys are scoped by workspace and sender.
  Use 1–128 ASCII letters, digits, or characters from `_.:-`. Workspaces
  accept 1–100 ASCII letters, digits, underscores or hyphens. Recipients
  follow Database.grant login rules.
- `pending()` returns a tuple of up to 32 Request snapshots ordered by
  creation time and ID. Each holds request_id, sender and payload. Only
  the recipient can read or reply. Validate the sender and payload before
  acting. Reply to drain the page, then poll again. Unresolved requests
  can block later pages. Polling acquires no exclusive processing rights.
- `reply` returns None. Identical retries are safe. Only the first committed
  result wins. A JSON null reply is final.
- `status` returns a sender-only Status. Use replied to distinguish a
  pending request from a completed request whose result is None.

## Recovery limits

After a timeout, disconnect or COMMIT_UNCONFIRMED, repeat the exact submit
to recover the ID, or the exact reply to confirm the stored result. Budget
retries and back off. The database client uses an 8-second statement
timeout and a 3-second lock timeout. Reconcile external actions separately
using the request ID. Concurrent readers may act on the same request.

DurableError.code reports KEY_CONFLICT for changed payloads or another
authorized target and REPLY_CONFLICT for changed replies. Equality follows
PostgreSQL JSONB semantics. INVALID_JSON covers invalid values and bounds
including 65,536 UTF-8 bytes before and after JSONB normalization and depth
32. INVALID_OPERATION covers malformed identifiers. FORBIDDEN masks absent
or inaccessible requests. UNTRUSTED_SCHEMA indicates an installer ownership
failure. Correct input or permissions before retrying these errors.

This development increment retains all rows, without quotas, automatic
expiry or external-effect recovery. Restrict database and backup access,
disable body logging and monitor storage. To roll back, stop new submissions,
drain existing work and retain the schema and compatible reader for recovery.

Reserve `continuity_mail` exclusively for the exchange. Do not reuse it
as a workflow task capability. Acknowledgment is scoped to the current
authority. This module offers no guarantee that an acknowledged request
or reply will survive failover to another host.

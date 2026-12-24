# Limit pending exchange requests by workspace

This private preview lets the schema owner cap the total unanswered requests
across **all** senders and recipients in one workspace. The default is
unlimited. The cap controls backlog. Completed receipts and payloads remain
in PostgreSQL, so plan storage separately.

## Enable or change a limit

Use the existing trusted owner connection. On upgrade, drain old exchange
transactions before reinstalling the function. On a fresh deployment, run
`owner.install()` first and grant participants access after installation.

```python
from maple.durable.exchange import install_exchange, _set_pending_limit

install_exchange(owner)
_set_pending_limit(owner, "lab", 100)
```

Choose an integer from 1 through 2,147,483,647. Reinstalling preserves limits,
grants and requests. Lowering the cap below the current backlog leaves every
request intact. New work waits for the backlog to fall below the cap.
To restore unlimited admission, call `_set_pending_limit(owner, "lab", None)`.
Keep the upgraded SQL function installed. Replacing it with the old version
would bypass all limits.

## Handle a full workspace

A new submission that exceeds capacity raises `DurableError` with code
`MAILBOX_FULL`. PostgreSQL rolls back the insert. Retry with the same key
and payload after a recipient replies. A committed reply, including JSON
null, releases one slot. Repeating the reply releases no additional slots.

Authorized identical submissions recover their original request ID even
at capacity. Reusing a key with a different recipient or payload still
raises `KEY_CONFLICT`. Participant grants remain mandatory.

## Concurrency

The SQL function checks grants and resolves duplicate keys before checking
capacity. A private row per workspace coordinates configuration with new
submissions. Unlimited workspaces share a lock after initialization. Limited
workspaces write a new row version and check for a pending request past the
cap, including the tentative insert. The query can use the existing partial
index on pending mail. Its cost grows with the backlog.

Use the default READ COMMITTED isolation for normal calls. Under REPEATABLE
READ or SERIALIZABLE, PostgreSQL can abort a stale transaction with SQLSTATE
`40001`. Restart that entire transaction with the original submission key.
The Python adapter reports database failures generically as `DATABASE_ERROR`,
which can have other causes. Check server diagnostics before retrying.

## Verify recovery evidence

Upgrade the exchange before the first capture with this inventory reader. The
trusted inventory reader needs direct read access to `maple_v1.mail_limits`.
Keep this access separate from participant grants. A configured limit adds
one entry to the existing `capacity` category. Changing only its value changes
the digest even when the count stays constant. Unlimited workspaces contribute
no limit entry, preserving their previous counts and digests.

# Resume a conversation and its shared facts

Use `SharedContext` for synthetic data in a trusted workspace. After
`Database.install()` and `install_coordination(db)`, grant both database
logins the worker capability `coordination` in that workspace. No additional
installation is required. Given two configured database clients and a
fresh session name, either login can pick up where the other left off.

```python
from maple.durable.context import SharedContext
from maple.durable.coordination import Coordination

a = SharedContext(Coordination(first_db, "lab"), "demo")
a.append("one", "user", "Hello", expected=0)
a.remember("topic", {"id": 1}, expected=0)

b = SharedContext(Coordination(second_db, "lab"), "demo")
history = b.read()
assert history.value == [{"turn_id": "one", "role": "user", "text": "Hello"}]
assert b.recall("topic").value == {"id": 1}
b.append("two", "assistant", "Hi", expected=history.version)
```

Each successful write returns a detached `Entry` with version, JSON value
and owner `None`. Reads return the latest entry or `None` for an unused key.
The transcript and each fact have independent versions and commit separately.
Use zero for creation and the observed integer version for an edit.
After `STALE_VERSION`, read and reconcile before editing. For an uncertain
fact write, check the fact before deciding whether to resubmit.

Keep a stable turn ID across retries. Reusing it with identical role and
text returns the latest transcript even after later appends. Changing either
raises `TURN_CONFLICT`. If two writers race, the loser checks once for
the committed turn. A different turn requires reconciliation.

## Bounds and trust

Errors use `DurableError.code`. Names, fact keys and turn IDs must match
`[A-Za-z0-9_-]{1,48}` (`INVALID_IDENTIFIER`). Roles are `user` or `assistant`.
Text must be nonblank UTF-8 without NUL, at most 8,192 bytes (`INVALID_TURN`).
Versions must be integers from zero through 2⁶³ − 1 (`INVALID_VERSION`).
At 128 turns or when the next JSON snapshot would exceed 65,536 bytes,
`CONTEXT_FULL` preserves history. Start a new named session explicitly.
Each fact uses Coordination's JSON limits including 65,536 bytes and
depth 32 (`INVALID_JSON`).

Missing workspace permission raises `FORBIDDEN`. Reserve the `ctx1:` prefix
for this API. Any coordination writer can directly change those keys.
Malformed transcripts raise `INVALID_CONTEXT`. Treat text and role labels
as untrusted data. Keep private messages and credentials out of shared facts
and transcripts. Each append stores another full snapshot. Prior versions
remain in storage and backups. There is no automatic purge, workspace quota
or redaction. To pause use, stop writers and retain the matching reader.

# M4 verification against AgentInbox revision 3

**QA Engineer · 2026-12-23 · PASS for the local adapter exchange**

Tested the working tree over `29df717` using Python 3.12.16 and a temporary
four-process driver. Two runs used independent, initially empty directories.
All seven extracted Python files compared byte-for-byte equal to their ZIP
members after execution. The driver used the unmodified revision 3 SQLite
implementation. It supplied configured peer identities directly, without
opening sockets. HTTP, TLS, authentication and crash atomicity of an
application's host transaction remain outside this check.

## Procedure

1. Create a revision 3 site at autonetes.ai with a local harabot mailbox.
   Build a native task from research#aroora.ai containing a Unicode packet.
   Save its native bytes, exported peer bytes and adapter rows as JSON.
   Commit `peers.accept` and discard its receipt.
2. In a fresh interpreter, load the saved native bytes and JSON rows, require
   identical export bytes and redeliver. Check that a changed body with the
   same ID raises 409 and only one item exists with its packet intact.
   Complete it with `inbox.insert(done=True)` and save `peers.envelope` plus
   the retry receipt for deferred delivery.
3. Restart. Reject a result addressed to another requester without changing
   the mapping. Import the real result, then the late receipt. Run
   `validate_response` on both against the original task, check the exact
   requester and packet, and require byte-identical exports.
4. Restart and replay both messages against persisted rows. Check both native
   encodings and the mapping count. Then originate a separate task with
   `inbox.insert`, reload the mapping, export a native result and commit it
   via `peers.accept`. Check the original item's result pointer, return
   recipient, parent row and total count of four items for two exchanges.

## Output

```text
Python 3.12.16
1 revision 3 committed the task, receipt dropped
2 restart, identical task bytes, inbox items=1, changed duplicate=409, result queued
3 restart, unrelated result rejected, TASK_RESULT validated for research#aroora.ai, late ACK=DELIVERED
4 restart, result and receipt replay byte-stable, mapping rows=2
reverse task, native result linked to original revision 3 row, recipient=harabot||autonetes.ai
7 Python files identical to ZIP
```

The separate adapter suite emitted a pytest-asyncio deprecation warning
about the unset fixture loop scope. Its final lines were

```text
$ python -m pytest -o addopts= -p no:cacheprovider -q tests/mailbox/test_legacy.py
............................                                             [100%]
28 passed in 0.02s
```

## SHA-256 of inputs and candidate

```text
1a8073082e60ec0cda8f57617f2dbc590725e3f5a234d36a9590e8950adc50de  AgentInbox.zip
00c398240663ab0f2125d8b15504fa69e90138d7de69579a183c050b7d80fa9f  MAPLE-AgentInbox-Examples.json
bd5497c6ad20fd18deed734f05501b8d08acabf63c757980e467f2873c6ee621  MAPLE-AgentInbox-Protocol-Decisions.md
f34a7a49e828ff4a356f621d31140e40fdefd8be32e5cb124e93e6b725f3a9b0  MAPLE-Core-AgentInbox.md
7c5c35bd7d5057eb34cef2eeac4e294c7a629e426337f24cda7f8e639714ea41  maple/core/mailbox/legacy.py
64fbd3795916b083c53e87f5100096a65b67b96941a58268ce5b2dbf31250807  maple/core/mailbox/profile.py
e56405eaa8945955d65393b1dbae57c937c0665f358eaf57f46a72147bccf0ab  maple/core/mailbox/types.py
```

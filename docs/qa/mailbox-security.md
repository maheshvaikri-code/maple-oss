# Mailbox G5 security review

**Pass for the optional protocol**, December 23, 2026. Reviewed changes from
f7a2f8b through the working tree including the guide and note-handling fix,
excluding README.md. This review covers the mailbox brief and the December 23
decisions. It makes no claim about a deployed transport or either application.

## Findings and boundaries

- **Resolved before sign-off.** Nested privateNotes fields originally survived
  both ContextPacket construction and legacy local request encoding. Verified
  the shared recursive check and the new regression cases for data, reference
  descriptors, legacy requests and both peer directions. Hosts must still
  select authorized content. Arbitrary text can contain private information
  under any key.
- Peer identity, permitted sender, local recipient and both gateways must come
  from host configuration and authenticated transport. Native decisions check
  these before duplicate handling. Legacy import checks domains and the host
  authorizes individual mailboxes before committing the working snapshot.
- Malformed wire inputs encounter byte limits, strict JSON, shape and
  correlation checks. No execution, reference retrieval, database access or
  logging was introduced. Hosts must bound bodies before buffering.
- Receipts require the stored parent and matching route. Legacy receipts
  also bind ID, recipient, peer and delivery status. Completion requires the
  assigned mailbox's result. Hosts serialize persistence, retain unique keys,
  commit before ACK and prevent a late failure from downgrading delivery.

## Offline evidence

Ran `python -B -m pytest -q -o addopts='' -p no:cacheprovider tests/mailbox`,
a pattern scan of the outgoing patches, working changes and untracked files
for common credential formats, and `python -m pip check`.

```text
185 passed in 0.07s
outgoing secret pattern matches 0
diff secret pattern matches 0
untracked secret pattern matches 0
No broken requirements found.
```

`bandit -r maple/core/mailbox` reported

```text
Code scanned:
	Total lines of code: 860
	Total lines skipped (#nosec): 0
	Total potential issues skipped due to specifically being disabled (e.g., #nosec BXXX): 0

Run metrics:
	Total issues (by severity):
		Undefined: 0
		Low: 0
		Medium: 0
		High: 0
```

The project and build dependency declarations match f7a2f8b. Checked the
installed Python 3.12 default runtime dependency tree with pip-audit's
PyPIService using only previously cached PyPI responses. Empty lists mean
no active advisory IDs in that snapshot. No live feed refresh or optional
extras audit was performed.

```text
python-dateutil 4.0.0 []
tzdata 2026.6 []
pydantic 2.14.4 []
typing-inspection 0.4.5 []
typing-extensions 4.16.0 []
pydantic-core 2.50.5 []
annotated-types 0.8.0 []
websockets 17.4 []
cryptography 51.0.1 []
cffi 2.1.1 []
pycparser 3.12 []
asyncio-mqtt 0.16.2 []
paho-mqtt 2.2.0 []
```

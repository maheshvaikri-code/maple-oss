# G4 review · Persistent retrieval lifecycle

Code Reviewer · 2026-12-28 · `9a7e01d3..ec16869b`
[Brief](../briefs/retrieval-lifecycle.md) · [Plan](../plans/retrieval-lifecycle.md) · [ADR 252](../adr/252-retrieval-lifecycle.md)

## Initial decision

**Return to G3.** One blocker affects deletion and recovery.

| Severity | Location | Finding | Resolution |
| --- | --- | --- | --- |
| BLOCKER | `maple/autonomy/_corpus.py:181–200` | The digest checks table values. A damaged primary key index can still pass pinned open. SQLite then inserts a tombstone alongside the live row during deletion and acknowledges success. The original text and grant remain, and subsequent reads fail. | Fixed in `dbc25c4c`. Original recommendation was to require a clean SQLite `PRAGMA integrity_check(1)` in the transaction before accepting the snapshot or writing. Add a regression covering pinned open, deletion and unchanged file bytes after refusal. |

## Evidence

With a fresh private temporary path `p`, this local probe changes one byte in the index copy of a synthetic key.

```python
c = Corpus(p, 'a', 'b', create=True)
c.put("docXYZ", "test", ("r",), 5, 1, 0)
pin = c.digest()
b = p.read_bytes()
i = b.rindex(b'docXYZ')
p.write_bytes(b[:i] + b'e' + b[i+1:])
with closing(sqlite3.connect(p)) as db:
    print(db.execute('pragma integrity_check(1)').fetchall())
c = Corpus(p, 'a', 'b', expected=pin)
print(c.digest() == pin)
c.delete("docXYZ", 2, 1)
with closing(sqlite3.connect(p)) as db:
    print(db.execute('select * from documents not indexed').fetchall())
```

```text
[('row 1 missing from index sqlite_autoindex_documents_1',)]
True
[('docXYZ', 1, 'test', 'r', 5), ('docXYZ', 2, '', '', 0)]
```

Focused tests on the reviewed revision

```text
$ python -m pytest -q tests/autonomy/test_{corpus,corpus_recovery,scoped_search}.py tests/test_retrieval_lifecycle.py | tail -10
============================== 75 passed in 5.24s ==============================
```

## Scope

The diff keeps the existing retrievers and exports intact. I checked grant replacement, scope binding, ordering of authorization and ranking, clock and expiry boundaries, writer serialization, crash rollback, pin handling and the aggregate trial output under optimized Python. The accompanying operator guide covers the trust assumptions, in-flight reads, backup retention and withdrawal. No other findings.

## Final decision · G4 pass at `dbc25c4c`

The transaction checks SQLite integrity before loading state or applying a timed change. Eight regression cases check refusal and unchanged bytes. I repeated the same index damage above and checked each refusal independently against the damaged file.

```text
[('row 1 missing from index sqlite_autoindex_documents_1',)]
pinned open corpus integrity mismatch unchanged True
digest corpus integrity mismatch unchanged True
delete corpus integrity mismatch unchanged True

$ python -m pytest -q --no-cov tests/autonomy/test_{corpus,corpus_recovery,scoped_search}.py tests/test_retrieval_lifecycle.py | tail -2
============================== 83 passed in 1.05s ==============================
```

No open findings. Proceed to G5.

## Final decision · G4 pass at `b4cd3fc2`

No new findings. The failure path writes fixed bytes directly to the standard error buffer. The optimized subprocess tests retain exact byte comparisons and add UTF-16. I also ran the invalid argument case on POSIX with `sys.stderr.reconfigure` forcing CRLF translation under each encoding. The output below shows encoding, exit code, stdout and stderr. Native Windows verification remains with CI.

```text
utf-8 1 b'' b'Retrieval lifecycle failed\n'
utf-16 1 b'' b'Retrieval lifecycle failed\n'

$ python -m pytest -q --no-cov tests/test_retrieval_lifecycle.py | tail -2
============================== 9 passed in 1.31s ===============================
```

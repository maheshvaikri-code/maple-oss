# Phase 40 independent QA

**G5 QA decision — PASS for the focused local scope.** On 2026-12-28 I tested 9a7e01d3..dbc25c4c7a1779d9d53d17ad44668cd0348f959c on Darwin arm64 with Python 3.12.16 against the [brief](../briefs/retrieval-lifecycle.md), [plan](../plans/retrieval-lifecycle.md) and [ADR 252](../adr/252-retrieval-lifecycle.md). No blocking findings. Security review, full regression and release qualification are separate.

## Acceptance evidence

| Brief | Executed checks | Result |
| --- | --- | --- |
| 1 | Three scopes reused one key. Search tests inspected inputs to the index and ranked only visible rows. | Passed. Denied and revoked readers had no unauthorized hits. |
| 2 | Replacement, deadline, deletion, terminal capacity, competing revisions, interrupted delete, malformed values and changed file permissions | Passed. One competing revision won. Interrupted deletion preserved grants and watermark. |
| 3 | Changed records, missing metadata, unexpected schema, stale backup and current pinned copy | Passed. Damage blocked disclosure and writes. Recovery preserved one survivor and rejected resurrection. |
| 4 | Standard and optimized trial, unexpected argument, simulated failure and existing retrieval regressions | Passed. The CLI returned aggregate JSON on success and generic failure on invalid input. Existing retrievers and exports were unchanged in the diff. |

## Local execution

Ran twice with the temporary environment on PATH and the checkout on PYTHONPATH. Both runs emitted a pytest-asyncio deprecation warning about unset asyncio_default_fixture_loop_scope. Summary lines follow.

~~~sh
python -m pytest -o addopts='' -q -p no:cacheprovider tests/autonomy/test_{corpus,corpus_recovery,scoped_search,retrieval}.py tests/test_retrieval_lifecycle.py
~~~

~~~text
178 passed in 1.25s
178 passed in 1.25s
~~~

~~~console
$ python -m tools.retrieval_lifecycle
{"passed":true,"restored_documents":1,"scopes":3}
$ python -O -m tools.retrieval_lifecycle
{"passed":true,"restored_documents":1,"scopes":3}
$ python -m tools.retrieval_lifecycle unexpected; echo "args exit=$?"
Retrieval lifecycle failed
args exit=1
~~~

On the earlier ec16869b build, an additional temporary-file Python probe used a Unicode filename containing question mark and hash. It paired key lengths 63–65 with 31–33 readers, separately varied UTF-8 document lengths 8191–8193 and query lengths 1023–1025, and requested 0, 1, 19, 20 and 21 results. Each rejection left file bytes unchanged. A denied reader advanced the clock to 49. The resulting trusted pin rejected the earlier copy. A fresh copy opened with that pin showed three authorized rows at 49 and zero at 50 and 51.

~~~text
boundary triplets and rejected writes OK
read-only watermark change invalidates old copy; restored expiry 49/50/51 OK
~~~

## Index integrity recheck

**PASS at dbc25c4c.** Both focused runs above include all eight damage cases. Creation, reopen, pinned recovery, digest, visibility, deletion, replacement and expiry sweep all rejected the damaged file without changing its bytes. I also ran a separate search probe with three readable rows. After confirming three hits, I changed the middle key in the SQLite index from key2 to key4. Search failed with a generic error and preserved the damaged file byte for byte.

~~~text
scoped search unavailable
three-row index damage blocked search without modifying file
~~~

## Windows newline regression recheck

**PASS for local G5 at b4cd3fc248db4d31577a94e1326be9a3e478b309.** I repeated the focused command above twice on Darwin arm64. The updated subprocess tests check exact bytes under UTF-8 and UTF-16. In a separate probe I set os.name to nt and wrapped stderr in a TextIOWrapper configured to translate LF to CRLF. The prior print call reproduced CRLF with both encodings. The revised command returned 1 and emitted exactly one LF-terminated byte string in both cases. Native Windows execution remains a separate CI check.

~~~text
180 passed in 1.88s
180 passed in 1.85s
utf-8 CRLF control confirmed, simulated nt result: b'Retrieval lifecycle failed\n'
utf-16 CRLF control confirmed, simulated nt result: b'Retrieval lifecycle failed\n'
~~~

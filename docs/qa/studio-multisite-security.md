# Phase 24 security review

**G5 pass for the trusted disposable local drill only.** Reviewed `49f76d4..aea08b3` against the [brief](../briefs/studio-multisite.md) and [ADR 242](../adr/242-studio-multisite.md). No blocking findings in that scope. Physical execution, external scripts and production remain outside this sign-off.

## Trust boundaries

- The main risks are two writers, repeated promotion after interruption and acceptance of obsolete work. The witness restricts identifiers to lowercase hex, checks directory ownership and mode, locks the directory and exclusively creates a private record relative to its descriptor. File and directory sync precede callbacks. Only literal success advances the handoff. The journal records fixed step names and suppresses callback exception details.
- The supervisor generates both exercise and approval for simulation. Local cleanup can remove the journal when the disposable pair stops. A physical exercise needs a persistent protected witness, fresh independently authenticated authorization, verified storage and restart fencing, and a separate readback. Treat uncertain promotion as spent. Investigate before any new authorization.
- A synchronous sender label, shared system identifier, replay position and state parity alone cannot establish an exact remote endpoint. The local supervisor controls both private sockets and generated directories. A site controller must independently bind the actual processes, transport, source and destination. Keep writes frozen through verification.
- SQL uses fixed queries and bound values. The history read uses a server-derived timeline and a length limit. The five-table aggregate and child pipe buffers assume a small fixed trusted fixture. The archive pin checks for changes after packaging and assumes a trusted checkout and interpreter. Child launch uses fixed arguments, isolation, an empty environment and a timeout. The credential travels through stdin and stays out of the summary. Recovery checks owner, reservation, credential generation, audit and stale settlement.

## Independent local evidence

Ran `python tools/check_secrets.py --base "$(git rev-parse 49f76d4)"`, `git status --short` (empty before this report), `python -m pip check` and `python -m pytest -q -o addopts= -p no:cacheprovider tests/test_studio_handoff.py` in the sibling checkout's virtual environment.

~~~text
Secret scan clean across 5 commit(s).
No broken requirements found.
..........................                                               [100%]
26 passed in 0.09s
~~~

The initial default pytest invocation reported a shared coverage database error. The isolated test invocation above excluded coverage and emitted a pytest-asyncio configuration deprecation warning. No coverage claim or database execution in this review.

No dependencies changed. Offline audit of the previous lab versions against cached pip-audit PyPI responses returned these non-withdrawn advisory IDs. The test environment lacked pg8000. These results cover the listed versions only, without a live advisory refresh or confirmation of site installations.

~~~text
pg8000 1.31.8 []
scramp 1.5.0 []
python-dateutil 4.0.0 []
asn1crypto 1.5.1 []
cryptography 51.0.1 []
cffi 2.1.1 []
pycparser 3.12 []
~~~

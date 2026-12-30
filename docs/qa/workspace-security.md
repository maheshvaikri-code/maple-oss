# Phase 46 · G5 security review

**Local sign-off for 30d59e23..e9653e62** against the Workspace brief, frozen contracts and ADR 259. No critical, high, medium or low findings for the private synthetic preview. Hosted dependency auditing remains outstanding before release.

## Scope and controls

- The launcher operator receives both random keys on stdout. Keep that terminal private and exclude launcher output from logs. The two capabilities separate roles inside a trusted checkout. They provide no assurance of separate human identities.
- The listener binds IPv4 loopback. It checks Host, browser origin and fetch metadata, compares a single bearer value using `compare_digest`, and derives the role for every POST. Public reads use an exact asset map. Inputs cannot select files, commands, remote tools or executable code.
- Request framing rejects ambiguous lengths and unsupported encodings. JSON is limited to 16 KiB, checked for duplicate keys and constrained to eight levels below the root. The server limits concurrent connections to 16 and stores 50 threads. The five-second socket timeout limits inactivity. A slow local client can hold a slot longer, so this listener belongs on a trusted workstation.
- The state lock covers the revision check, transition, receipt and returned snapshot. Drafts and misses stay out of reviewer snapshots. Replaying a run returns its original answer without reopening a completed proposal. The browser renders untrusted strings as text or field values, aborts on logout and reads state after an uncertain response. Stream completion grants no decision authority.
- No new dependency or manifest change. The Playwright check starts a fixed Python module without a shell. The checkout, interpreter, environment and optional screenshot destination must be trusted.

## Competing edits and operator guidance

The follow-up through `e9653e62` preserves one divergent edit per thread in a tab-local map. A separate read-only textarea receives the string as a value. The decision handler reads only the active draft, and logout or page hide clears both maps and the textarea. The guide instructs both operators to sign out before shutdown. This order matters because stopping the launcher invalidates keys and discards server state while open tabs can retain displayed data. The published example screenshot shows synthetic text without keys.

## Local evidence

The outgoing scan covered the committed snapshots. Untracked review reports were outside this scan. Focused tests covered denial, malformed inputs, isolation, stale decisions, concurrency and replay. Pytest also emitted its asyncio fixture scope deprecation warning. Browser test code was inspected here. Browser execution belongs to QA.

~~~text
$ python tools/check_secrets.py --base "$(git rev-parse 30d59e23)"
Secret scan clean across 8 commit(s).
$ pytest -o addopts= -q tests/test_workspace*.py
.................................................................        [100%]
65 passed in 0.20s
$ python -m pip check
No broken requirements found.
$ python -m pip_audit --version
/tmp/maple31/env/bin/python: No module named pip_audit
~~~

The local package check covers dependency consistency only. No advisory lookup ran under the loopback-only constraint.

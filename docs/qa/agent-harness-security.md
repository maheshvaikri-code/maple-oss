# Agent Harness G5 security review

**Veto on 490ddc19** relative to 1621dd59. Return to G3 for the result disclosure below. Scope covers trusted reviewed Python factories and a disposable, single-machine synthetic Studio only.

## High · Runner receives results without independent approval

In maple/agent_harness/_host.py, step returns Journal.finish directly. Replay, history and keyed retries also return the journal's full frames. The terminal state prevents branching after denial but the runner already possesses the result. A temporary synthetic run on “Review delivery” returned nonempty final text at review. After denial the original frames matched across replay, history and repeated submit, in that order.

```text
review True
denied True
denied True
denied True
```

Filter every runner response before it leaves the host, including repeated branch requests and partial or failed runs. Preserve inspection metadata, reviewer visibility and internal handoff. Test denial, approval, reopened journals and Studio API responses.

## Other controls

Reviewed tenant and role resolution, one-use code exchange, session expiry, login replacement and logout, exact request shapes, bounded JSON and same-origin gateway checks. Studio uses textContent for frame text. Journal reads bind tenant and use SQL parameters. SQLite serializes claims and exact revision checks. Uncertain work retains a reservation and cannot be reclaimed. Private journal paths depend on stable host-owned directories. The only synthetic artifact subprocess receives bounded stdin, fixed /usr/bin/wc arguments, a private temporary directory, minimal environment and a two-second timeout. The check driver invokes a local Node script and passes disposable codes via stdin. Trusted factories remain capable of arbitrary Python execution. No plugin isolation or deployment clearance is implied.

## Local evidence

After setting PYTHONPATH=apps/maple-web to resolve the test module import, ran .venv/bin/python -m pytest -q tests/agent_harness apps/maple-web/tests/test_agent_lab.py. Also ran tools/check_secrets.py with the full base hash, pip check, npm audit --offline under apps/maple-web and a dependency manifest and lockfile diff count.

```text
============================== 96 passed in 3.67s ==============================
Secret scan clean across 9 commit(s).
No broken requirements found.
found 0 vulnerabilities
       0
```

No new dependencies. Offline npm output is limited to local data. The Python environment lacks pip_audit and pip check verifies compatibility only. A current advisory scan remains unverified.

## Recheck at b8eb8875 · Security sign-off

**G5 security passed for the approved local synthetic boundary.** The disclosure defect on 490ddc19 is fixed. This sign-off supersedes the earlier veto on that revision. Host response filtering now withholds frame text from runners until completion, including partial and failed steps, replay, history and idempotent submission or branch replies. Reviewers retain the original frames. Duplicate actor grants in a tenant are rejected.

Ran the same focused suite with --no-cov, repeated the base-to-HEAD secret scan and independently checked synthetic results across journal reopens and real loopback requests. Inspected the supplied pip-audit report for 72 third-party packages, excluding local maple-oss and maple-bot. This resolves the earlier Python audit gap for the reviewed environment.

```text
============================== 97 passed in 0.60s ==============================
Secret scan clean across 10 commit(s).
Reopen before and after denial, replay, history, repeated submission: OK
HTTP step, list, submit retry, reviewer visibility, approval and denial: OK
packages 72 skips [] findings 0
```

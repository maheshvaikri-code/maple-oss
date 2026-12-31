# G5 security review · Studio unification

[ROLE: Security Reviewer] Local scope signed off for 7e9c7fd1..b64be075. No blocking findings for the disposable synthetic lab. External release remains outside this review.

The assets are author content, independent approval authority and session credentials. The endpoint and CLI accept bounded JSON. The main risks are crossing workspace or role boundaries, disclosing private text, and invoking a live provider.

- The handler checks exact loopback Host and Origin, bearer authorization and current workspace. It requires an unmanaged StudioData author binding for commands. The lab also checks scope and role, then serializes revisions. The CLI reads the key privately and connects directly to loopback.
- Commands use fixed operations and typed fields. Templates allow one plain topic substitution. Browser fields and nested values use HTML escaping. The server returns generic failures and disables caching. Reviewers receive operation metadata and settings. Observe records usage and score without source text.
- Paths come from the launcher. Private temporary directories isolate session and recovery data. Restore verifies the bounded backup against a separately held digest and writes a disposable copy. Models are simulated, protocol traffic stays in memory, connector delivery is withheld, and team and optional peer fixtures stop at review. Local staging cannot publish a policy or approve a workflow.
- Operators must use synthetic text. Free text can appear in author snapshots and CLI output. The trusted local installation and operator-selected port remain assumptions.

## Local evidence

```text
$ .venv/bin/python -m tools.check_secrets --base "$(git rev-parse 7e9c7fd1)"
Secret scan clean across 7 commit(s).
$ .venv/bin/python -m pip check
No broken requirements found.
$ .venv/bin/python -m pytest -q tests/test_studio_{ecosystem,intelligence,exercises,catalog}.py
======================== 72 passed, 1 skipped in 4.37s =========================
```

The native PostgreSQL journal test requires initdb on PATH and skipped in this run. No dependency manifests or lockfiles changed. The local dependency check verifies installation consistency only. Registry advisory scans remain outstanding for release under the offline restriction.

An additional loopback HTTP check used mock source bindings with a lab callback, a read grant on managed listeners and individual keys on reporting listeners. Columns give binding, discovery status, role, lab flag, protocol command status and lab invocation count.

```text
StudioData 200 reader False 403 0
Admin 403 None None 403 0
Reader 403 None None 403 0
TravelReader 403 None None 403 0
```

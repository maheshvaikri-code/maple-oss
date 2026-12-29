# Phase 41 · G5 security review

**Local security sign-off for d9fd1d30..ca79e4b0.** No blocking findings against the brief, plan and ADR 253. Hosted dependency audit results remain required before merge. No online audit ran in this offline review. The range changes no dependency manifest or lockfile.

The assets are private workflow identifiers, routing integrity and authority to run handlers. The converter accepts local stdin. Unchecked fields could otherwise select behavior or silently remove prerequisites. The converter reads at most 65,537 bytes, rejects input over 65,536, and checks UTF-8, unique keys, the version literal, ASCII IDs, node count and exact wave dependencies. Invalid input yields a generic error. Successful JSON contains the IDs and requires private handling.

The converter constructs definitions without compiling or running them. No submitted value selects a path, command, import or handler. Trial names grant no bindings. Only fixed test cases reach execution. The Web test trusts the checkout and interpreter environment, invokes Python without a shell using fixed arguments, limits output to 65,536 bytes and sets a 30-second timeout. It checks each plan against independent expectations before binding synthetic handlers. Both runtimes test that branch failure prevents the join.

## Local evidence

A regex scan of outgoing patches and tracked working changes from the base checked private-key markers, provider tokens, credentials in URLs, literal credential assignments and bearer tokens. This was a targeted scan. The working tree was clean before writing this report.

~~~text
log 0 credential patterns
diff 0 credential patterns
~~~

Focused checks included oversized, deeply nested and ambiguous JSON, denied CLI arguments, diagnostic privacy, all four-node simple directed graphs and induced parity drift. Output excerpts follow.

~~~text
$ python -m pytest -q tests/test_workflow_migrate.py tests/test_workflow_parity.py
============================== 61 passed in 8.01s ==============================
$ node --test apps/maple-web/tests/workflow-parity.mjs
ℹ tests 3
ℹ suites 0
ℹ pass 3
ℹ fail 0
ℹ cancelled 0
ℹ skipped 0
ℹ todo 0
~~~

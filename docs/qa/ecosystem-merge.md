# Integration QA
Independent QA Engineer approved d4c1e82 for public source integration. The header check initially failed on 16 modules. Restoring attribution cleared the failure. Diff checks and Web tsc --noEmit succeeded.

```text
All 198 files have proper license headers
1369 passed in 11.56s
91 passed, 2 skipped, 101 subtests passed in 1.93s
ℹ pass 105
ℹ fail 0
```

Python 3.12.16 Bot, Observe and Connect ran together. The Web Python selection skipped two PostgreSQL cases. Web Node 24 used a staged build after checking that Web sources and tests matched because generated output was absent from the checkout. [Combined staged run](connect-phase9.md) predates the header-only correction. The standard repository CI does not include all Web tests. Hosted CI required on the final candidate.

## Windows follow-up
PR 31 on bb33541 exposed four tests that opened the POSIX-only Observe ledger on Windows. Commit 7eca08c retains the production refusal and tests the four behaviors with the same assertions against a portable SQLite test ledger. POSIX now exercises both backends. Independent QA rechecked the platform boundary, both fixture variants and the combined suites on macOS. Hosted Windows remains required.

```text
9 passed, 28 deselected in 0.12s
1325 passed in 8.07s
```

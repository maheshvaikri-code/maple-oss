# G5 security review of b056bde..23b925b

**Veto at 23b925b.** Return to G3 for two fail-closed checks. Reverify before promotion.

1. **High** — The Web audit can use a different lock than the inventory. In a temporary copy of the Web manifest and lock with a sibling npm-shrinkwrap.json copied from that lock, the installed npm Arborist library's offline loadVirtual() returned the following filename and package count.

   ```text
   npm-shrinkwrap.json 4
   ```

   tools/check_web_audit.py compares the package count against package-lock.json. It cannot detect a different package set of equal size. Reject the alternate lock, including dangling links, before inventory generation and npm launch. Test both paths.

2. **Medium** — tools/check_python_reports.py accepts malformed Bandit counts. The first line below is the current Bandit JSON checked by bandit(report, "1"). The second run replaced only the HIGH total with JSON false. Require exact nonnegative integer severity counts and cover boolean and floating-point cases.

   ```text
   Bandit covered 224 files with 52 low findings.
   with malformed boolean HIGH:
   Bandit covered 224 files with 52 low findings.
   ```

## Local verification

Ran tools/check_secrets.py --base with the full b056bde SHA, checked tracked and nonignored working files with has_secret, ran pip check and ran pytest -q -o addopts= on the six supply-chain test modules in the Python 3.12 environment. Output excerpts follow.

```text
Secret scan clean across 7 commit(s).
working files 2193 matches 0
No broken requirements found.
105 passed in 1.25s
```

Reviewed fixed subprocess arguments, quoted GitHub event inputs, Git object and archive handling without extraction, generic diagnostics, and read-only security job permissions. The credential scan covers configured patterns only. No new runtime dependency. Advisory queries were outside this offline review. Neither pip check nor scanner fixtures establish current vulnerability status. Require hosted advisory evidence before release.

## G5 recheck of b056bde..c1c6110

**Pass for local controls at c1c6110.** Both findings are resolved. The inventory and audit reject the sibling shrinkwrap with lstat before generating output or launching npm. The regression tests cover a file and a dangling link. Bandit severity counters must now be integers and match the per-file findings and totals. Repeating the original mutation on fresh Bandit output confirmed rejection. Reviewed README, changelog and operator guidance for coverage limits, response, rollback and the requirement for current hosted evidence.

Repeated the Git range scan, six-module pytest run, working-file scan and local Bandit check described above. Output excerpts follow.

```text
Secret scan clean across 9 commit(s).
117 passed in 1.36s
working files 2197 matches 0
Bandit covered 224 files with 52 low findings.
boolean HIGH rejected
```

No live npm or Python advisory requests were made. Release remains contingent on the hosted checks.

## G5 recheck of c1c6110..35204e4

**Local security sign-off stands at 35204e4.** Only the in-memory broker metrics test changed. The new waits are bounded and the finally block releases delivery and removes the handler. The original positive counter assertion remains, with exact checks for three accepted sends and 37 refusals. No production or advisory controls changed.

Ran the Git scan from c1c6110 and pytest for test_refused_is_reachable_as_a_counter_after_backpressure.

```text
Secret scan clean across 1 commit(s).
1 passed in 0.10s
```

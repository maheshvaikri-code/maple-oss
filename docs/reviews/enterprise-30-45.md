# G4 code review · Enterprise 30–45

**PASS** · Code Reviewer · 2026-12-27 Central · `d0a4773..b2662f4`

Reviewed the local qualification increment against the [brief](../briefs/enterprise-30-45.md), [plan](../plans/enterprise-30-45.md) and [ADR 248](../adr/248-enterprise-qualification.md). No open findings.

- Traced approval through role, scope, key and policy checks to receipt publication before dispatch. Tests cover a directory sync failure after publication, denial of a second decision and absence of restored authority on restart.
- Checked deterministic cohorts, rollback with pending timers, concurrent duplicate claims, stale snapshots and corruption rejection. Restore relies on the digest retained in the same controller.
- Checked tenant filtering before indexing, budget refusal before dispatch, source and answer checks independent of replay equality, and trace matching.
- Checked graph bounds and cycle rejection, connector declaration drift, installed metadata and canonical manifest comparison. The runner stops on inconsistent evidence and preserves release blockers. Documentation limits the claims to synthetic fixtures.

## Local evidence

```text
$ python -B -m pytest --no-cov -p no:cacheprovider -q tests/test_enterprise_{acceptance,delivery,lifecycle,quality}.py tests/test_studio_{submissions,receipts}.py | tail -2

============================== 71 passed in 0.16s ==============================
$ python -B -m tools.enterprise_acceptance --iterations 20 | tail -8
      "status": "passed"
    }
  },
  "iterations": 20,
  "passed": true,
  "release_ready": false,
  "schema": "maple.local.qualification/1"
}
$ git diff --check d0a4773..b2662f4
```

Pytest emitted an existing asyncio fixture scope deprecation warning. Browser assertions were reviewed from the diff. Browser execution and full-suite verification remain with G5.

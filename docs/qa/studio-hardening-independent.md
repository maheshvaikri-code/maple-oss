# Studio identity hardening • Independent G5 QA

**Targeted QA passed** for feee221..d63ea4c on macOS, Python 3.12.16 and PostgreSQL 17.12. Local synthetic data only. Full regression and security sign-off are separate checks.

| Brief | Executed checks and observations |
| --- | --- |
| 1 | Shared PostgreSQL tests confirmed revocation from a second process, one winner for concurrent stale writes, and denial during database outage. |
| 2 | Retired alias disappeared from the next backup after pruning. Recovery rejected mismatched witnesses and stale in-place restores. Restored sessions and grants were unusable. |
| 3 | Approval audit recorded the deciding administrator. Modified image failed authentication and an earlier authenticated image failed comparison with the retained checkpoint. |
| 4 | Chrome exercised managed OIDC against the lab issuer. SCIM tests covered authenticated discovery and provisioning. The shared browser flow required a grant before access. |
| 5 | Approval tests rejected self-approval, replay after rejection, stale decisions and expired proposals. Concurrent decisions produced one grant. |

## Reproduction

Run from the repository root with Python and PostgreSQL tools on PATH and PYTHONPATH set to the repository root.

```sh
python -m pytest -p no:cacheprovider -q tests/test_studio_{shared,scim,oidc,approvals,identity,directory,auth}.py
python -m pytest --no-cov -p no:cacheprovider -q tests/test_studio_{shared,scim,oidc,approvals,identity,directory,auth}.py
node apps/maple-web/tests/studio-directory.mjs --shared
```

Output excerpts follow. Both Python runs emitted a pytest-asyncio deprecation warning for unset asyncio_default_fixture_loop_scope.

```text
============================== 82 passed in 8.30s ==============================
============================== 82 passed in 4.65s ==============================
Shared directory passed with PostgreSQL, two administrators, managed OIDC, access approval and revocation.
```

## Independent boundary checks

Using the shared policy fixture from test_studio_approvals, freeze time at 100 for each fresh proposal and attempt approval after the indicated seconds. For the accepted proposal, open a session and prune at offsets around expiry plus one day. The deletion count returned to zero after the first deletion. Separately pass each listed retention value to prune on a fresh directory.

```text
899 granted True
prune -1 (0, 0, 0)
prune 0 (0, 0, 1)
prune 1 (0, 0, 0)
900 granted False
901 granted False
-1 rejected
0 rejected
1 accepted
2 accepted
3649 accepted
3650 accepted
3651 rejected
True rejected
```

No defects reproduced in these checks. This review makes no claim about a live identity provider, a deployed site or production readiness.

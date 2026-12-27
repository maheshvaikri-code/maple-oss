# Independent G5 QA • Studio resilience

**Targeted QA passed** for e90ffb1..97fe36a on Darwin, Python 3.12.16 and PostgreSQL 17.12. Synthetic records only, in disposable local clusters. No defects observed in these checks.

| Brief | Executed checks | Outcome |
| --- | --- | --- |
| 1 | Native tests and additional scale run | Unicode duplicates and invalid memberships rejected, one concurrent edit won, SCIM pagination and dual approval worked. Session touch and the 200-event view worked above 16 MiB. |
| 2 | Replication drill | Writer fenced, receipt and revocation retained on promotion, repeat authorization refused. |
| 3 | Custody and CLI lifecycle | Binding race, profile reuse, revocation and emergency expiry checked. Durations 1, 29 and 30 accepted, −1 and 31 rejected. Emergency approvals denied. |
| 4 | Evidence and CLI lifecycle | Rotation rejected obsolete configuration. Changed evidence failed verification. Offline archive verification succeeded. |
| 5 | Native retention, CLI and recovery drill | Wrong and replayed witnesses rejected. Retired alias stayed absent. Additional recovery check denied the previous live session and administrator. |

## Execution excerpts

```text
$ python -m pytest -p no:cacheprovider -q -rs tests/test_studio_{native,custody,evidence,resilience}.py
collected 10 items

tests/test_studio_native.py ...                                          [ 30%]
tests/test_studio_custody.py ...                                         [ 60%]
tests/test_studio_evidence.py ...                                        [ 90%]
tests/test_studio_resilience.py .                                        [100%]
============================== 10 passed in 9.30s ==============================

$ python -m tools.studio_resilience_drill
refused AUTHORIZATION_CONSUMED
Writer fenced. WAL, receipt, history and session revocation verified after promotion.
Cold copy verified. Retired alias absent. Administrators, grants, sessions and proposals cleared.
```

The additional Python check used the shared cluster fixture, a fresh Custody store and the drill’s _prepare fixture. It registered a 29-minute responder, inserted the native scale test’s 200,000 synthetic audit rows and measured the relation. It touched the open session, counted the responder’s audit view, exported an archive and passed its witness to reset_recovery. Rechecking the same responder and session produced the last two lines.

```text
audit bytes 18620416
author 200
archive bytes 20690739
Administrator unavailable
Session unavailable
```

The pytest asyncio plugin warned about its unset default fixture loop scope. The scale run measures storage capacity only. Full regression, browser coverage and security sign-off are separate. Physical host fencing, independent site custody and production deployment remain unqualified.

An additional working-tree extension of the scale test verified assignment, approval, session touch and revocation after loading the large audit fixture.

```text
$ python -m pytest -o addopts='' -p no:cacheprovider -q tests/test_studio_native.py::test_native_audit_beyond_serialized_limit
.                                                                        [100%]
1 passed in 0.94s
```

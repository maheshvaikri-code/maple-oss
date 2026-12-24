# Merge Council security review

**SIGN-OFF** for merging `b693e53..49533f2` into main, subject to the
required CI checks and remaining council votes. No blocking security
finding. This review covers source publication only. Production rollout,
site qualification and processing personal data remain outside scope.

## Disclosure and trust boundaries

Reviewed the initial 159 commits through `6145be5`, including intermediate patches, filenames,
author metadata, lab evidence and operator guides previously excluded from
the qualification branch. Pattern checks found no embedded credential,
private key material or private service URL. Four tracked test files matched
the credential scan through example URLs, a PEM header assertion and a
synthetic AWS example. Existing contact details remain public. Some commit
metadata includes a local machine name already present on remote branches.

Reviewed the merge resolutions, workflow permissions and the existing
component reviews for secure routing, mailbox handling and enterprise
controls. SQL routine and role identifiers are constrained before
interpolation. Argument values are bound. Drill role names are constants.
The qualification workflow uses read-only repository permissions, a
checksum for the broker download and a private PostgreSQL socket. Mailbox
hosts still own peer authentication and payload selection. Controllers
require independent fencing evidence. Lab data persists in local storage.

## Independent evidence at 6145be5

Selected output from the local Python 3.12 environment follows. The pinned
audits warned that fully hashed inputs are preferable. Pytest warned about
the unset asyncio fixture loop scope.

```console
$ pip-audit --skip-editable
No known vulnerabilities found
Name      Skip Reason
--------- -------------------------------
maple-oss distribution marked as editable
$ pip-audit --strict --no-deps --disable-pip -r dev-requirements.txt
No known vulnerabilities found
$ pip-audit --strict --no-deps --disable-pip -r requirements.txt -r tools/durable-ci.lock
No known vulnerabilities found
$ bandit -r maple -ll -q 2>/dev/null; echo bandit=$?
bandit=0
$ python -B -m pytest -o addopts= -p no:cacheprovider -q tests/mailbox tests/durable/test_{custody,failover,rollback}.py tests/broker/test_fleet_rotation.py tests/monitoring/test_resume.py tests/test_durable_workflow.py
266 passed in 0.80s
```

The Python audits exclude native services and the unchanged npm dependency
set. The n8n manifest changes cover licensing and inclusion of NOTICE only.
The missing npm lockfile remains documented in [the Apache adoption
review](apache-adoption-security.md). These targeted checks supplement
component sign-offs and leave hosted CI to the release manager.

## Supplemental review at 49533f2

Reviewed the five commits after `6145be5`. The owner requested removal of
the hosted Python 3.8 and 3.9 lanes. The remaining five combinations are
checked with safe YAML parsing. The PostgreSQL fixture interprets simulated
Linux paths consistently and checks the probed tools and rejection reasons.
No credentials, permission changes, dependency changes or runtime changes
appeared in the delta. The same asyncio fixture scope warning appeared.

```console
$ python -B -m pytest -o addopts= -p no:cacheprovider -q tests/test_python_matrix.py tests/test_site_preflight.py
39 passed in 0.08s
```

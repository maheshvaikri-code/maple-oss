# Enterprise controls G5 security and privacy

**Pass for isolated synthetic qualification only.** No critical, high or
medium findings in the controls from `5688bb1..ded1614`. The disclosure
review covered the 128-file qualification projection `4a703ac` against
`b693e53`. It does not authorize publication, site use or personal data.

**Resolved · Low · Qualification dependency checks.** The durable job now
installs pip-audit 2.10.1 separately and runs a strict audit of the frozen
Python environment on qualification pushes. The workflow check passed
locally. Hosted execution remains unverified. Runtime dependencies are
unchanged. Python pins in the durable lock and nats-py 2.17.0 matched the
local environment. The supplied local pip-audit log excludes the editable
project and provides no assurance for native services.

```text
No known vulnerabilities found
Name      Skip Reason
--------- -------------------------------
maple-oss distribution marked as editable
```

**Scope of sign-off.** Pattern scans of outgoing changes and projected
additions found no embedded credentials, private keys or personal paths.
The controls use bound SQLite values, fixed PostgreSQL statements and
argument arrays for trusted executables. Exclusion, endpoint inventory,
route authorization, provider deduplication and independent custody pins
remain operator responsibilities. The trials use private directories,
opaque IDs and synthetic inputs. SQLite retains plaintext chunks, archive
copies survive failures and the PostgreSQL labs persist. No secure erasure
or personal-data retention control was established. The projection omits
operator guides. Keep them with the private review evidence.

The recheck confirmed that the controller rejects unsupported platforms
and malformed, duplicate or oversized ledgers before claiming the attempt
or stopping a writer. The isolated broker drill waits up to one second for
one new rejection record per retired login and fails on missing or
ambiguous evidence. It never retries the login.

Local checks included the following results. Pytest also warned about
the unset asyncio fixture loop scope.

```console
$ python -m pip check
No broken requirements found.
$ python -m pytest -o addopts= -q tests/durable/test_{custody,failover,rollback}.py tests/broker/test_fleet_rotation.py tests/monitoring/test_resume.py tests/test_durable_workflow.py
........................................................................ [ 90%]
........                                                                 [100%]
80 passed in 0.67s
```

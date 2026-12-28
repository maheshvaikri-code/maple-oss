# Enterprise verification · Independent G5 security review

**PASS conditional on green hosted CI at the final head** for `11c3622b..d5937b1a`. No security findings against the operational brief, amended plan and ADR 249. The installed smoke test now checks the exact eight component names, literal Boolean results, top-level fields, success status and installed version before emitting evidence. Regression coverage includes a substituted check, integer truth values and unexpected report data.

The assets at risk are operator credentials, existing databases and clusters, session identifiers and evidence integrity. Inputs include a comparison report, the local process environment, temporary storage and CI build artifacts. The principal risks are selecting a live target, reporting a false recovery or exposing private records.

- Access uses two clients in a private temporary directory. It verifies exact denials, checks for state changes after refusal and reports counts. The load tool bounds workers, runs and input bytes and rejects incompatible, duplicate or malformed metrics.
- Restore uses a generated private path, fixed subprocess argument lists with timeouts, a reduced environment, private sockets, explicit server identity checks and parameterized inserts. Link and size checks precede copying. The verified copy must match the stopped source and independent expected rows. This assumes trusted PostgreSQL executables and private host storage.
- CI has read-only repository access and disables persisted checkout credentials. Image references include digests. The installer checks runner type and cluster name availability, isolates kubeconfig and selects the generated context. The Job drops capabilities and service account credentials, limits resources and requires a non-root user and read-only root. Only Docker enforces network isolation. The Job relies on fixed offline application behavior.

## Local evidence

The changed paths matched the reviewed commit. Python packaging declarations and lockfiles were unchanged.

~~~text
$ python tools/check_secrets.py --base "$(git rev-parse 11c3622b)"
Secret scan clean across 8 commit(s).
$ python -m pip check
No broken requirements found.
$ bash -n tests/installation/qualify.sh && echo "Shell syntax OK"
Shell syntax OK
~~~

Ran the offline subset with the following command. The last line of pytest output follows.

~~~text
$ python -m pytest -p no:cacheprovider -q -o addopts= tests/test_enterprise_{restore,access,load,installation}.py -k 'not real_recovery and not changed_value_fails'
42 passed, 2 deselected in 0.14s
~~~

## Hosted evidence

Durable run 52318025020 checked out merge commit `0e51fa5` for `6be6be48` against `11c3622b`. The strict dependency audit and installation jobs logged these results.

~~~text
No known vulnerabilities found
Installed Docker and restricted Kubernetes checks matched
~~~

That run preceded the stricter doctor validation. Require successful hosted checks including the dependency audit, PostgreSQL integration and both installed runtime checks on the final candidate before merge. No exception granted.

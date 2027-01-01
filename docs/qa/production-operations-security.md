# G5 security review · ADR 289

**Signed off for local synthetic verification.** No blocking finding in the production operations changes against `3508561c`, including new files. No deployment or external approval.

- Release decisions bind the managed identity, role, project, exact capability, fingerprint, confirmation and revision. Parameterized writes recheck database privilege scope in the transaction. The database requires an independent approver. Health fields are allowlisted and browser values use text nodes.
- The worker reads the private file at dispatch without falling back to an environment key. Redirects and SDK retries are disabled. Reservations precede dispatch. Loss of the key cannot recall an in-flight request.
- The host must protect manifest directories, evidence signing keys and individual logins. Campaign checks apply only to the campaign command. Direct release tools require separate site controls. Daily reservations cover workers sharing the local quota database.

## Local evidence

The repository secret scanner covered outgoing history. Its pattern also checked changed and untracked files. Reviewed existing pip-audit and web audit outputs for this task. The 72 Python entries had no skips or reported findings and covered the virtual environment's installed third-party packages. No dependency changes.

~~~text
Secret scan clean across 1 commit(s).
files scanned 32 matches 0
No broken requirements found.
No known vulnerabilities found
Web audit passed.
~~~

Provider and admin tests initially ran without PostgreSQL on PATH. Repeated the four skipped admin tests with the disposable PostgreSQL environment.

~~~text
12 passed, 4 skipped in 0.46s
4 passed in 3.46s
~~~

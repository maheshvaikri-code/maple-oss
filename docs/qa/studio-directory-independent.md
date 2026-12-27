# Independent QA for Studio directory

QA Engineer · G5 · 2026-12-26 · Darwin arm64 · Python 3.12.16 · Node v24.24.0

**Targeted QA passed for the behavior in 632d849..fcdd021.** The documented SCIM subset in `docs/studio-directory.md` was available in the working tree and absent from fcdd021. Include the guide before promotion. This report covers the targeted suites only. Security sign-off and repository-wide regression results are separate.

## Acceptance evidence

| Brief | Executed checks | Result |
| --- | --- | --- |
| 1. Durable administration | Chrome created an organization, user, role, assignment and team. A new Python interpreter reopened a synthetic directory and returned the assigned login. Directory tests exercised concurrent versions, workspace uniqueness, tenant mismatch, private modes and symlinks. | Pass |
| 2. Authority and revocation | The admin HTTP test rejected policy actions. Operator HTTP tests denied the next snapshot and proposal after suspension and reactivation, revocation, downgrade or missing storage. Chrome showed history and required both operators to sign in again. | Pass |
| 3. Local provisioning | TLS test exercised bearer rejection, create, read and retirement. SCIM tests exercised both resource types, equality filtering, pagination, group membership, cross-organization denial, stale conflicts and atomic rejection of mixed valid and invalid changes. Newly created users had empty grants. | Pass with guide in working tree |
| 4. Compatibility and UI | Studio tests covered development, local and OIDC modes. Chrome exercised three MFA profiles with PostgreSQL, token redaction, Enter on Add user, light and dark at 390, 1280 and 1440 CSS pixels and 200% CSS zoom at 1280. | Pass |

## Reproduction and output

With the plan's PATH and PYTHONPATH, ran both commands twice.

~~~sh
python -m pytest -o addopts= -q tests/test_directory_boundary.py tests/test_*studio*.py tests/test_gate_workflows.py
node apps/maple-web/tests/studio-directory.mjs
~~~

~~~text
83 passed in 5.86s
83 passed in 5.95s
Directory passed: three MFA profiles, PostgreSQL operators, user, role, team, revoke, suspend/reactivate, history, organization, themes, keyboard and zoom.
~~~

Both pytest runs emitted a pytest-asyncio deprecation warning for unset `asyncio_default_fixture_loop_scope`. No failures or skips appeared.

## Additional boundary checks

Used the test directory seed in a temporary private folder. Reopened the file in a separate Python process, then appended denied operator events through event 201. The columns below show total events and visible events. For each elapsed time in seconds, opened an independent session with the clock fixed at 10000. For the eight-hour checks, touched the session every 800 seconds through 28000 seconds to isolate absolute expiry.

~~~text
pg_login
audit 199 199
audit 200 200
audit 201 200
899 author
900 denied
901 denied
28799 author
28800 denied
28801 denied
~~~

No behavioral defects reproduced. The browser check exercised one keyboard entry point and horizontal overflow on Users. It does not establish full keyboard accessibility or visual quality across all dialogs.

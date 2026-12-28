# Phase 39 · G5 security review

**Decision — offline review passed.** The Security Reviewer found no blocking implementation issues in `5c3faf00..aa1bdee0` against the Connect qualification brief, plan and ADR 251. Keep merge blocked pending successful hosted dependency audit and installed-wheel qualification. No exceptions granted.

The supervisor accepts no parameters. It launches a fixed sibling script with an argument vector, empty environment, disconnected stdin, closed extra descriptors and separate process group. The tests exercise private working directories, output floods, redaction, wrong and partial receipts, nonzero exits and timeout cleanup with open and closed pipes. Only the aggregate receipt reaches stdout after all three workers succeed.

The worker accepts three fixed names, checks directory ownership and permissions, creates fixtures exclusively and uses literal SQL. It checks file identity, size, contents and change time across lookups. The trusted checkout, interpreter and dependencies remain prerequisites. Local processes retain the user's filesystem and network permissions.

Static inspection of the separate Docker command confirmed non-root execution, a read-only root, no external network, dropped capabilities, no privilege escalation, resource limits and a private 8 MiB tmpfs. The shell compares exact output and checks stderr before publishing the receipt. No external handler, credential, new dependency or change to runtime grants was introduced.

The final change writes the fixed success receipt as bytes. The UTF-16 regression test confirms that ambient console encoding cannot change the receipt. Worker isolation and error handling remain unchanged.

## Offline evidence

The tracked working tree matched the reviewed head at scan time. Focused test output below omits a pytest-asyncio deprecation warning about the default fixture loop scope.

```text
$ python -B tools/check_secrets.py --base "$(git rev-parse 5c3faf00)"
Secret scan clean across 5 commit(s).
$ python -B -m pytest -o addopts= -p no:cacheprovider -q tests/test_connect_{installation,probe,qualification}.py
.....................................                                    [100%]
37 passed in 2.51s
$ python -B -m tools.connect_qualification
{"checks":9,"connectors":3,"passed":true}
$ python -B -m pip check
No broken requirements found.
```

The local package check covers dependency consistency only. The offline environment lacked pip-audit. Require the hosted security workflow's audit report and disposition of any findings before merge. Docker and Kubernetes execution also remain with hosted CI.

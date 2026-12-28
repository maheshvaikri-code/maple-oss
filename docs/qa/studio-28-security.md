# Studio 28 · G5 security review

**Signed off for local integration of `ccc40b1..da1050c`.** No blocking security findings against the [brief](../briefs/studio-28.md), [plan](../plans/studio-28.md) and [ADR 246](../adr/246-studio-28.md).

## Recheck through da1050c

The lab action now returns a generic 403 when the current authority check reports FORBIDDEN. The HTTP regression confirms that the callback remains untouched. A foreign workspace run also stops before ledger access. The disposable campaign polls each idle worker once more only after both initial calls return. Reported attempts and exceptions receive no retry. The proposal dialog sizing and focus checks add no authority or dynamic markup. Dependencies remain unchanged.

```text
$ MAPLE_TEST_POSTGRES=1 python -m pytest -q -o addopts= tests/test_management_studio.py tests/test_studio_{history,campaign,review,distributed_connect,extensions,sandbox}.py
54 passed in 2.62s
$ python tools/check_secrets.py --base "$(git rev-parse ccc40b1)"
Secret scan clean across 14 commit(s).
Working tree files 2718 findings 0
```

## Boundaries checked

- Studio protects workspace history, credential material and workflow authority. A browser could try to choose another scope, replay a write, inject markup, or trigger a handler. New POST routes inherit local origin, bearer authorization, request size and JSON depth checks. The server rechecks operator access before reading or acting.
- The lab write requires an unmanaged author session, a distributed binding and an explicit callback. Only the workbench fixture installs that callback. It targets one synthetic operation in a disposable store. Exact fields, boolean confirmation, a lock and version consumption before mutation guard against confused targets and replay. The real binding offers only reporting.
- Extensions checks approved names and hooks. Distributed omits aliases, secret values, destinations, principals and manager version tokens. Both cap displayed rows at 128. Hosts must dedicate registries, manager partitions and Observe ledgers to the configured workspace. Tenant checks alone cannot distinguish workspaces sharing one partition.
- Timeline first checks a canonical UUID against workspace-scoped durable history, then matches the exact workflow and trace ID with parameterized SQL. It checks event identity, tenant and retention before returning selected fields. Each history source returns at most 100 rows.
- Only authors can prepare proposals. The server validates the graph again, limits the definition to 65,536 bytes, restricts the version and includes scope, policy and exact definition in the digest. This checksum grants no authority. Export uses a local JSON blob and fixed filename. Routes interpolates only static markup in its HTML templates. Dynamic values use text and input properties. The test launcher passes an argument array. No new dynamic execution, credential logging or browser-selected file access found.

## Initial local evidence through 298580f

The working tree scan used `tools.check_secrets.has_secret` on regular tracked and nonignored untracked files. An in-memory check exercised `_Handler._connect_enabled` across author/reviewer, managed/key, binding present/absent and callback present/absent. Browser behavior is covered separately by QA.

```text
$ python tools/check_secrets.py --base "$(git rev-parse ccc40b1)"
Secret scan clean across 8 commit(s).
Working tree files 2712 findings 0
lab-connect gate: 16 combinations, allowed 1
$ python -m pytest -q -o addopts= tests/test_studio_{review,extensions,distributed_connect,sandbox}.py
37 passed in 0.14s
$ python -m pip check
No broken requirements found.
$ cd apps/maple-web && npm audit --offline
found 0 vulnerabilities
```

No dependencies or lockfiles changed. The Python audit ran with socket connections disabled and an in-memory adapter restricted to cached PyPI responses. The existing lock lacks artifact hashes. Both offline audits have limited coverage. Refresh advisories before external release.

```text
$ pip-audit -r tools/durable-ci.lock --disable-pip --no-deps --progress-spinner off
WARNING:pip_audit._cli:--no-deps is supported, but users are encouraged to fully hash their pinned dependencies
WARNING:pip_audit._cli:Consider using a tool like `pip-compile`: https://pip-tools.readthedocs.io/en/latest/#using-hashes
No known vulnerabilities found
```

# Studio PR 35 security review

**PASS for source merge to main, 00bf9f0..d0a4773.** Independent Security Reviewer, G5 and enterprise Merge Council. No open security blocker. This verdict covers local Studio and its disposable fixtures only. External release and production deployment remain separate decisions.

## Scope and controls

I compared the cumulative changes against the capabilities, workbench and Studio 27–29 briefs and checked the earlier G4 and G5 findings. The protected assets are workspace data, connector secrets and authority to approve or execute work.

- The handler checks loopback Host, Origin, bearer authorization and bounded JSON before dispatch. Workspace routes require StudioData. History and incident queries bind parameters and use read-only transactions with server-selected workspace. Observe checks tenant and event identity. Hosts must dedicate ledgers, registries and connector partitions to each workspace because tenant identity alone cannot isolate two workspaces.
- Connector views project selected status fields and omit aliases and credential values. Connect writes require the explicit disposable author binding, confirmation and a consumed version. The launcher installs the review and submission callbacks only in the lab. Managed sessions cannot use them.
- The proposal check binds the exact definition, version, policy and scope. Submission and decision both validate the full synthetic topology. The locked queue consumes approval before running fixed offline handlers. The regression suite includes the previously rejected hybrid graph issue and denied, stale, competing and replayed decisions. Review keys have a five-failure budget. The trusted launcher receives both role credentials and the review key, so independent human custody depends on private distribution.
- Browser templates use fixed markup or escaping and the proposal viewer assigns textContent. Review fields clear on dispatch. The Offboard correction preserves subject and label checks and moves focus off the removed row. No new dynamic execution, browser-selected host paths, remote calls or dependency changes found. Browser behavior is covered by the separate QA review.

## Independent local evidence

I applied the repository scanner to outgoing snapshots and its has_secret function to tracked and nonignored untracked regular files. The working tree also contained unrelated README and asset edits outside the reviewed commit range.

~~~text
$ python tools/check_secrets.py --base "$(git rev-parse 00bf9f0)"
Secret scan clean across 63 commit(s).
Working tree files 2750 findings 0
$ MAPLE_TEST_POSTGRES=1 python -m pytest -p no:cacheprovider -q -o addopts= tests/test_management_studio.py tests/test_studio_{approval,campaign,comparison,connect,distributed_connect,extensions,history,incidents,review,sandbox,submissions,telemetry,trends,workbench}.py
117 passed in 7.16s
$ python -m pip check
No broken requirements found.
$ npm --prefix apps/maple-web audit --offline --ignore-scripts
found 0 vulnerabilities
~~~

Pytest emitted the existing pytest-asyncio warning about unset asyncio_default_fixture_loop_scope. I checked exact normalized Python package names and versions against cached pip-audit PyPI responses, excluding withdrawn advisories.

~~~text
requirements.txt 13 missing [] known [] oldest 2026-12-25 02:33:02.660252+00:00
dev-requirements.txt 22 missing [] known [] oldest 2026-12-25 02:33:02.698487+00:00
tools/durable-ci.lock 24 missing [] known [] oldest 2026-12-25 02:33:02.660252+00:00
~~~

Offline results cannot establish current advisory coverage. Refresh Python and npm advisory checks before external release.

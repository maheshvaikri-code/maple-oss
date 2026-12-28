# Studio 29 · G5 security review

**PASS for the private Studio changes and disposable lab in 539a171..1d9276a.** No blocking security findings against the Studio 29 brief, plan and ADR 247. This sign-off covers local synthetic execution only.

## Trust boundaries

- The trusted launcher sees both session keys and the separate review key together. It must distribute only the intended credentials to each participant. This exercises role separation without demonstrating independent credential custody. Keep launcher output private.
- In tools/management_studio.py the local host, origin, session, size and JSON checks precede dispatch. Submissions require the explicit lab binding and key mode. Only tests/studio_lab.py installs that binding under the separate submissions mode.
- In tests/_studio_submissions.py the queue checks operator, role, tenant and workspace. The locked decision binds the exact definition, release, scope and current policy through prepare_review. Five failed key attempts lock review. The 32-entry queue admits bounded definitions with at most 64 nodes. Handlers return only fixed synthetic values. Approval consumes the decision before dispatch, including on failure.
- Incident queries use bound parameters, read-only transactions and workspace filters. Trends checks event identity and tenant before filtering. Workspace isolation for Observe relies on the host assigning a dedicated ledger to each workspace. Extension declarations are limited to visible exact entries and conflicting metadata is withheld.
- Browser views insert text through DOM text properties. The reviewer field clears before dispatch. The browser test launches the local fixture with an argument array. No new shell interpolation, dynamic code evaluation, unsafe deserialization or remote handlers appeared in the diff.

## Local evidence

Focused tests with disposable PostgreSQL, including denied operations, tampering, stale policy, contention, terminal failures, wrong scope and metadata redaction. Pytest also emitted the environment's unset asyncio fixture loop scope deprecation warning.

~~~text
$ MAPLE_TEST_POSTGRES=1 python -m pytest -q -o addopts= tests/test_studio_{submissions,extensions,trends,incidents}.py
........................................                                 [100%]
40 passed in 1.26s
~~~

### Follow-up at 45b5e23

The previous admission check allowed hybrid graphs beyond the two editors. The revised compiler reconstructs the full node map and state for a direct chain, single selector or fork with a terminal join. It compares the submitted graph against that shape before insertion and again before approval. The regression cases for hybrid, single-route, duplicate-target and disconnected graphs passed. A supplemental local check used fresh queues, prepared digests and separate mock role sources. The final column counts completed nodes. Cases denied with empty queues were 65 direct nodes, 63 conditional paths, a single parallel branch, explicit max_steps, explicit required_stages and extra state.

~~~text
chain 64 completed 64
conditional 62 completed 2
parallel 8 completed 10
6 denied, all queues empty
~~~

### Monitoring and status follow-up at 1d9276a

Compared the complete asset mapping with 45b5e23. The only new route serves a fixed local JavaScript file. No change to API permissions, execution authority or credential handling. Status chips use a fixed palette, a neutral fallback and textContent. The workflow track escapes task names and states for its quoted attributes. The parallel limit in Routes complements the existing server validation. The status screenshot shows named outcomes and synthetic run IDs without credentials.

An offline Playwright check loaded the status module in Chrome and verified four known states and an unknown label containing markup characters. All five produced the expected class and literal text.

~~~text
Asset allowlist: only /states.js added
Chrome offline: 5 states, literal labels, zero child elements
~~~

### Offline scans

A local pattern scan covered outgoing git log patches and changed and untracked workspace files. Patterns included private key headers, provider token shapes, embedded URL credentials and long literal credential assignments. Manual review covered the lab key, errors, browser storage and output paths.

~~~text
outgoing history candidates 0
workspace candidates []
~~~

No dependency manifests or locks changed. The offline Python advisory check matched exact pins by normalized name and version against locally cached pip-audit PyPI responses, excluding withdrawn advisories. Cache results cannot establish current registry status. No external advisory service was contacted.

~~~text
requirements.txt 13 oldest 2026-12-25 02:33:02+00:00 missing [] advisories []
dev-requirements.txt 22 oldest 2026-12-25 02:33:02+00:00 missing [] advisories []
$ python -m pip check
No broken requirements found.
$ npm --prefix apps/maple-web audit --offline --ignore-scripts
found 0 vulnerabilities
~~~

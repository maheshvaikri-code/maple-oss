# Phase 50 · G5 security review

**Approved for the private synthetic lab through `36cef7b7`.** Reviewed `1dc8cebc..36cef7b7` against the [brief](../briefs/workspace50.md), [plan](../plans/workspace50.md) and [ADR 263](../adr/263-workspace-runtime.md). No blocking finding within that scope. No external release or live model qualification.

## Boundaries

- The trusted launcher and database owner control both namespaces, including the raw questions, short histories, replies and audit data. Keep startup capabilities private. Database isolation depends on the private socket and the dedicated database. The pinned identity and model policies must match at restart.
- A request passes host, origin, bearer, bounded JSON and author checks. The gateway supplies tenant, actor, history and model. Only the submitting account can read the pending body. Other authors in that tenant can see active thread and run identifiers and the shared saved drafts. Reviewers cannot dispatch. Workers validate the tenant, actor role and stage handoffs. The runtime excludes documents and inventory.
- The tenant lock, pending row and expiring lease protect admission, budget edits and final writes. The gateway checks authorization before dispatch, at progress callbacks and before saving. Session loss can leave authorized durable work running. A pending request can block the tenant until the original account resumes or the operator reconciles the lab. The Phase 49 budget covers specialist lexical units. Studio reports model usage separately.
- Only matching handbook evidence permits a rewrite. The adapter bounds time, bytes and completion length. A malformed model response stops the opaque stage for reconciliation. The evaluator labels the rewrite unverified and the existing revision-bound human approval remains required. No live Qwen call was made.
- SQL uses bound values. The progress projection emits stage, kind, revision and attempt. Late error frames carry status only. The SDK checks frame size, sequence and labels. The browser renders text with DOM text properties. No new dynamic evaluation of user input, shell interpolation or unsafe deserialization found. The worker-loss test passes a constant Python probe to a child process with an argument array.

## Local evidence at 14591566

```text
$ python tools/check_secrets.py --base "$(git rev-parse 1dc8cebc)"
Secret scan clean across 6 commit(s).
$ git diff --name-only 1dc8cebc..14591566 -- '*.py' | xargs bandit -ll -q && echo "Bandit OK"
Bandit OK
$ python -m pytest -o addopts= -q tests/test_workspace_{nodes,engine,runtime}.py
.....................                                                    [100%]
21 passed in 13.34s
$ python -m pip check
No broken requirements found.
$ (cd apps/maple-web && npm audit --offline --ignore-scripts)
found 0 vulnerabilities
```

Pytest emitted the pytest-asyncio fixture scope deprecation warning. A working-copy scan with `tools.check_secrets.has_secret` covered the files changed in the reviewed range.

```text
20 files, 0 possible secrets
```

An independent temporary PostgreSQL check changed the authorization callback account before dispatch and verified no saved event, the owner-only pending request, denied takeover and independent Studio budget writes. It also tried reopening the offline database with a different model policy.

```text
Policy mismatch denied, changed actor denied, pending confined, red budget locked, blue zero budget enforced.
```

No dependency manifest or lockfile changed. Local pip-audit was unavailable. Package consistency and offline npm output do not establish current advisory coverage. Run connected dependency audits before external release.

## Theme and recovery recheck through 36cef7b7

The new preference writes only the literal `dark` to `sessionStorage.workspaceTheme`. Light mode removes that key. A strict comparison chooses between two fixed local logo paths. Storage errors leave the in-memory toggle functional. The separate OIDC callback binding uses its existing key. The recovery and polling changes update display and controls without changing dispatch authorization.

Repeated the outgoing secret scan and working-copy scan. Ran the repository's Playwright runtime test with additional in-memory assertions on the synthetic launch-key page. Before and after logout, only the theme was present in session storage. Local storage and script-visible cookies were empty. After light mode and a reload all three were empty.

```text
$ python tools/check_secrets.py --base "$(git rev-parse 1dc8cebc)"
Secret scan clean across 8 commit(s).
21 files, 0 possible secrets
Storage assertions passed before logout, after logout and after light reload.
Runtime passed: three streamed worker stages, exact review, SDK 1.0.0, replay, abort, truncated and invalid frames, themes, zoom and logout.
```

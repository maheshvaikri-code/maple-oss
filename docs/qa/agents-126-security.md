# G5 security review · MAPLE Agents 113–126

**Pass for the local opt-in SDK and synthetic Studio scope** at `16012c80..c25a97e7`. No blocking findings. This review grants no external release or deployment approval.

## Boundaries reviewed

- Assets include session authority, tenant history, tool side effects and provider spend. Entry points include Studio requests, inline documents, model replies and host registrations. The primary risks are unauthorized execution, cross-scope disclosure and unexpected work.
- Studio rechecks active sessions and expiry at dispatch, then checks the runner grant server-side. Only exact goal and pattern keys and fixed synthetic choices reach the preview. The preview uses a fresh offline worker and no journal actions. Rendering uses text nodes. Tests cover anonymous, reviewer, extra tenant, invalid choices, repeated requests and logout.
- Model names resolve against trusted registrations. A fresh registry excludes implicit tools. Decorated functions use strict scalar input models. Middleware requires an explicit allow. Native accounting uses the larger of reported total and component sum. Admission consumes the configured ceiling before provider construction. A provider can still incur charges before reporting overuse. Use provider-side spending controls and deadlines.
- Templates only substitute named strings. Structured ingestion bounds bytes and JSON depth. Memory scopes use a digest of a serialized tenant and session pair. Only the selected history is reindexed. The host must authenticate both IDs, protect the SQLite directory and existing file, and serialize writers. History is plaintext. Keep source authorization separate from metadata filters.
- No new shell, dynamic code execution, insecure deserialization or autonomous network path found in the feature. Annotation resolution, callbacks, model factories and tool implementations require trusted Python code. A denied output cannot undo an earlier tool action. Enforce permissions in side-effecting handlers and sanitize callback exceptions before logging.

## Local evidence

The first test collection lacked the Studio import path and reported `ModuleNotFoundError: No module named 'agent_lab'`. Corrected invocation and output excerpt follows.

```text
$ PYTHONPATH=apps/maple-web:. .venv/bin/python -m pytest -p no:cacheprovider -q tests/test_agents_*.py apps/maple-web/tests/test_agent_lab.py
============================== 70 passed in 3.61s ==============================
$ .venv/bin/python tools/check_secrets.py --base "$(git rev-parse 16012c80)"
Secret scan clean across 10 commit(s).
$ .venv/bin/python -m pip check
No broken requirements found.
```

Applied the repository secret patterns to the changed working files and checked package imports via Python AST and changed manifest names via Git.

```text
working tree secrets: []
third-party imports: ['pydantic']
changed dependency manifests: []
```

The virtual environment lacks the pip-audit CLI. Offline audit used the cached pip-audit PyPI JSON records matching installed versions. Last column counts entries in each record's vulnerabilities list. Output excerpts follow.

```text
typing-extensions 4.16.0 0
pydantic 2.14.4 0
typing-inspection 0.4.5 0
annotated-types 0.8.0 0
pydantic_core 2.50.5 0
```

There are no new dependencies. This snapshot covers the directly imported external library and its installed dependencies. Refresh full Python and web advisories before external release.

## Follow-up · c25a97e7..b5724a15

**Pass for the same local scope.** Recall resolves internally assigned numeric source IDs against one snapshot of the current tenant and session. Trimming trailing whitespace during indexing preserves the original bounded records on recall. Studio checks the selected fixture citation and exact stage sequence before displaying completion. The added controls are non-submit buttons with static descriptions rendered as text. The browser test rejects a reply for the wrong pattern. The checked-in screenshot shows synthetic results without access codes. No changes to server permissions, external destinations or dependencies.

```text
$ .venv/bin/python -B tools/check_secrets.py --base "$(git rev-parse c25a97e7)"
Secret scan clean across 5 commit(s).
$ PYTHONPATH=apps/maple-web:. .venv/bin/python -B -m pytest -o addopts= -p no:cacheprovider -q tests/test_agents_context.py apps/maple-web/tests/test_agent_lab.py
27 passed in 0.33s
$ .venv/bin/python -B -m tools.design_references
26 design references verified
$ PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=. .venv/bin/python apps/maple-web/agent_lab.py --check
Studio passed: sign-in, playground, lost reply, stale, retry, two steps, review, replay, branch, session cleanup, theme and viewport matrix
```

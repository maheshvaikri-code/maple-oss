# Workspace 51–57 · G5 security recheck

**Signed off for the private synthetic lab only.** The [G4 malformed submission blocker](../reviews/workspace51-57.md) is resolved in `1dda1eda..1d2518a4`. This corrects the [earlier security review](workspace51-57-security.md), which overstated the completeness of the reservation check. The same trusted local account and temporary database boundary applies.

Admission and closure now share `submission()`. Under the tenant and incident locks, closure checks the pending request shape and reconstructs the expected payload from the tenant, author, request, locked thread history and configured model. The local router validates identifiers, question, history and parent. Full payload equality is required before any receipt insert or reservation deletion. No inference or external retrieval occurs in that check. The regression confirms a failed Core run missing history cannot retire a matching reservation even with the correct operator and revision. Inspection still finds the incident without a receipt.

The delta introduces no new dependency, dynamic SQL, shell execution or unsafe deserialization. Credential pattern checks found zero matches in added lines across the outgoing commits. Three working tree matches were existing example.test URLs and an example AWS identifier in tests. Operator guidance keeps keys out of command arguments.

## Local evidence

The tested checkout had no differences under tools or tests from `1d2518a4`. Pytest also warned about the unset asyncio fixture loop scope. Selected output follows.

```text
$ python -m pytest -p no:cacheprovider -q -o addopts= tests/test_workspace_operations.py tests/test_workspace_routes.py
21 passed in 13.86s
$ python -m pip check
No broken requirements found.
$ python -m pip_audit --version
/tmp/maple48/labenv/bin/python: No module named pip_audit
$ (cd apps/maple-web && npm audit --offline --ignore-scripts)
found 0 vulnerabilities
```

Current advisory coverage remains unverified. Python package consistency and cached npm results cannot establish that coverage. Connected security CI remains necessary before external release.

# Studio integration · independent G5 security review

**Signed off for source merge** at `b32fb75f..ca035c2a`. No blocking security finding within the documented synthetic lab and private host boundaries. This decision does not authorize deployment, publication, live credentials or customer traffic.

## Review scope

Reviewed the integration diff and component reports, with targeted checks of Studio authorization, subprocess boundaries, PostgreSQL grants and model admission. This review relies on component verification for individual routes and browser rendering.

- Studio checks bearer authority and role before privileged actions. Project dispatch rejects ambiguous scope headers and requires explicit scope for graph lifecycle operations. The [harness recheck](agent-harness-security.md) superseded the result disclosure veto. The [fleet correction](web-enterprise-security.md) covers operator attribution and revocation scope. [Timeline validation](workflow-time-travel-security.md) records the fan-out correction.
- Mission workers run a fixed local Python module by argument list with isolated interpreter flags and a deadline. Reviewed factories remain trusted code. The observer grants interpolate a validated role identifier into GRANT statements. Workspace and plan lookups use parameters.
- The provider hook reads the selected credential and checks configured reservations before adding authorization. Sites still own private directories, managed identity, tenant isolation and quotas. See [qualification](production-qualification-security.md) and [operations](production-operations-security.md).

## Independent local checks

Ran on a clean source tree at ca035c2a. Selected output follows. Pytest also warned about the future asyncio fixture loop scope default.

```text
$ .venv/bin/python tools/check_secrets.py --base "$(git rev-parse b32fb75f)"
Secret scan clean across 216 commit(s).
$ .venv/bin/python -m pip check
No broken requirements found.
$ (cd apps/maple-web && npm audit --offline --ignore-scripts)
found 0 vulnerabilities
$ PYTHONPATH=apps/maple-web .venv/bin/python -m pytest -o addopts= -q tests/test_production_provider.py tests/test_studio_identity.py apps/maple-web/tests/test_agent_lab.py tests/agent_harness
170 passed in 4.73s
```

No dependency manifests or lockfiles changed. The [Python audit evidence](production-evidence-security.md) records 72 matching versions with zero matched advisories. This review used that evidence and an offline npm audit. Advisory freshness remains unverified. Refresh both audits before external release.

**Council security approval extended to `ef8dbbd6` for source merge.** Dialog dismissal clears local DOM state, preserves the busy cancellation guard and introduces no new input, authority or dependency. The single-commit secret scan passed.

**Council security approval extended to `f4548688` for source merge.** The restore flag stays within the disposable PostgreSQL step and retains evidence checks and existing permissions. Local output from the secret scanner and `tests/durable/test_assurance_gate.py` was `Secret scan clean across 1 commit(s).` and `18 passed in 0.04s`.

**Council security approval extended through `2313a932` for source merge.** Reviewed `89a0095e..2313a932`. The inline SVG and CSS add no scripts or external resources. Browser tests use fixed screenshot names under the existing test directory setting and update project selectors. `Secret scan clean across 2 commit(s).`

**Council security approval extended through `42e2f02e` for source merge.** Reviewed `9c0047d6..42e2f02e`. Both storage constructors refuse non-POSIX hosts before writes. The graph HTTP test accepts 512 KiB and verifies rejection of oversized lengths before sending a body. Windows refusal was simulated on macOS. The initial environment lacked PostgreSQL tools and then pg8000. Repeating all changed test modules in the PostgreSQL lab environment produced `85 passed in 5.84s`. The scanner reported `Secret scan clean across 3 commit(s).`

**Council security approval extended to `767e8bd7` for source merge.** Replacement Fleet buttons inherit the busy state. Cleanup reapplies edit restrictions through `syncEdit()` and leaves role visibility and server authorization unchanged. Both JavaScript files passed syntax checks. `Secret scan clean across 1 commit(s).`

**Council security approval extended to `2d30339f` for source merge.** Repeatable read keeps graph progress and the reviewer decision ID in one snapshot. Workspace, submitter and reviewer filters remain intact. The PostgreSQL regression verifies concurrent approval and rejection of a repeated decision. Local `tests/test_graph_delivery_service.py` output was `3 passed in 1.64s`. `Secret scan clean across 1 commit(s).`

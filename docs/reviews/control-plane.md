# Distributed governance review

**Code Reviewer · G4 · 2026-12-26 · f2bbee5..cb89312**

Reviewed the [brief](../briefs/control-plane.md), [plan](../plans/control-plane.md)
and [ADR 228](../adr/228-control-plane.md) against the diff on disk.

## Findings and scope

No findings. The implementation stays internal pending approval of the public
facade. Defaults and dependencies are unchanged. The operating guide explains
the dedicated writer, recovery by publication at a higher version, and where
local and central evidence can differ.

- Checked competing publications, tenant matching, restricted runtime grants,
  retention and capacity. Acknowledgement locks the same state row that
  publication updates. The disposable PostgreSQL tests cover stale writes,
  competing admissions and revocation across two running processes.
- Traced preflight and final admission through the shared evaluator. Simulation
  substitutes a fixed assignment and avoids both evidence stores. Final
  admission requires local evidence, central confirmation and unexpired access.
- Checked issuer selection against the existing verifier. The selected verifier
  checks the signature, certificate and status before canonical mapping.
  The loopback HTTPS test uses a simulated authority. Separate process tests
  use PostgreSQL.
- Compared named CI requirements with the new tests, including negative
  scenarios. Reviewed README and changelog coverage.

## Execution

Targeted local runs in the disposable lab. Both runs emitted the pytest-asyncio
warning about unset `asyncio_default_fixture_loop_scope`. Terminal results follow.

```text
$ python -m pytest -o addopts= -q tests/security/test_{distributed_policy,federated_tokens}.py tests/autonomy/test_federated_listener.py tests/test_engineering_evidence.py
....................................................................     [100%]
68 passed in 5.49s

$ python -m pytest -o addopts= -q tests/durable/test_policy_authority.py tests/durable/test_policy_nodes.py
.....                                                                    [100%]
5 passed in 0.66s
```

## Verdict

- [x] G4 pass for internal qualification. Full regression and security sign-off remain with G5.

# G4 code review · Guarded workflow qualification

Code Reviewer · 2026-12-25 · [Brief](../briefs/graph-qualification.md) · [Plan](../plans/graph-qualification.md)

**Pass.** No findings in `3d78f81..6ce9269`. I also reviewed and reran the upgrade probe with the subsequent annotations and error-code assertion in blob `9eee80f`.

## Scope and checks

- The shell driver extracts the pinned baseline locally, starts a private socket-only database and stops it on exit. The probe checks which package was loaded and requires assertions. It verifies receipt identity, legacy completion, preserved guarded history and refusal after revocation across client rollback.
- The original single-worker resume case remains. The race synchronizes independent processes after registration and checks both worker outcomes, the exact execution key and amount, persisted receipt and event counts. Unexpected exceptions fail the child. A synchronized start cannot guarantee a specific database interleaving.
- Chrome exercises keyboard navigation at 320 pixels, including rule editing, validation, version comparison, pinned audit and focus restoration. This check covers keyboard interaction only. Package installation, broader integration, security and compliance belong to G5.
- Changes are confined to documentation and qualification tests. No runtime contract or dependency changed.

## Local evidence

Output excerpts from the private PostgreSQL lab and headless Chrome. Pytest also warned about the unset `asyncio_default_fixture_loop_scope`.

```text
$ bash tests/durable/qualify_upgrade.sh
waiting for server to start.... done
server started
Baseline queued legacy work without guarded tables
Repeated install, paused, approved, dispatched once and retired plan
Previous client recovered identical receipt and completed pending work
Guarded status unchanged after rollback and new admission refused
waiting for server to shut down.... done
server stopped

$ python -m pytest -q -o addopts="" tests/durable/test_guard_processes.py
..                                                                       [100%]
2 passed in 1.06s

$ node tests/designer/browser.mjs
Designer browser walk passed
```

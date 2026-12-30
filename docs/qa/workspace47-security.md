# Phase 47 G5 security review

**Decision — approve the private synthetic preview** at `706b6dd8..d5ed767b` against the Phase 47 brief, plan and ADR 260. No blocking findings in the change. Current dependency advisory coverage remains a separate CI requirement before release.

The assets are synthetic questions, drafts, review decisions, receipts and launch keys. The trust boundaries are the loopback listener, role-bearing browser requests and a dedicated directory controlled by the trusted OS owner. The main risks are exposing unsubmitted text, recording a decision against the wrong revision or recovering unsafe state.

- The listener checks local origin, bearer identity, framing, size and JSON depth. The author alone can start a turn. Parent and revision checks run under the state lock. Reviewer snapshots omit history. The fixed lookup accepts no client tool instructions. JSON framing and DOM text rendering keep answers out of executable markup.
- Directory-relative operations use fixed names, a directory lock, no-follow opens, ownership and permission checks, and single-link regular files. The 8 MiB snapshot is checked against the live copy and validated at startup. The staging file is synced before replacement and the directory is synced before acknowledgment. After an uncertain write, reopen and read the authoritative state. The checksum protects against accidental corruption. The OS account owner can still alter plaintext.
- Launch keys rotate. The terminal operator sees both by design. Observe receives generated identifiers and fixed event metadata. Only aggregate counts reach authenticated clients. The public mode response reveals a boolean. The restart test uses a subprocess argument list and kills only its own launcher.

## Local evidence

```text
$ python tools/check_secrets.py --base "$(git rev-parse 706b6dd8)"
Secret scan clean across 7 commit(s).
$ python -m pytest -o addopts= -q tests/test_workspace_*.py
........................................................................ [ 80%]
..................                                                       [100%]
90 passed in 0.70s
$ python -m pip check
No broken requirements found.
$ (cd apps/maple-web && npm audit --offline --ignore-scripts)
found 0 vulnerabilities
```

The focused tests exercised process death, key expiry, receipt stability, denied roles, stale revisions, competing writers, unsafe files, corruption and failed replacement. Pytest also emitted the existing asyncio fixture scope deprecation warning. A separate credential-pattern scan of all 18 changed working files and outgoing additions returned zero matches.

No manifest or lockfile changed. The offline npm result does not establish current advisory coverage. Python package consistency was checked locally. `pip-audit` was unavailable and external network access was excluded. Retain the online Web and Python advisory checks in `.github/workflows/security.yml`.

# Engineering checks for a MAPLE change

Phase 1 of the [engineering controls assessment](reviews/engineering-controls-2026-12-26.md) covers repository checks. Apply these checks to changes targeting main. Use the latest commit and require all four outcomes. A pull request changing a workflow, test selection or expected result needs independent review of that change.

| Check to require | Owner | Evidence |
|---|---|---|
| [CI Summary](../.github/workflows/ci.yml) | Core maintainers | Formatting, lint, types, runtime preflight through the Python matrix, package build and live NATS |
| [security](../.github/workflows/security.yml) | Security reviewer | Python dependency audit and Bandit findings |
| [Durable runtime (PostgreSQL 17)](../.github/workflows/durable.yml) | Database and runtime maintainers | Secure broker tests, PostgreSQL, worker isolation and recovery drills, upgrade and rollback, required test results |
| [Applications (Web, Designer, Bot)](../.github/workflows/applications.yml) | Application maintainers | Bot installation, credential controls, incident reporting, human approval, Web and Designer browser behavior |

Repository administrators must select these four checks in the main branch ruleset after a successful hosted run. Require up-to-date branches and independent review of changes to the checks. Workflow files alone do not enforce branch protection. Verify the rules on the repository before relying on them. The matrix covers Ubuntu Python 3.10–3.12 and macOS and Windows Python 3.12. The application and durable checks target Ubuntu with Python 3.12.

## Reproduce the application job

Use a clean checkout and a fresh virtual environment. Install Node 22 or later, npm and Google Chrome. Dependency installation needs package access or a prepared cache. The script recreates the Web dependency directory with npm ci. Run from the repository root on Linux.

```sh
python -m pip install --only-binary=:all: --no-deps -r tools/durable-ci.lock
python -m pip install --no-deps . ./apps/maple-bot
python -m pip check
bash tools/check_applications.sh
```

The Bot check uses a bundled document from outside the checkout. The browser walks use synthetic data on loopback. The Web walk sends browser messages to Core for validation. Designer exercises a local workspace. Browser support for these checks is limited to Chrome.

## Verify approval and recovery

[Local HITL](local-guardrails.md) must pause before payment and require new review after an amendment. [Distributed HITL](distributed-guardrails.md) must dispatch once under concurrent review, request review after expiry and allow a different process to consume a persistent decision. The [evidence checker](../tools/check_test_evidence.py) requires these cases and the named modules even if pytest would otherwise return success.

For the full durable job follow the [workflow](../.github/workflows/durable.yml) in a disposable environment with PostgreSQL 17, NATS and full Git history. To run the migration rehearsal separately as an unprivileged user with PostgreSQL binaries on PATH, use `bash tests/durable/qualify_upgrade.sh`. It starts a private socket-only lab, uses 7783d26 as the old client, stops the server and prints the retained lab path. Keep the directory private. Verify the old receipt and guarded state after rollback.

## Investigate a failed check

1. Compare the failing commit with the base. Inspect the first failing step. Missing infrastructure, an empty report or skipped required tests block the relevant job.
2. Run the same selection with a new XML file. Use `python tools/check_test_evidence.py applications REPORT.xml` or `python tools/check_test_evidence.py durable REPORT.xml`. Keep raw artifacts private. A passing report confirms recorded outcomes and cannot establish source integrity.
3. Fix the underlying cause and add a regression. Record the owner, affected check, reason, compensating control, human decision and expiry for any proposed exception. Never silently remove a failing test. Recheck the final commit.

The broader Python matrix can have platform or optional-dependency skips. Review those separately. These checks provide no repository-wide coverage floor, production recovery target, external identity validation, language certification, supply-chain inventory or deployment approval. Track these in the assessment and release checklist.

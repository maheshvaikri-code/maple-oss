# MAPLE launch helpers

Use these local Python checks before rehearsing a demo. They exercise a few
Core operations without starting a hosted service. A successful run says
nothing about release readiness.

## Available local checks

From the repository root, use a Python environment with the
[Core dependencies](../pyproject.toml) installed and assertions enabled.

```bash
python LAUNCH/quick_test.py
python LAUNCH/test_demo.py
```

1. Check the [quick test](quick_test.py) for `4GB = 4294967296`, message
   construction and link ID handling.
2. Check the [demo imports](test_demo.py) for the three priorities, both
   `Result` branches and the resource and security imports.
3. Read both summaries. These scripts catch exceptions and can exit with
   status zero after printing a failure. Stop on a failed check.

## Architecture

```mermaid
flowchart TD
    Q[quick_test.py] --> M[Core types and messages]
    D[test_demo.py] --> M
    D --> I[Result, resources and security]
    F[final_test.py] --> M
    F --> B[In-memory broker]
    F -->|After four checks pass| S[Root comprehensive test suite]
    S --> R[Local JSON report]
```

## Validation workflow

The optional [final test](final_test.py) checks a broker send, size parsing,
the builder and link methods. The broker check verifies the shape of a
message ID. It has no receiving agent to confirm delivery.

```mermaid
sequenceDiagram
    participant F as final_test.py
    participant B as MessageBroker
    participant S as Root test suite
    F->>B: Connect to memory://test and send TEST
    B-->>F: Message ID
    F->>F: Check ID, size, builder and link
    alt All four checks pass
        F->>S: Start Python subprocess with 300 second timeout
        S-->>F: Output and exit status
    else A check fails
        F->>F: Report failure and exit 1
    end
```

The [root suite](../tests/comprehensive_test_suite.py) can overwrite
`maple_test_report.json` at the repository root. Use a disposable checkout
for that path. The wrapper's hard-coded “32/32” banner is historical. Use
the suite's own results and [QA records](../docs/qa/) for evidence.

## Publication boundary

[Launch copy](LAUNCH_PACKAGE.md) contains historical drafts and placeholders.
Do not use it to substantiate benchmarks, customer stories, production use
or compliance. The [external-phase plan](../docs/plans/maple-publication-website-cloud-registry.md)
keeps publishing and deployment subject to separate approval.

## Changelog

The [2.2.0 checklist](../docs/releases/v2.2.0.md) records changes to
configuration validation and broker behavior since the
[2.0.0 checklist](../docs/releases/v2.0.0.md). See the [changelog](../CHANGELOG.md)
and [project overview](../README.md) for newer development work beyond
these checks.

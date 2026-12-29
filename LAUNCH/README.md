# MAPLE launch helpers

Before rehearsing a demo, check whether this checkout can build a message
and load the Python APIs the demo uses. Both checks use synthetic data in
one process. They require no credentials, broker service or listening port.

## Available local checks

Use the [Core development environment](../README.md#installation) from the
repository root. Keep Python assertions enabled. The quick test relies on
them, so omit `-O` and leave `PYTHONOPTIMIZE` unset.

```sh
python -B LAUNCH/quick_test.py
python -B LAUNCH/test_demo.py
```

**Read both summaries.** The scripts catch exceptions and can exit zero
after reporting a failure. For each script, check the following lines.

| Script | Expected evidence | If it fails |
| --- | --- | --- |
| [quick_test.py](quick_test.py) | `4GB = 4294967296`, successful builder and link checks, then `Ready to run full test suite: YES` | Start with the first failed import or assertion. The script stops checking at that point. |
| [test_demo.py](test_demo.py) | `HIGH`, `MEDIUM`, `LOW`, both Result checks print `True`, then `ALL IMPORTS SUCCESSFUL!` | Check the active environment and the named import. Resource and security checks only load classes. |

The demo script prints a command relative to this folder. From the repository
root, the file it refers to is [LAUNCH/killer_demo.py](killer_demo.py).
For a small test that actually receives a reply, follow the
[Core quick start](../README.md#quick-start).

## Architecture

The scripts put the checkout on Python's import path. A passing run
therefore describes the local source tree. To assess a built distribution,
use the [offline build checks](../docs/evidence-verification.md).

```mermaid
flowchart LR
    Q[quick_test.py] --> M[Core types and messages]
    D[test_demo.py] --> M
    D --> I[Result, resources and security]
    F[final_test.py] --> M
    F --> B[In-memory broker]
    F -->|Four checks pass| S[Root comprehensive suite]
    S --> R[Local JSON report]
```

## Validation workflow

The optional [final_test.py](final_test.py) runs a broader check. Use a
disposable checkout because it switches to the repository root and the
[root suite](../tests/comprehensive_test_suite.py) can overwrite
`maple_test_report.json`. The similarly named [local tests folder](tests/)
is separate.

```mermaid
sequenceDiagram
    participant F as final_test.py
    participant B as MessageBroker
    participant S as Root test suite
    F->>B: Connect to memory://test and send TEST
    B-->>F: Message ID
    F->>F: Check ID, size, builder and link
    alt All four checks pass
        F->>S: Start subprocess with 300 second timeout
        S-->>F: Output and exit status
    else A check fails
        F->>F: Skip the suite and exit 1
    end
```

The broker check accepts a nonempty string ID. No receiver confirms
delivery. The wrapper prints a fixed “32/32” banner on a zero suite exit
code. Use the suite's own results and [QA records](../docs/qa/) for counts.

## Publication boundary

[Launch copy](LAUNCH_PACKAGE.md) contains historical drafts and placeholders.
Keep benchmark, customer, compliance and production claims out of a rehearsal
unless you can substantiate them independently. Publishing and deployment
require separate approval under the
[external-phase plan](../docs/plans/maple-publication-website-cloud-registry.md).

## Changelog

[Core 2.2.0](../docs/releases/v2.2.0.md) added configuration checks at
construction and a file broker for processes on one host. The wrapper
still uses the in-memory broker. See the [project changelog](../CHANGELOG.md)
for subsequent work and the [runtime guide](../docs/runtime-guide.md) to
choose a transport for a larger rehearsal.

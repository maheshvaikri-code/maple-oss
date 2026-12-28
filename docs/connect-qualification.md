# Qualifying local MAPLE Connect lookups

Run this check from a trusted MAPLE checkout on a POSIX host with Python 3.10 or later and the project's runtime dependencies. It accepts no parameters and needs no key, account or existing snapshot.

~~~sh
python -m tools.connect_qualification
~~~

A successful run returns exit code zero and one aggregate receipt.

~~~json
{"checks":9,"connectors":3,"passed":true}
~~~

Each worker checks the shipped declarations before calling a single built-in handler. The check compares the returned row and its types, asks for an ID with different capitalization and then supplies an invalid snapshot. It checks that the lookup leaves the fixture unchanged.

| Operation | Expected hit | Miss | Malformed source |
| --- | --- | --- | --- |
| catalog.lookup | CSV quantity as text | No row | local_error |
| records.lookup | JSON stock flag as a boolean | No row | local_error |
| inventory.lookup | SQLite quantity as an integer | No row | local_error |

~~~mermaid
sequenceDiagram
    participant S as Supervisor
    participant W as Fresh Python worker
    participant L as Built-in lookup
    loop Each fixed operation
        S->>W: Start in a new private directory
        W->>W: Check declarations and create fixture
        W->>L: Query exact ID and different-case ID
        L-->>W: Typed row then no row
        W->>L: Read malformed fixture
        L-->>W: Reject invalid data
        W-->>S: Operation name and OK
        S->>S: Check exit status and both streams
    end
    S-->>S: Emit aggregate only after all pass
~~~

## Operating boundaries

The local supervisor uses a fresh isolated Python interpreter per operation and supplies no ambient credentials. Local workers retain OS access under the invoking user. Use trusted dependencies and a trusted checkout. Never substitute an external handler. The trial does not enforce isolation for the normal Connect runtime.

In hosted CI the installation check runs the same trial against the installed wheel in a separate Docker invocation. The non-root container has a read-only root, private temporary storage, no external network, no Linux capabilities and bounded resources. The Kubernetes installation test separately checks Core startup.

Treat any nonzero exit, unexpected receipt or interrupted run as incomplete qualification. Check Python dependencies and access to private temporary storage. Reproduce with the focused tests below. Do not log worker payloads or bypass a failed check. To withdraw the trial, revert its source and installation changes together. Existing connector grants and installations require no migration.

~~~sh
python -m pytest -o addopts= -q tests/test_connect_probe.py tests/test_connect_qualification.py tests/test_connect_installation.py
~~~

The [inventory](connect.md) describes all packaged operations. This trial covers only three built-in handlers. It grants no partner certification or execution authority. Third-party plugin containment and partner-specific acceptance remain separate work.

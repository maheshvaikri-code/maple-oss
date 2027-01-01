# Graph restart safety checks

## Launcher loss

The standalone probe spawned a child with a private stop event. The child checked that its parent was alive, acknowledged via pipe and waited in bounded intervals. Its launcher exited abruptly without setting the event. The child reported the following.

```text
worker detected launcher exit
```

The baseline included the Studio home, delivery service and controls. The post-change run covered the delivery service, controls and a new parent loss regression. The upgrade and rollback probe used a separate socket-only cluster and the historical client.

```text
7 passed in 9.61s
5 passed in 4.19s
Success: no issues found in 8 source files
Web audit passed.
Python audit covered 72 packages.
```

The audit checks used local reports. This probe establishes cooperative stopping between transitions only. It does not prove persistence, remote isolation, fencing of an already dispatched effect or recovery of a lost database.

    Baseline queued legacy work without guarded tables
    maple.upgrade.v1 seed
    Repeated install, paused, approved, dispatched once and retired plan
    maple.upgrade.v1 upgrade
    Previous client recovered identical receipt and completed pending work
    maple.upgrade.v1 rollback
    Guarded status unchanged after rollback and new admission refused
    maple.upgrade.v1 inspect
    Private lab retained at /tmp/maple-upgrade.hrWaT8YB
## Qualification protocol

The launcher restart test exercises Studio, its private listeners, the stored plan and independent decisions. The site probe separately tests a guarded graph across a database restart. It has one coordinator and two single-operation child processes. The first accepts 20 and returns 21. The coordinator commits the first transition, verifies the next node and restarts its private PostgreSQL server. It requires identical status from the reopened database, registers another worker identity and sends 21 to the second process. Completion requires 42, exactly two transitions and a refused duplicate dispatch.

For the private multi-host exercise the coordinator keeps registry tokens, approvals and database access on the Mac. SSH uses pinned host keys and no forwarding. Each child accepts only the fixed arithmetic frame. This tests remote execution of synthetic handlers. It does not test a remote PostgreSQL writer, independent remote MAPLE installations or high availability.

Run the local checks with PostgreSQL 17 and the Studio test environment.

```sh
python -m pytest -o addopts= -q tests/test_studio_graph_restart.py tests/test_studio_graph_cluster.py tests/test_graph_restart_site.py tests/test_graph_operations.py
```

## Local results

A separate database per environment retained a paused visit, a granted but unconsumed decision and an uncertain synthetic dispatch. The recovered release referenced the original simulation despite later simulations. The suite checked refusal of an old approval key, stale request ID and attempted binding changes. The final completed receipt remained identical. A simulated fingerprint mismatch prevented either of two subsequent startups from opening a listener. PostgreSQL checks also covered missing directories, ownership and permissions, links, changed configuration, active servers, changed major version and swapped scopes.

The browser rehearsal used three separate launcher processes and fresh browser contexts. An early run attempted to fill a form during a queue refresh and no approval was sent. The final test waits until the queue is interactive, then requires a recorded decision. Project history was checked in both persistence modes, including 390, 1280 and 1440 pixel widths, both themes and simulated 200% zoom. The reviewer sees an explicit notice when a release can resume saved work.

Local checks included Black, isort, Flake8 and mypy on nine Python files, Bandit on the implementation modules, syntax checks on four JavaScript modules, pinned design reference verification and existing web and Python dependency audit reports. PostgreSQL 17.12 was the tested version. No online scan, load soak or production service was involved.

```text
Graph restart passed · three launchers, fresh approvals, one invoice and the original receipt
Graph home passed · draft recovery and repair, comments, promotion, staging isolation and reflow
Graph lifecycle passed · saved simulation, independent release and run approvals, key retry, reopened receipt, keyboard, themes and reflow
Worker controls passed · independent key, pause, resume, admission, event timing, retry, themes and keyboard
1839 passed in 181.56s (0:03:01)
```

The site probe completed locally with two child processes. Physical host qualification requires a fresh monitored window. No remote result is claimed here.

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

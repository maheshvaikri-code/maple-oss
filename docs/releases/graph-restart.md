# Worker shutdown change

Use the normal local launcher with a matching checkout and synthetic inputs. Stop existing sessions normally before switching builds. Workers created by earlier launchers retain the earlier behavior. Roll back by switching to the previous build for a fresh disposable session. No schema or deployment migration is required for parent-loss detection.

## Recovery mode

Follow [the restart rehearsal](../graph-restart.md) using a new private directory. The recovery-enabled home must remain paired with a compatible launcher. For rollback, close the session, preserve the full directory offline and use a distinct disposable exercise for the previous build. Never point an older build at a recovery home. Reopening requires compatible PostgreSQL binaries and fresh review. No schema is migrated on a preexisting production cluster.

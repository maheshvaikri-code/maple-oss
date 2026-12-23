# Recover a coordination checkpoint

Use this opt-in module when a trusted workspace has a designated replacement
login. A crash or timeout by itself leaves the original owner in charge.
Recovery requires committed removal of the original login's
`worker` / `coordination` grant in the same workspace. Disabling login alone
does not trigger a transfer. The whole workspace can read checkpoints.

## Configure while both logins are available

Use separate `Database` connections for the schema owner (`admin`) and two
existing PostgreSQL logins (`first` and `second`). Reapply grants after
installation so the successor can execute the new function.

```python
from maple.durable.coordination import Coordination, install_coordination
from maple.durable.succession import Succession, configure_successor, install_succession

admin.install()
install_coordination(admin)
install_succession(admin)
for login in (first.user, second.user):
    admin.grant(login, "lab", "worker", "coordination")

Coordination(first, "lab").checkpoint("job", {"page": 3}, expected=0)
configure_successor(admin, "lab", "job", first.user, second.user)
scan = Succession(second, "lab")
assert scan.recover() == []
```

The additive installer is repeatable. Configuration sets one replacement per
workspace and key. Reconfiguration replaces the rule and enables it again.
The rule follows subsequent checkpoints by the same owner. Any intervening
ownership change expires it, even if the work later returns to that login.
Use the same workspace, key and login formats as coordination and grants.
`DurableError` codes include `UNTRUSTED_SCHEMA` for unauthorized administration,
`INVALID_OPERATION` for malformed rules or identical logins, `STALE_VERSION`
for absent or mismatched assignments and `FORBIDDEN` for missing authority
or unsupported scan isolation. Use READ COMMITTED.

## Poll and reconcile

After the administrator removes the first login's grant and commits, the
successor can poll independently.

```python
for key in scan.recover():
    checkpoint = Coordination(second, "lab").work(key)
    if checkpoint and checkpoint.owner == second.user:
        # Reconcile outstanding effects before advancing at checkpoint.version.
        assert checkpoint.value == {"page": 3}  # single-job example
```

Each scan returns up to 32 newly recovered keys. Repeat periodically even
after an empty response because other transactions may hold rule locks.
No daemon runs automatically. A missing successor or missing grant leaves
the checkpoint in place. Regranting an old owner after transfer leaves the
new owner in control.

A scan takes a shared table lock on **all** `maple_v1.grants` until commit
to serialize absent-grant checks against regrant. Grant writes in every
workspace can wait behind it. Keep transactions short, restrict database
access to trusted participants and enforce transaction time limits on the
server. Monitor lock waits and size tests for retained history. The page
limit bounds results, not the number of versions examined.

On timeout or a lost commit response, a second poll may return no keys.
Read known keys with `work()` and have the operator inspect durable history
for unreported transfers. Each recovery appends the unchanged payload.
The new actor and owner are the successor. The immediately preceding
version records the old assignment. For the example, the owner can query

```sql
SELECT n.item, p.version AS previous_version, p.owner AS previous_owner,
       n.version, n.actor, n.owner, n.recorded_at
FROM maple_v1.coordination_versions n
JOIN maple_v1.coordination_versions p
  ON (p.workspace,p.kind,p.item,p.version) =
     (n.workspace,n.kind,n.item,n.version-1)
WHERE n.workspace='lab' AND n.kind='work'
  AND n.actor=n.owner AND p.owner<>n.owner
ORDER BY n.item,n.version;
```

Check current ownership and reconcile external effects separately. Recovery
does not make external actions safe to replay.

## Suspend or roll back

As schema owner, commit the following for the example rule. Verify one row
was returned and check current ownership for any already committed transfer.

```sql
UPDATE maple_v1.succession_rules SET enabled=false
WHERE workspace='lab' AND item='job'
RETURNING previous, successor, since_version;
```

To retire this feature, stop polling, suspend affected rules, drain active
transactions and retain coordination history, rules and the matching SDK.

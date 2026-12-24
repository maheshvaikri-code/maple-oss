# Check a durable request across two logins

Use a fresh, disposable workspace for each exercise. Run from the same
checkout with the durable driver installed on each host. Choose a common
32-character lowercase hexadecimal exercise ID, for example with
`python -c 'import uuid; print(uuid.uuid4().hex)'`. As the isolated database
owner, run `Database.install()`, then `install_exchange(db)`, then grant
both existing logins access with
`db.grant(login, "site_" + exercise, "worker", "continuity_mail")`.
The commands below never provision access.

Configure each process through `Database.from_env()`. Set
`MAPLE_PG_DATABASE`, `MAPLE_PG_USER` and either a private `MAPLE_PG_SOCKET`
or `MAPLE_PG_HOST`, `MAPLE_PG_PORT`, `MAPLE_PG_CA` and a securely supplied
`MAPLE_PG_PASSWORD`. Use a hostname covered by the certificate. Keep
credentials out of arguments and reports. Use distinct logins of up to
63 lowercase ASCII letters, digits or underscores, starting with a letter
or underscore.

Set `EXERCISE` to the same ID in both shells. Set `REQUEST_ID` on both
hosts from the first JSON receipt. Use the sender login on the client
and the runner login on the worker.

```sh
# Client
python -m tools.site_exchange send --exercise "$EXERCISE" --client sender --worker runner

# Worker
python -m tools.site_exchange reply --exercise "$EXERCISE" --client sender --worker runner --request-id "$REQUEST_ID"

# Client
python -m tools.site_exchange verify --exercise "$EXERCISE" --client sender --worker runner --request-id "$REQUEST_ID"
python -m tools.site_exchange send --exercise "$EXERCISE" --client sender --worker runner
```

Require exit 0 and the same JSON `request_id` (canonical lowercase UUIDv4)
on all four calls. Send uses the exercise as its submission key. The
recipient answers only a single pending request matching the sender,
ID and synthetic body containing the exercise and both logins. Verify
reads the sender's status and checks the full echo and request ID.
A second send must recover the original ID. A second reply after completion
fails with `REQUEST_MISMATCH` because the queue is empty.

Failures emit a JSON `error` code on stderr. Exit 2 means invalid arguments.
Exit 1 covers login, permission, database, queue or content errors. Check
the login and grants first. For `NOT_COMPLETE`, check the worker step.
After an uncertain commit, repeat send with the same inputs or check
the reply via verify before retrying the worker. Each operation uses
the driver's 10-second socket timeout and 8-second statement timeout.
There is no automatic retry.

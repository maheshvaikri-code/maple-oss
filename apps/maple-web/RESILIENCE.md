# Independent Observe collectors

Use this private preview when two collectors need separate disks. Keep the [operations guide](OPERATIONS.md) for its role and dashboard instructions. Each host runs its own loopback listener and ledger. The sender replicates immutable events. Reads switch manually. Alert histories are local, so designate one authority for response and forwarding. No consensus, read repair, automated promotion or recovery of a destroyed acknowledged copy is provided.

## Rehearse a failure locally

Run in a private POSIX account with Core available. Keep stable local directories on encrypted storage with no untrusted writers. Use the same producer grant and random key on both trusted hosts. Never share a ledger file. The following uses temporary directories for a rehearsal. Use persistent paths for actual operation.

```sh
cd apps/maple-web
export PYTHONPATH="$PWD:$PWD/../..:$PWD/../maple-bot/src"
umask 077
lab=$(mktemp -d)
mkdir "$lab/a" "$lab/b" "$lab/queue" "$lab/a/demo" "$lab/b/demo"
python -c 'import secrets,sys;sys.stdout.buffer.write(secrets.token_bytes(32))' > "$lab/a/demo/mac.key"
cp "$lab/a/demo/mac.key" "$lab/b/demo/mac.key"
python ops.py issue --root "$lab/a" --tenant demo --principal mac --role producer --grant "$lab/a/mac"
cp "$lab/a/mac" "$lab/b/mac"
python ops.py issue --root "$lab/b" --tenant demo --principal lead --role responder --grant "$lab/b/lead"
python ops.py serve --root "$lab/a" --grant "$lab/a/mac" --port 4181 &
first=$!
python ops.py serve --root "$lab/b" --grant "$lab/b/mac" --grant "$lab/b/lead" --port 4182 &
second=$!
replicate() {
  command_name=$1
  shift
  python resilience.py "$command_name" --directory "$lab/queue" --tenant demo --producer mac --port 4181 --port 4182 "$@"
}
```

Wait for both URLs. To simulate an outage stop only the first process, then run

```sh
kill "$first"
python -c 'import json,time;from maple.observe import Event; print(json.dumps(Event("demo","mac","one","trace",time.time_ns()//1000000,"agent","ok","cost").to_dict()))' | replicate enqueue --key "$lab/a/demo/mac.key"
replicate drain --grant "$lab/a/mac"
python ops.py serve --root "$lab/a" --grant "$lab/a/mac" --port 4181 &
first=$!
```

After startup repeat `replicate drain --grant "$lab/a/mac"`. Expect one confirmation and zero pending. Stop the rehearsal with `kill "$first" "$second"`. Retain private state under operator policy.

Use authenticated host-key-pinned tunnels for remote sites. Pin both ends of each tunnel to loopback. Only the trusted collectors may occupy those ports. The sender cannot authenticate a port owner or detect two ports pointing to one ledger. Both sites share producer trust. Synchronize clocks. Provision the same grant and key using a private channel, initialize each ledger with a local grant issuance and reload listeners on credential changes.

Each enqueue acknowledgement covers one committed v1 JSON line, up to 16 KiB with an 11,000-byte signed limit. Retry uncertain input with identical IDs and content. When 10,000 events are pending, preserve unsent input upstream. Keep the same queue directory, port order, identity and signing key across restarts. Drain before key rotation. Use a fresh directory for the new key. Refresh expired grants without changing the queue. Never prune collector replay history past outstanding events. Monitor disk, oldest queued input and pending count.

Each drain attempts up to 20 events per leg by default. Use `--limit` from 1 to 1000. Exit 0 means no backlog at the final check, 3 means pending rows and 2 means a command error. A failed response stops that leg at the first gap. The other leg continues automatically within the same invocation. The operator schedules retries with backoff and jitter within the 60 request per minute gateway budget. Investigate persistent gaps for invalid grants, capacity, conflicts or retention. This command does not run a background service.

## Exchange a provider credential

Only a trusted operator may configure the endpoint, choose the grant output and invoke this command. Use separate 0600 files under a 0700 directory. Configure a single exact identity per mapping. Provide an HTTPS introspection URL in `endpoint`, its separate authorization token in `bearer`, and nonempty strings for `issuer`, `audience`, `subject`, `tenant`, `principal` and `role`. Restrict outbound access to trusted providers. Supply the user's opaque token as visible ASCII in a separate credential file with an optional final newline.

```sh
python resilience.py exchange --root "$lab/a" --config "$lab/mapping" --credential "$lab/credential" --grant "$lab/session"
```

The command contacts the configured provider. Require active status, exact string issuer, audience and subject, valid times and integer expiry. Only viewer and responder mappings are accepted. The local grant expires within five minutes or sooner with the provider token. Start a collector with the resulting grant included via `--grant`. Existing processes need a restart to load it. Removing the private grant revokes it locally. Provider revocation alone can lag until expiry. This is an operator exchange for an existing login. Interactive browser sign-in and continuous revocation checks remain out of scope.

## Forward one incident

On the designated authority use a local responder grant and the incident ID from `ops.py incidents`. Provide a separate private JSON file with exactly `tenant`, `url` (trusted HTTPS DNS host on port 443 with simple slash path) and `key` (dedicated random 32 bytes as lowercase hex). Restrict outbound access to that receiver.

```sh
python resilience.py forward --root "$lab/b" --grant "$lab/b/lead" --config "$lab/hook" --id "$incident_id"
```

Preview is local. Only add `--deliver` with authorization to send the current state externally. Recheck the state before retrying an ambiguous outcome. The compact JSON POST contains tenant, id, state, queue and code. Verify X-Maple-Signature against the exact body using HMAC-SHA256 with prefix `sha256=` and lowercase hex. Recompute Idempotency-Key as the SHA256 hex digest of `tenant:id:state`. Persist deduplication and reject state regressions before acknowledging with 2xx. No redirects or automatic retry. No live provider or receiver was used in local qualification.

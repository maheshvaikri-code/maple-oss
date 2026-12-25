# MAPLE Observe · distributed operations preview

For separate storage and durable replication use the [resilience guide](RESILIENCE.md).

Run two independent collector processes on **one trusted POSIX controller**, with a local SQLite ledger per tenant. Each process can ingest, route alerts and serve the existing dashboard. A second process covers collector failure. The host, disk and operator account are still shared failure domains. Keep all listeners on loopback. Never put these ledgers on network storage.

## Start a private lab

From the repository root use Python 3.11+ with Core available. Use separate private paths for each trial. The following commands create local credentials for one synthetic tenant.

```sh
cd apps/maple-web
export PYTHONPATH="$PWD:$PWD/../..:$PWD/../maple-bot/src"
umask 077
lab=$(mktemp -d)
mkdir -m 700 "$lab/demo"
python -c 'import sys,secrets;sys.stdout.buffer.write(secrets.token_bytes(32))' > "$lab/demo/mac.key"
python ops.py issue --root "$lab" --tenant demo --principal mac --role producer --grant "$lab/mac"
python ops.py issue --root "$lab" --tenant demo --principal analyst --role viewer --grant "$lab/analyst"
python ops.py issue --root "$lab" --tenant demo --principal lead --role responder --grant "$lab/lead"
python ops.py serve --root "$lab" --port 4181 --grant "$lab/mac" --grant "$lab/analyst" --grant "$lab/lead" &
first=$!
python ops.py serve --root "$lab" --port 4182 --grant "$lab/mac" --grant "$lab/analyst" --grant "$lab/lead" &
second=$!
```

Wait for both loopback URLs. In a dedicated browser profile open one of them. Paste the analyst grant's token into the existing console. Take only the token field from the private JSON file. Keep grants, signing keys and tokens out of browsers other than the intended viewer login, process arguments, logs and screenshots. Refresh or switch URLs manually for a dashboard outage.

| Role | Allowed operations |
|---|---|
| producer | Submit signed events under the principal's own producer ID and tenant |
| viewer | Read tenant scorecards |
| responder | Read tenant scorecards, list and scan incidents, acknowledge and resolve |

The operator verifies identity before issuing a grant. This is named bearer authorization. It does not authenticate against an external identity provider. Each start pins up to 32 distinct tenant/principal pairs and unique signing keys. Use the same grant list on both collectors. Share only protected copies with the intended principal. Keep the authoritative files under operator control. Never give remote clients write access to them. A grant is valid for 900 seconds by default, configurable with --ttl from 1 to 3,600 seconds. Removing or moving the authoritative file denies subsequent requests on both processes. Stop both processes to rotate keys or update membership. Replace all matching client copies before restarting. Do not restore revoked files. Previous sessions remain invalid when their grants are absent. Existing rendered reports can remain visible until close, refresh or expiry.

## Stream and replay

The optional qwen probe makes one fixed synthetic request to the operator's SnapLLM qwen3-8b endpoint at 127.0.0.1 port 6930. It writes only an Observe v1 metadata line. Use a fresh output name. No retries or external fallback. Without SnapLLM, substitute NDJSON from a trusted producer with the matching tenant and principal.

```sh
python ops.py qwen --tenant demo --principal mac --output "$lab/events.ndjson"
python ops.py stream --grant "$lab/mac" --key "$lab/demo/mac.key" --port 4181 --port 4182 < "$lab/events.ndjson"
python ops.py incidents --grant "$lab/lead" --port 4182
```

Each UTF-8 line is one [Core Event](../../docs/observe.md) including version 1. Limit each line to 16 KiB and the signed body to 11,000 bytes. The processor signs and sends immediately, then waits for a matching SHA-256 receipt before reading another line. One fallback attempt uses identical signed bytes on transport failure, malformed success, throttling or server error. Authentication and validation refusals stop delivery. Each gateway accepts 60 authenticated requests per minute across all clients. Use only operator-controlled loopback ports and approved private forwarding with identical ports at each end. The listener has no public TLS ingress. Browser telemetry still requires explicit export and signing via the [Enterprise guide](ENTERPRISE.md).

Retain the source until confirmed. If the command exits 2, inspect grant scope, key pin, ledger capacity, retention and incident storage. Replay the same input, preserving event IDs and timestamps. Never regenerate an inference just to retry telemetry. A repeated event reports zero additions. A conflicting event under the same producer and ID is rejected. Commit precedes scanning, so a lost receipt or scan failure can follow a successful commit. Restoring the scanner and replaying repairs missed routing. No autonomous sender spool. To stop this lab use `kill "$first" "$second"` in the original shell after checking they are still your lab processes.

## Incident runbook

The collector scans on ingestion. A responder can also run `python ops.py scan --grant "$lab/lead" --port 4182`. Keep both 24-hour windows available under the ledger retention policy. A cutoff inside those 48 hours blocks complete scans. Scorecards can use shorter windows. Inspect incidents before retrying an uncertain transition.

| Queue | Trigger | First action |
|---|---|---|
| reliability | Error or P95 regression | Inspect affected traces, compare the prior window and stop the affected lab producer if needed |
| quality | Quality drops over five percentage points | Check scored coverage and compare evaluation fixtures before promoting |
| billing | Missing usage or prices | Check provider counts and authorized rates. Never substitute zero |

Treat lost ingestion or isolation issues as immediate operator escalations. For degraded performance, quality or billing, route to the owner of the indicated queue. This preview records internal work only. No messages, pages or external tickets are sent.

```sh
python ops.py incidents --grant "$lab/lead" --port 4182
# Set id to the selected incident ID. Confirm mitigation before resolving.
python ops.py acknowledge --id "$id" --grant "$lab/lead" --port 4182
python ops.py resolve --id "$id" --grant "$lab/lead" --port 4182
```

A tenant's incidents.sqlite3 stores up to 20,000 records including actor IDs and transition times. Active alerts coalesce by group and code. Resolved alerts reopen only for a newer contributing event timestamp. Delayed or same-millisecond evidence cannot reopen that key. Use synchronized clocks. Keep incident records private and back them up separately. At capacity new openings fail, without automatic deletion. Review the operator's retention plan before archiving. Stopping these processes leaves Core events intact.

The [qualification record](../../docs/qa/observe-operations.md) distinguishes the three-host rehearsal from the final local verification.

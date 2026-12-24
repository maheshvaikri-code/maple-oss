# Offline site preflight

Use this advisory check before a synthetic exercise. It reads local files
and runs local system utilities. It never connects to a database or remote
host. Keep all inputs in trusted, private local directories. Use a fresh
working directory for each exercise and set `umask 077` before redirection.

## Prepare a shared exercise

The observer generates a new ID once and records it in the exercise log.

```sh
exercise=$(python -c 'import secrets; print(secrets.token_hex(16))')
printf '%s\n' "$exercise"
```

Give each host owner the same ID, approved wheel and independently verified
release SHA-256 pin over an authenticated channel. Set `exercise` to that ID,
`wheel` to the local wheel path and `pin` to the trusted lowercase hex digest.
Never derive the expected pin from an unverified copy. Run from the installed
kit environment outside any source checkout.

Each owner runs **only the line for their host** and checks for exit 0.

```sh
python -m tools.site_preflight collect "$exercise" "$wheel" "$pin" observer >observer.json
python -m tools.site_preflight collect "$exercise" "$wheel" "$pin" primary >primary.json
python -m tools.site_preflight collect "$exercise" "$wheel" "$pin" standby >standby.json
```

Return the reports to the observer through the authenticated channel.
With synchronized clocks, run this within 15 minutes of the earliest collection.

```sh
python -m tools.site_preflight check "$exercise" "$wheel" "$pin" observer.json primary.json standby.json
```

Require exit 0 and JSON status `preflight_passed`. Help alone prints usage.
Exit 2 indicates bad arguments. Exit 1 indicates rejected files or host facts.
Stop on any failure. Verify the requirements below, correct the cause and
collect all three reports with a new ID.

## Requirements and report format

- Each report is one flat UTF-8 JSON object, at most 4096 bytes. No extra,
  missing or duplicate keys. Values are strings except `collected`, an integer
  Unix timestamp in seconds from zero to 900 seconds before verification.
- `exercise` is 32 lowercase hex characters. `sha256` covers the wheel bytes.
  The wheel must be a regular file up to 64 MiB named
  `maple_oss-X.Y.Z-py3-none-any.whl`. The installed `maple-oss` distribution
  metadata must give the same `version` X.Y.Z. Local kit versions may
  include a `.dev0+g` suffix followed by 7 to 40 lowercase Git hex digits. Reports and wheels cannot be
  symlinks. Parent directories must be trusted.
- Exactly one of each `role` is required. The observer uses `system` Darwin
  with `arch` arm64 or x86_64 and empty `postgres`. Primary and standby use
  Linux with matching x86_64 or aarch64 architecture and matching PostgreSQL
  versions (17.x or 18.x, including the same minor version).
  All hosts require `python` 3.11 or later in the 3.x series.
- Linux probes `postgres`, `pg_ctl`, `pg_basebackup` and `psql` with
  `--version`. For each major (17 first, then 18), it searches
  `/usr/lib/postgresql/<major>/bin` followed by `/usr/pgsql-<major>/bin`.
  Missing tools advance the search to the next directory. All four tools
  must share one directory and version matching the directory major.
  Each probe has a five-second timeout.
- `host` is a distinct SHA-256 fingerprint of the exercise ID followed by
  the normalized Linux machine ID or Mac IOPlatformUUID. Keep reports private.

These unsigned reports depend on honest hosts, trusted tools and accurate
clocks. Keep the exercise log to prevent ID reuse. The check cannot attest
installed code integrity, independent failure domains, KVM isolation, active
database versions, storage durability, network reachability or TLS. Verify
these separately before any staging decision.

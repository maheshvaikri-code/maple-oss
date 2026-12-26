#!/usr/bin/env bash
# Local qualification only. No caller-selected database or network listener.
set -euo pipefail
cd "$(dirname "$0")/../.."
root="$PWD"
lab=$(mktemp -d /tmp/maple-upgrade.XXXXXXXX)
trap 'printf "Private lab retained at %s\n" "$lab"' EXIT
mkdir -m 700 "$lab/base" "$lab/socket"
git archive 7783d26de0cd3257d7e6c7c3f82d961260773118 maple | tar -xf - -C "$lab/base"
unset MAPLE_PG_HOST MAPLE_PG_CA MAPLE_PG_PASSWORD PGHOST PGPORT PGDATA
export MAPLE_PG_SOCKET="$lab/socket/.s.PGSQL.28681"
export MAPLE_PG_USER=postgres MAPLE_PG_DATABASE=postgres
initdb -A trust -U postgres --no-locale -E UTF8 -D "$lab/data" >"$lab/init.log"
pg_ctl -D "$lab/data" -l "$lab/postgres.log" -w -o "-k $lab/socket -p 28681 -c listen_addresses='' -c unix_socket_permissions=0700 -c shared_buffers=24MB" start
trap 'pg_ctl -D "$lab/data" -m fast -w stop; printf "Private lab retained at %s\n" "$lab"' EXIT
cd "$lab"
for stage in seed upgrade rollback inspect; do
    case "$stage" in
        seed|rollback) tree="$lab/base" ;;
        *) tree="$root" ;;
    esac
    PYTHONPATH="$tree" python - "$root/tests/durable/upgrade_probe.py" "$stage" <<'PYTHON'
import subprocess
import sys

subprocess.run([sys.executable, *sys.argv[1:]], check=True, timeout=90)
PYTHON
    printf 'maple.upgrade.v1 %s\n' "$stage"
done

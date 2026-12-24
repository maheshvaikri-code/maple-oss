# Linux pool verification kit

Private trial kit for CPython 3.14 on Linux x86_64 with compatible
manylinux wheels and glibc 2.28 or later. The earlier Mac archive is
separate. Confirm compatibility per host. Never assume a second machine
matches the KVM. Follow the [site plan](plans/pool-site.md) for authorization,
scope, isolation, host limits, fencing and operator stop conditions.

## Offline preparation

Use a new directory with a trusted parent and owner-only access. Before
extraction verify the ZIP using the independently retained SHA-256 digest.
Use only the approved temporary workspace. On aroora the enclosing job
must run under `systemd-run --user --scope -p Delegate=yes` with separate
resource limits and a deadline. Do not wake it for preparation.

Inside the extracted kit, as a non-root lab identity with no production
credentials, use a new virtual environment. Confirm that the bundled
Python and dependency versions are acceptable before installation.

```sh
set -eu
umask 077
sha256sum -c SHA256SUMS
python3.14 -m venv env
. env/bin/activate
python -m pip install --no-index --only-binary=:all: --find-links ./wheels -r pins.txt ./*.whl
python -m pip check
mkdir verification
tar -xzf source.tar.gz -C verification tests tools examples benchmarks pyproject.toml
cd verification
python -m pytest -q -o addopts= tests/durable/test_pool.py
```

This command runs unit checks without a database. Require all 23 to
pass. For a future site trial use the [host inventory](site-preflight.md)
with a fresh exercise ID and independent release pin. Stop if any report
is missing, duplicated or stale. This archive contains no SSH launcher,
host keys, private credentials or database data.

The [pool guide](agent-pools.md) describes runtime integration. Its Mac
installation instructions apply only to the Mac archive. Deployment,
promotion and production use are outside this kit. The KVM exercise used
a transient wheel extraction and a private PostgreSQL 18.7 primary.
Installation through pip was checked by cross-target staging on the Mac.
The live KVM did not use a persistent Python environment.

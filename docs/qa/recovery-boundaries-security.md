# G5 security review of recovery boundaries

**Local lab code approved. Release verification remains incomplete.** The three
new disk crash, wire cut and reseed scripts and their corresponding tests add
no third-party dependency. The offline environment lacks pip-audit. A current
advisory audit remains outstanding before release.

## Scope and assumptions

The assets are the operator's existing clusters, lab receipts and local files.
The entry points are the installed tools on PATH, PostgreSQL responses and
private lab files. The main hazard is stopping or promoting an unintended
cluster. The scripts use fresh private directories, fixed child paths and
Unix sockets with TCP disabled. They accept no external database target.
Local trust authentication assumes a trusted OS account and toolchain.
Retained lab data occupies disk until the operator removes it.

The shared command helper uses argument arrays and a timeout. Disk inspection
restricts device names before invoking diskutil. SQL uses constants or bound
parameters. Replication configuration interpolates only generated paths.
The PID check uses signal zero. Missing fence, replay or receipt evidence
prevents promotion. The relay caps frame length and checks row shape.
Socket timeouts apply per operation, so a stalled partial frame may exceed
the outer loop deadline. The backend is the private lab server. These checks
do not establish production fencing or physical power-loss recovery.

## Local evidence

Pattern scan of the six files and Python import inventory produced

```text
6 files, 0 credential/URL pattern hits
Absolute imports outside stdlib: ['maple', 'pytest', 'tools']
```

No outgoing commits touched these six untracked paths at review time.
The scan covered credential assignments, common key prefixes and URLs.
The existing test requirements include pytest.

```text
$ .venv/bin/python -B -m pip check
No broken requirements found.
$ .venv/bin/python -B -m pip_audit --version
No module named pip_audit
$ .venv/bin/python -B -m pytest -o addopts= -q -p no:cacheprovider tests/durable/test_{disk_crash,wire_cut,reseed}_drill.py
...................s..........................                           [100%]
45 passed, 1 skipped in 0.04s
```

The live wire test requires explicit opt-in. This review ran no live cluster.
Pytest also emitted an existing asyncio fixture scope deprecation warning.

## Integrated follow-up by the release operator

The separate PostgreSQL test environment had pip-audit installed. See
[the integrated report](recovery-boundaries.md) for the live test and
regression counts. The advisory check completed with exit status 0.

```text
$ python -m pip_audit --local --skip-editable --progress-spinner off --timeout 8
No known vulnerabilities found
Name      Skip Reason
--------- -------------------------------
maple-oss distribution marked as editable
```

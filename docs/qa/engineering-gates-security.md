# G5 security review of engineering gates

**Sign-off for the local change** at `655a67f..98dc3c5` against [the brief](../briefs/engineering-gates.md). No blocking security findings. Hosted checks and a current advisory refresh remain necessary before promotion.

The assets are runner credentials, test evidence and the PostgreSQL lab. Pull requests execute repository code, so a contributor changing the checks could also forge evidence. Both workflows use read-only contents access, SHA-pinned actions, no persisted checkout credentials and a 15-minute timeout. No new secret inputs or event strings reach shell commands. Independent review of workflow and test changes remains essential.

The Bash cleanup targets a quoted mktemp directory. The rollback drill uses a fixed Git object, private socket directory and disabled TCP listener. The checker reads up to 16 MiB plus one byte, rejects DTDs and NULs before XML parsing, checks exact required names and rejects unexpected testcase content. It consumes local pytest output. The size limit does not independently bound XML nesting or prove report provenance.

## Local evidence

Using the Python environment at `/tmp/maple-durable-1223/env` and `PYTHONPATH=$PWD`, selected output from `python -m pytest -o addopts= -p no:cacheprovider -q tests/test_engineering_evidence.py` and `python -m pip check` was

```text
26 passed in 2.04s
No broken requirements found.
```

A pattern scan for private keys, provider tokens and credential-bearing URLs covered outgoing patches and the working tree including nonignored untracked files. The three matches are existing example.test credentials and an AWS example key in negative tests.

```text
tests/autonomy/test_mcp_live_discovery.py
tests/autonomy/test_server.py
tests/test_doctrine_state.py
history hits: 0
```

No dependency manifest or lock changed. The local-only Python audit blocked network access during `pip-audit --no-deps --strict --disable-pip -r tools/durable-ci.lock`. I separately checked the local pip-audit cache by canonical package name and version for all lock entries plus nats-py 2.17.0. All 24 PyPI responses had empty vulnerability lists. Selected output from the blocked run, cache inspection and `npm audit --offline --ignore-scripts` in apps/maple-web follows.

```text
RuntimeError: network disabled
cached records checked: 24
found 0 vulnerabilities
```

Offline npm output cannot establish advisory coverage. The Web installation disables dependency lifecycle scripts and automatic audit. Keep the hosted Python audit required and refresh Web advisories separately before release.

## Final review through b961c1b

**Local sign-off stands.** The additional range `98dc3c5..b961c1b` rejects conflicting XML summaries and unexpected text. The durable job now refuses existing paths and dangling symlinks before writing durable.xml under umask 077. The stricter checker runs before the restored legacy readers. This assumes a single trusted writer during the job. The workflow test uses PyYAML BaseLoader to parse strings and collections without constructing Python objects. There are no additional dependency changes. The same token-pattern scan of the incremental Git patches returned `0` matches.

Selected output from `python -m pytest -o addopts= -p no:cacheprovider -q tests/test_engineering_evidence.py tests/test_gate_workflows.py tests/test_quickstart_languages.py`

```text
..................................                                       [100%]
34 passed in 2.38s
```

# Apache adoption security review

No security findings in the staged changes against `4a18029`. The package
manifests add only license metadata and named documents. No dependencies,
install scripts, trust boundaries or privileges changed. The new test reads
fixed repository paths. Credential patterns on added lines returned
`index credential candidates: 0` and `working tree credential candidates: 0`.
`git rev-list --count 4a18029..HEAD` returned `0`.

**Verdict** — Approved for the license changes only. The Python audit in
the project environment completed successfully.

```text
$ /tmp/maple-durable-1223/env/bin/python -m pip_audit --skip-editable
No known vulnerabilities found
Name      Skip Reason
--------- -------------------------------
maple-oss distribution marked as editable
```

**Pre-existing limitation** — At `4a18029`, n8n had no tracked npm lockfile
or shrinkwrap. Its dependencies are unchanged and remain unaudited here.

```text
$ cd n8n-integration && npm audit --offline
npm error code ENOLOCK
npm error audit This command requires an existing lockfile.
```

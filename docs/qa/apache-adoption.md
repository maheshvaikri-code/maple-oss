# Repository license migration checks

December 24, 2026 · [Brief](../briefs/apache-adoption.md) ·
[Code review](../reviews/apache-adoption.md) · [Independent checks](apache-adoption-independent.md)
· [Security](apache-adoption-security.md) · [Release limits](../releases/apache-adoption.md)

The baseline had 185 files referring to the former license. The only
remaining reference is a dependency-policy rule about third-party software.
Removed the old headers in 158 Python files. Added short creator credits
to 34 shipped modules that previously failed the repository attribution
check. Four demo files changed their displayed text. The runtime license
constant changed. The remaining 187 modified Python files matched the
baseline syntax trees after excluding the former notice strings.

## Distribution checks

The new regression failed on the prior license digest. Built a wheel from
the source distribution with offline uv and packaged n8n using
`npm pack --offline --ignore-scripts`. This verified the manifest and
notices only. The n8n frontend was not compiled. The first inspection
attempt included uv's hidden .gitignore file. Restricting inspection
to the three package archives produced the following output.

```text
maple-n8n-nodes-maple-1.1.1.tgz verified license, notices and metadata
maple_oss-2.2.0-py3-none-any.whl verified license, notices and metadata
maple_oss-2.2.0.tar.gz verified license, notices and metadata
No broken requirements found.
MAPLE v2.2.0
Author: Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)
License: Apache-2.0
```

The wheel was installed in an empty environment with a local wheelhouse.
The official digest and both metadata formats matched. Python and npm
dependency declarations were unchanged.

## Regression checks

Selected local output for the package and new test

```text
black --check maple/ tests/test_license_distribution.py
All done! ✨ 🍰 ✨
145 files would be left unchanged.
exit 0
isort --check-only maple/ tests/test_license_distribution.py
exit 0
flake8 maple/ tests/test_license_distribution.py --max-line-length=88 --extend-ignore=E203,W503,W291,W293,E302,E402 --count --statistics
0
exit 0
mypy maple/ tests/test_license_distribution.py --ignore-missing-imports
Success: no issues found in 145 source files
exit 0
python tools/check_license_headers.py
All 144 files have proper license headers
exit 0
python tools/check_readme_sections.py
README has all 5 required sections
exit 0
```

Release, workflow and distribution tests on Python 3.12, followed by
overlapping Python 3.8 compatibility and optional protobuf tests

```text
28 passed in 0.06s
39 passed, 1 warning in 0.40s
29 passed in 0.06s
```

Full regression on Python 3.12 with disposable PostgreSQL, NATS and
the harness drill enabled

```text
3301 passed, 7 skipped, 5 subtests passed in 321.70s (0:05:21)
```

Two skips require a missing NATS driver and three require protobuf.
The separate configurations above covered these variants. Two cases do
not apply to transports without security policy enforcement. Python 3.8
warned about cryptography support. The private services were stopped.

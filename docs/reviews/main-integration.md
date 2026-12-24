# Main integration review

Code Reviewer · 2026-12-24 · **APPROVE** for G4 at `6145be5e45b3c58319203cc29f2f592e82076070` against `b693e53`.

## Findings and scope

No open blockers or major findings in the integration. I reviewed branch
coverage, conflict resolutions and regression risk against the
[enterprise plan](../plans/enterprise-controls.md) and
[Apache adoption brief](../briefs/apache-adoption.md). I relied on the
existing feature reviews for their underlying implementations, including
the [pool startup correction](agent-pools.md), [failover and audit fixes](enterprise-controls.md)
and [license migration](apache-adoption.md).

All local and remote-tracking tips at review time are ancestors of the
candidate. The qualification and development merges preserve the durable
branch tree, including the current README over an obsolete throughput edit.
I compared each path touched by `34ed289` to the candidate with Python ASTs
after removing only legacy license docstrings, and literal text for other
files. The sole remaining difference adds the Apache classifier. The
dependency branch adds two input files and two refreshed Python 3.11
snapshots. Their direct requirements are already declared in project
metadata. They do not replace the durable CI lock.

## Evidence

```text
$ git branch --all --no-merged 6145be5 | wc -l
       0
$ git diff --check origin/main..6145be5 && echo clean
clean
$ git diff --quiet 7ea4dba a07fe1f && echo identical
identical
$ git diff 7ea4dba..6145be5 --stat
 dev-requirements.in  |  7 ++++++
 dev-requirements.txt | 60 ++++++++++++++++++++++++++++++++++++++++++++++++++++
 requirements.in      |  6 ++++++
 requirements.txt     | 31 +++++++++++++++++++++++++++
 4 files changed, 104 insertions(+)
```

Qualification comparison output

```text
128 qualification paths
['pyproject.toml']
```

Focused local regression excerpt, with a pytest-asyncio deprecation warning about the unset default fixture loop scope

```text
$ .venv/bin/python -B -m pytest -o addopts= -p no:cacheprovider -q tests/test_ci_workflows.py tests/test_release_workflows.py tests/test_license_distribution.py tests/durable/test_failover.py tests/monitoring/test_resume.py
..............................................................           [100%]
62 passed in 0.30s
```

This review covers integration only. Hosted CI on the proposed merge and
the other council approvals remain separate requirements. The existing
private-preview and site qualification limits remain in effect.

## G4 follow-up at 49533f2

**APPROVE** for the integration through `49533f254bf607cdf021c389947f077a99b7a9d0`.
No new blockers or major findings. The owner requested removal of Python
3.8 and 3.9 from hosted CI. The matrix regression checks the five remaining
jobs, including Python 3.12 on Windows and macOS and 3.10–3.12 on Ubuntu.
Package runtime metadata is unchanged. The preflight fixture parses the
target host's POSIX paths consistently on Windows, checks all four tool
paths and verifies the rejection reason for mismatched versions. The
production preflight remains unchanged.

Local excerpts follow. Native Windows confirmation remains with hosted CI.

```text
$ git diff --check 6145be5..49533f2 && echo clean
clean
$ .venv/bin/python -B -m pytest -o addopts= -p no:cacheprovider -q tests/test_python_matrix.py tests/test_site_preflight.py tests/test_ci_workflows.py
..................................................                       [100%]
50 passed in 0.10s
```

[MINOR] `pyproject.toml:136–137` still implies the full runtime range is
exercised by the CI matrix. Clarify that hosted testing starts at 3.10.

## Final G4 decision at f0f3907

**APPROVE** through `f0f3907671ca6ea52dcc059f4aa54b0daad803d1`. The minor
finding above is resolved. The NATS merge leaves the tree identical, and
the only subsequent change clarifies hosted coverage in a TOML comment.

```text
$ git diff --quiet 49533f2 91ec8a2 && echo identical
identical
$ git diff --check 49533f2..f0f3907 && echo clean
clean
$ .venv/bin/python -B -m pytest -p no:cacheprovider -o addopts= -q tests/test_python_matrix.py 2>&1 | tail -2
.                                                                        [100%]
1 passed in 0.02s
```

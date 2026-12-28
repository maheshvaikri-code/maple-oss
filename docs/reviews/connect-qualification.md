# Phase 39 Connect qualification review

Code Reviewer · G4 · 2026-12-28 · `5c3faf00..d3a99aef`

Reviewed against the [brief](../briefs/connect-qualification.md), [plan](../plans/connect-qualification.md) and [ADR 251](../adr/251-connect-qualification.md).

## Findings and decision

Final decision at `aa1bdee0` — pass to G5. No open findings.

- [MINOR] Original finding at `d3a99aef` · `tools/connect_qualification.py:79` uses text output for the aggregate receipt. The source command honors PYTHONIOENCODING, so a byte comparison can reject valid evidence. Write the receipt to the binary stream and cover a non-default encoding in a subprocess test. The isolated Docker command ignores this variable.

## Scope

The diff keeps declaration checking pure and runs fixed shipped lookups with synthetic rows and typed comparisons. Each lookup uses its own private directory, with file identity and contents checked after calls. Tests cover unexpected output, exit failure, descriptor isolation, timeouts with open and closed pipes, and shell receipt checks. The Docker step retains the existing Kubernetes comparison. Hosted container execution remains separate from these local checks.

## Local evidence

~~~text
$ git diff --check 5c3faf00..d3a99aef && bash -n tests/installation/qualify.sh && echo OK
OK
$ python -B -m pytest -o addopts= -o asyncio_default_fixture_loop_scope=function -p no:cacheprovider -q tests/test_connect_probe.py tests/test_connect_qualification.py tests/test_connect_installation.py
....................................                                     [100%]
36 passed in 2.40s
$ python -B -m tools.connect_qualification
{"checks":9,"connectors":3,"passed":true}
$ PYTHONIOENCODING=utf-16 python -B -m tools.connect_qualification | wc -c
      84
~~~

## Recheck at `aa1bdee0`

Fixed and verified. The supervisor writes the aggregate as bytes. The new subprocess test checks the complete receipt, exit code and empty stderr under UTF-16.

~~~text
$ PYTHONIOENCODING=utf-16 python -B -m tools.connect_qualification | wc -c
      42
$ python -B -m pytest -o addopts= -o asyncio_default_fixture_loop_scope=function -p no:cacheprovider -q tests/test_connect_probe.py tests/test_connect_qualification.py tests/test_connect_installation.py
.....................................                                    [100%]
37 passed in 2.68s
~~~

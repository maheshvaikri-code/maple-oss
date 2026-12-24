# G4 review of Apache adoption

Code Reviewer · 2026-12-24 · [Brief](../briefs/apache-adoption.md) · [Plan](../plans/apache-adoption.md)

**Pass.** No blocking, major or minor findings in the migration against `4a18029`.

I compared the syntax trees of all modified Python files after removing
only the previous license docstrings from the baseline. I inspected the
five remaining differences in the diff. Four update text shown by demos
and one updates the package license constant. The regression test checks
the license digest, runtime identifier, npm metadata and matching copies
of both distribution files. Archive inspection belongs to G5.

I checked the documentation, package declarations, attribution, changelog,
and earlier release guidance. The sole legacy acronym match is a general
third-party dependency policy. I found no current conflicting terms.

## Evidence

Python AST comparison using `ast.parse` and `ast.dump` against `git show` output

```text
192 modified Python files
demo_package/complete_experience.py
demo_package/launch_demos.py
demo_package/quick_demo.py
demo_package/web_dashboard.py
maple/__init__.py
```

```text
$ git diff 4a18029 --check && echo clean
clean
$ .venv/bin/python -B -m pytest -p no:cacheprovider -q tests/test_license_distribution.py
============================== 1 passed in 3.28s ===============================
```

The pytest excerpt shows the summary. The installed pytest-asyncio plugin
also warned about the unset default fixture loop scope.

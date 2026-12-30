# Independent QA · 6c9774e4..6a13d3f9

**PASS for focused offline checks.** All five main README Python examples ran in separate Python 3.12 processes. The approval example withheld the post until resume. Selected output follows.

```text
worker Hello, MAPLE!
{'passed': True, 'reason': 'passed', 'attempted_tools': ['classify'], 'spent': 1, 'outcome_passed': True, 'trajectory_passed': True}
https://example.test/handbook/17
interrupted []
completed ['Select Reset password.']
```

Reran the workflow before approval at risk 1, 2 and 3, asserting the outbox length each time. Checked relative Markdown file paths outside fenced code and balanced fences across the changed guides.

```text
completed ['Select Reset password.']
interrupted []
interrupted []
10 guides, 562 local paths, 41 Mermaid blocks
```

```text
$ PATH=/tmp/maple31/env/bin:$PATH pytest -o addopts= -q tests/test_quickstart_languages.py tests/test_release_workflows.py
.................                                                        [100%]
17 passed in 0.03s
```

pytest-asyncio warned about the unset fixture loop scope. No failures. This check excludes diagram rendering, external destinations, deployment and the full suite.

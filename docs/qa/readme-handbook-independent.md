# Independent G5 QA for the README handbook

**Pass for offline documentation checks.** Compared README blob `8d42ea98b72f08667209e67af564c474f7bb39b4` with `a22be06d` using Python 3.12.16. One finding was corrected and verified.

## Reader journey and navigation

The support ticket links first contact, classification, retrieval, review and recovery. The feature tables distinguish runtime components, applications, operation contracts and adapters. Deployment chapters cover local setup, distributed operation, isolated installation checks, controls and recovery. The checkout explicitly limits production claims.

Ran `python tools/check_readme_sections.py`, compared normalized heading sets, checked relative Markdown and image targets against local files and headings, counted Mermaid fences and parsed shell examples with `bash -n`. No unresolved relative references surfaced. Selected output follows.

```text
README has all 5 required sections
local refs 288 fragment refs 64
lost headings set()
diagrams 15
shell blocks parsed 8
```

## Executed examples and negative controls

Executed each Python fence in its own interpreter. All five exited zero. Changed the expected queue to other and checked that evaluation failed while the trajectory still passed. Selected output includes this negative case.

```text
0 worker Hello, MAPLE!
{'passed': False, 'reason': 'evaluation_failed', 'attempted_tools': ['classify'], 'spent': 1, 'outcome_passed': False, 'trajectory_passed': True}
0 https://example.test/handbook/17
0 interrupted []
completed ['Select Reset password.']
0 {'mailbox': {'profile': 'maple.mailbox/0.1', 'from': {'name': 'research', 'domain': 'aroora.ai'}, 'to': {'name': 'harabot', 'domain': 'autonetes.ai'}}}
```

The three Harness commands returned 1, 1 and 0 in table order. Only the approved, funded case attempted post. Grouped `python -m maple.connect inventory` by family and exercised Bot from its source path with the documented question.

```text
195 Counter({'business': 50, 'workplace': 50, 'data': 50, 'devops': 25, 'messaging': 17, 'local': 3})
Sources: demo.md
[demo.md:1-1]
Returns policy: You can return unused items within 30 days.
```

## Resolved finding and regression evidence

The original Observe walkthrough asked readers to inspect an individual trace in an aggregate report. Rendered the tenant summary in memory, checked the trace CLI syntax and filtered the actual demo generator for demo-12. The revised command and expected results agree with the fixture.

```text
events 48 errors 1 demo-12 in HTML False
model ok 360  None
tool error 36 lookup None
workflow ok 36  None
eval ok 36  8500
```

Ran `python -m pytest -o addopts= -p no:cacheprovider tests/harness/test_{guardrails,runner}.py tests/mailbox/test_{profile,types}.py -q`. Pytest emitted a deprecation warning for the unset asyncio fixture loop scope.

```text
166 passed in 0.31s
```

Scope excludes network access, installation, live deployments, browser and diagram rendering, disk-backed report generation, full-suite and security sign-off.

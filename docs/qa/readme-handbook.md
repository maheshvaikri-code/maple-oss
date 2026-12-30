# Main README handbook verification

Checked the [learning path](../plans/readme-handbook.md) at 1d1f6445. The [code review](../reviews/readme-handbook.md) found that the aggregate HTML report lacked the trace described in the text. Added the explicit trace command and verified the lookup error against the successful workflow. The [independent QA](readme-handbook-independent.md) and [security review](readme-handbook-security.md) cover the corrected examples and guarded temporary directories.

## Reader checks

The five Python fences ran independently in a temporary Python 3.12 environment with a local editable Core install. A negative classification test changed only the expectation. The designer started with two session links, then stopped on interrupt. Only role names were retained. Selected output follows.

~~~text
worker Hello, MAPLE!
{'passed': True, 'reason': 'passed', 'attempted_tools': ['classify'], 'spent': 1, 'outcome_passed': True, 'trajectory_passed': True}
https://example.test/handbook/17
interrupted []
completed ['Select Reset password.']
mismatch {'passed': False, 'reason': 'evaluation_failed', 'attempted_tools': ['classify'], 'spent': 1, 'outcome_passed': False, 'trajectory_passed': True}
Designer editor auditor
5 Python examples 15 Mermaid diagrams
~~~

The offline Harness scenarios produced approval_denied, cost_limit and passed with exits 1, 1 and 0 respectively. The PostgreSQL 17 crash drill, Bot quote, Connect history and Observe trace returned the following excerpts. The drill tuples show the policy, state, calls and updates. The trace tuples show event kind, status, duration in milliseconds and evaluation score in basis points.

~~~text
[('keyed', 'succeeded', 2, 1), ('opaque', 'needs_reconciliation', 1, 1)]
[demo.md:1-1]
Returns policy: You can return unused items within 30 days.
['success', 'start'] 1
[('eval', 'ok', 36, 8500), ('model', 'ok', 360, None), ('tool', 'error', 36, None), ('workflow', 'ok', 36, None)]
~~~

Each Studio profile launched separately against disposable data and closed on newline. Output records only the profile, exit status and whether it returned a nonempty JSON document. These are startup checks. The earlier [companion verification](readme-refresh.md) records the Web comparison outcomes in Chrome and the NATS echo.

~~~text
default 0 True
--local 0 True
--directory 0 True
--shared 0 True
--native 0 True
--workbench 0 True
--workflow-review 0 True
--submissions 0 True
~~~

## Documentation and regression

Checked local Markdown references and rendered Mermaid in Chrome using both default and dark themes across the nine READMEs and the runtime guide. Ran the targeted suite with isolated PostgreSQL, loopback NATS and the Harness drill enabled. Pytest issued its existing asyncio fixture-scope warning.

~~~text
10 guides 621 links 41 diagrams errors []
default 41 processed
dark 41 processed
python -m pytest -o addopts= -q -rs tests/test_quickstart_languages.py tests/test_release_workflows.py tests/test_ci_workflows.py tests/harness tests/autonomy/test_invoice_guardrails.py tests/mailbox tests/observe
503 passed in 6.80s
~~~

External URLs, model providers, Docker, Kubernetes and remote sites were outside this local documentation check. No service was deployed or release published.

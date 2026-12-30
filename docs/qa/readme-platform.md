# Platform README verification

The [plan](../plans/readme-platform.md) covers the 18 topics at 733bd35b. See the [content review](../reviews/readme-platform.md), [independent example check](readme-platform-independent.md) and [security review](readme-platform-security.md). After the initial checks the top navigation regained a direct runtime guide link and the first example gained an installation link. The final link scan includes both.

Local scripts compared Markdown with b4c3e1e2, checked relative links across nine READMEs and the runtime guide, rendered Mermaid using Chrome and ran the five main Python examples. Selected output follows.

~~~text
missing headings set()
code unchanged True 13
headings 18
10 guides 643 links 41 diagrams errors []
default 41 processed
dark 41 processed
worker Hello, MAPLE!
interrupted []
completed ['Select Reset password.']
5 Python examples 15 Mermaid diagrams
README has all 5 required sections
~~~

Targeted regression used a private PostgreSQL socket, loopback NATS and the Harness drill. Pytest emitted the existing asyncio fixture-scope warning.

~~~text
python -m pytest -o addopts= -q -rs tests/test_quickstart_languages.py tests/test_release_workflows.py tests/test_ci_workflows.py tests/harness tests/autonomy/test_invoice_guardrails.py tests/mailbox tests/observe
503 passed in 6.35s
~~~

External destinations and production deployment were outside this local documentation check.

# Independent README verification

**QA verdict — PASS** for local navigation, translated quick starts and offline Python examples at `0fb78e77` against `4156b6a4`. QA Engineer, 2026-12-30. The diff contains only the README, changelog and plan. `git diff --check 4156b6a4..0fb78e77` exited successfully with no output.

## Reader navigation

I compared heading slugs outside fenced blocks against the baseline and checked relative Markdown links and image targets against the checkout, including heading fragments in linked files. This is a static check. I ran `python -m pytest -p no:cacheprovider -q tests/test_quickstart_languages.py` for the language blocks.

```text
missing headings set()
local links 375 unresolved []
============================== 1 passed in 3.15s ===============================
```

## Offline examples

I used the existing local environment with the checkout on PYTHONPATH. I ran `python -m maple.cli doctor --json` and `python -m maple.cli harness test`, extracting each case's matched flag and asserting all five.

```text
Python 3.12.16
{"checks": {"core": true, "evaluation": true, "events": true, "execution": true, "interop": true, "retrieval": true, "server": true, "sessions": true}, "network": false, "ready": true, "status": "SUCCESS", "version": "2.2.0"}
{'approved': True, 'budget': True, 'tool_error': True, 'withheld': True, 'wrong_output': True}
```

I extracted all five Python fences and ran each in a fresh interpreter with assertions enabled. All exited successfully, including the mailbox normalization assertions. Captured stdout for the first four, followed by the echo example with the suggested replacement, Unicode and empty input, shown with escaped newlines.

```text
'worker Hello, MAPLE!\n'
"{'passed': True, 'reason': 'passed', 'attempted_tools': ['classify'], 'spent': 1, 'outcome_passed': True, 'trajectory_passed': True}\n"
'https://example.test/handbook/17\n'
"interrupted []\ncompleted ['Select Reset password.']\n"
'worker I cannot sign in\n'
'worker Δοκιμή\n'
'worker \n'
```

No defects found in these checks. This independent pass excludes clean installation, browser sessions, diagram rendering, the full regression suite and hosted checks. No external requests were made.

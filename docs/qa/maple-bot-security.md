# MAPLE Bot G5 security review

**Signed off for the local preview** by the independent Security Reviewer on 24 December 2026. Reviewed a064ce5..42c5964 against docs/briefs/maple-bot.md. No blocking findings within the stated trust boundary.

## Boundary and findings

The operator controls file selection, stable local directories, terminal and output destination. Document text and questions may be hostile. Risks include disclosing an unintended file, terminal manipulation and excessive input.

- The engine rejects nonregular files and final symlinks before opening, rejects duplicate normalized basenames, and limits reads to 16 files of 64 KiB plus one overflow byte each. A failed batch produces no answer. No application code executes document text or uses it as a path, SQL, template or command.
- UTF-8 decoding and printable checks reject terminal escapes and direction overrides. Documents allow tabs and line breaks. The CLI bounds stdin reads, checks questions at 512 characters, and suppresses raw argparse diagnostics. Treat quoted text as untrusted even when cited. A document may contain lines resembling citations.
- The CLI uses no credentials, network calls, persistent transcript or shell. Test subprocesses use argument lists with a timeout. No new third-party runtime dependency beyond the checkout's existing stack.
- The separate lstat and open operations rely on stable files and trusted parents. Reassess before using shared writable paths or exposing file selection remotely. Output includes surrounding source text and the operator controls shell history and redirection.

## Evidence

A local pattern scan of tracked and nonignored untracked files and both outgoing commit patches checked common credential prefixes, private key headers, credential assignments and authenticated URLs. All 18 flagged paths were existing examples, documentation or tests outside the diff. No secret identified in this change.

```text
outgoing matches 0
$ .venv/bin/python -m pip check
No broken requirements found.
$ pip-audit --path .venv/lib/python3.12/site-packages --progress-spinner off --timeout 5
No known vulnerabilities found
Name      Skip Reason
--------- -----------------------------------------------------------------------------
maple-bot Dependency not found on PyPI and could not be audited: maple-bot (0.1.0.dev0)
```

The skipped package is the unpublished first-party CLI reviewed here. The audit covers installed versions only.

Targeted Python 3.12.16 run with the review environment. Pytest also emitted a deprecation warning about the unset asyncio fixture loop scope.

```text
$ python -m pytest -q --no-cov tests/test_bot_cli.py tests/test_bot_engine.py
collected 45 items

tests/test_bot_cli.py ..................                                 [ 40%]
tests/test_bot_engine.py ...........................                     [100%]

============================== 45 passed in 3.83s ==============================
```

## Recheck at 5de966f

**G5 security sign-off stands for the local preview.** The delta from 42c5964 changes only indexing, citation lookup and tests. Windows advance by 688 characters with a conservative cap of 1,536 documents, chunks and results each. The index receives internally generated offsets and IDs. Source names still originate from validated basenames and serve as in-memory lookup keys and citation labels. No additional path opens, execution, dependencies or changes to the directory trust assumption. The credential-pattern scan over a064ce5..5de966f returned zero matches.

```text
$ python -m pytest -q --no-cov tests/test_bot_cli.py tests/test_bot_engine.py
collected 48 items

tests/test_bot_cli.py ..................                                 [ 37%]
tests/test_bot_engine.py ..............................                  [100%]

============================== 48 passed in 3.56s ==============================
```

The same pytest-asyncio configuration warning appeared.

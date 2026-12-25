# Local MAPLE Bot verification at 42c5964 and 5de966f

24 December 2026 · QA Engineer · macOS · CPython 3.12.16
**AC2 failed on 42c5964 and passed after correction in 5de966f.** The original tests passed, but additional checks reproduced a missed passage. Full repository regression and security sign-off are separate checks. Python 3.10 and screen reader operation were not independently exercised here.

## Acceptance checks

| Brief | Exercise | Observed |
|---|---|---|
| 1 | Installed command with demo, explicit files, repeated questions and a pseudo-terminal with NO_COLOR=1 | Printed `Sources: 1.md, 0.md` for two files. Interactive demo displayed `Question> ` and exited 0 on /quit. |
| 2 | Piped pickup hours and international shipping questions to the sample, then /quit | Exact passage and fallback below. A separate file with 2,500 leading CRLFs produced `[0.md:2501-2501]` followed by `cafe`. |
| 3 | Boundary sweep and invalid batches | Results below. CLI tests checked empty stdout on invalid batches and rejected terminal escapes. |
| 4 | Exported 42c5964 with git archive, created a fresh venv and ran `UV_OFFLINE=1 uv pip install --python v/bin/python . ./apps/maple-bot` with cached prerequisites | Installed maple-oss 2.2.0 and maple-bot 0.1.0.dev0. Timed install and first demo from inside the venv took `1.185 total` seconds. |

```text
Sources: demo.md
[demo.md:1-1]
Returns policy: You can return unused items within 30 days.
Sources: pickup.md
[pickup.md:1-5]
# North Street Books

Pickup hours are 10 am to 6 pm, Monday through Saturday.
Bring your order number to the front desk.
We hold orders for seven days.
No match. Try words from your sources or ask the document owner.
```

## Adversarial checks

Independent probes of the installed package used 15/16/17 sources, 511/512/513 question characters, byte sizes below and a file with mode 000. True indicates a successful lookup, rejected indicates BotError. SIGINT while waiting for input exited 2 with empty stdout.

```text
sources [True, True, 'rejected']
questions [True, True, 'rejected']
65535 True
65536 True
65537 rejected
unreadable rejected
café True
İstanbul True
日本語 True
Straße True
café True
```

## AC2 defect

Reproduced [G4 major finding 1](../reviews/maple-bot.md) in the installed build. A file containing 1,000 newlines, `returns` and 201 periods should match on line 1001. A second file containing 700 newlines, 300 periods, 512 copies of z and a newline followed by End should match the 512-character word. Both lookups printed `None` under repr. See the corrected build results below.

## Regression

Ran `python -m pytest -q --no-cov tests/test_bot_cli.py tests/test_bot_engine.py` twice. Both exited 0 with a pytest-asyncio warning about the unset fixture loop scope. Second run excerpt follows.

```text
collected 45 items

tests/test_bot_cli.py ..................                                 [ 40%]
tests/test_bot_engine.py ...........................                     [100%]

============================== 45 passed in 3.65s ==============================
```

## Corrected build 5de966f

**Targeted QA passed on 5de966f.** Rebuilt and reinstalled the corrected engine (blob 33b0340) offline in the isolated environment. The two AC2 reproductions and additional newline prefixes now cite the right lines. The boundary, Unicode, unreadable file and SIGINT probes gave the same results as above. Re-ran the targeted command on the commit, including the new whitespace, long-word and maximum-batch regressions.

```text
[test.md:1001-1001]
[test.md:1201-1201]
[test.md:2501-2501]
[test.md:65533-65533]
[test.md:701-702]

collected 48 items

tests/test_bot_cli.py ..................                                 [ 37%]
tests/test_bot_engine.py ..............................                  [100%]

============================== 48 passed in 3.66s ==============================
```

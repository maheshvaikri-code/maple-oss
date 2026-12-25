# MAPLE Bot code review · a064ce5..5de966f

Code Reviewer · 24 December 2026 · [Brief](../briefs/maple-bot.md) · [Plan](../plans/maple-bot.md)

## Verdict

G4 pass at `5de966f`. The single MAJOR finding from `42c5964` is resolved. No outstanding findings. Proceed to G5.

## MAJOR 1 · Fixed at 5de966f · Selected text can disappear from search

At `42c5964`, in `apps/maple-bot/src/maple_bot/engine.py:77–82`, the index relies on the default window logic of `maple/autonomy/retrieval.py:863–865`. When the last whitespace in a window ends an all-whitespace prefix, the chunker discards that prefix and advances all the way to the window end. It skips the text between those positions. The following valid file contains the complete word on line 1001. The lookup incorrectly reports no match.

```sh
PYTHONPATH=apps/maple-bot/src python - <<'PY'
from maple_bot.engine import Bot
from pathlib import Path
from tempfile import TemporaryDirectory
with TemporaryDirectory() as d:
 p=Path(d)/'test.md'
 p.write_text('\n'*1000+'returns.'+'.'*200)
 print(repr(Bot.load([p]).ask('returns')))
PY
```

```text
None
```

Preserve the suffix by advancing only past the empty prefix. Keep bounded passages and add a regression asserting the exact text and citation. If fixing the shared chunker, record the scope adjustment against ADR 189 and test Core retrieval.

## Scope and evidence

The diff separates the CLI from Core and includes a guide, sample, packaging and changelog. I checked selection limits, invalid batches, interactive termination, control rejection, whole-word matching and citation offsets against the plan. The packaged license matches the root license. Full regression and isolated installation belong to G5.

`python -m pytest -q --no-cov tests/test_bot_cli.py tests/test_bot_engine.py` on Python 3.12.16 emitted a pytest-asyncio fixture scope deprecation warning. Result excerpt follows.

```text
collected 45 items

tests/test_bot_cli.py ..................                                 [ 40%]
tests/test_bot_engine.py ...........................                     [100%]

============================== 45 passed in 3.58s ==============================
```


## Re-review at 5de966f

The bot divides each source into overlapping 1,200-character windows before indexing. It preserves each window’s absolute offset for the whole-word check and line count. No Core changes were needed. I reran the original probe above and obtained the cited passage.

```text
'[test.md:1001-1001]\nreturns.................................................................................................................................................................................................'
```

The same targeted pytest command, with the same fixture scope warning, now covers the original case, a 512-character word across a window boundary and the last window of a maximum-size batch.

```text
collected 48 items

tests/test_bot_cli.py ..................                                 [ 37%]
tests/test_bot_engine.py ..............................                  [100%]

============================== 48 passed in 3.60s ==============================
```

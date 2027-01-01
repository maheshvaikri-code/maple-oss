# Production qualification G4 review

Code Reviewer · 2027-01-01 · [Brief](../briefs/production-qualification.md) · [Plan](../plans/production-qualification.md) · [ADR 288](../adr/288-production-qualification.md)

Reviewed cc7d5cdf through bc8b2eb0 and the working copy of `tests/test_production_recovery.py`. The review covers private host integration and cold recovery. Provider qualification and release documentation remain separate.

## Findings

1. **MAJOR · resolved** — `tools/_production_dialog.py`, Dialog.ask. Bot accepts tabs in Markdown and text files. Workspace rejects them when persisting a draft. The original handoff could therefore block a review before the author could edit it.

A private local Dialog with the one-line file `policy.md` containing `Returns\twithin thirty days.` and the question `Returns` produced this Bot quote and Dialog error.

```text
'[policy.md:1-1]\nReturns\twithin thirty days.'
ValueError invalid run text
```

## Scope and evidence

I traced source identities into the existing event keys and reviewed the session, independent decision, peer binding and release checks. The Web host reads approved source records. The Harness and mail routes preserve evidence in the submitted graph inputs. The recovery test checks a verified cold copy, preserved pause, denied new work, conflicting replay, duplicate receipt reconciliation and each final checkpoint. Its effect counter measures local callback executions across a database restart. It cannot establish external delivery guarantees. The existing activation test covers rollback separately.

I ran the following from the repository with the local PostgreSQL and Python environment. Pytest also emitted a deprecation warning about the unset asyncio fixture loop scope. Terminal output excerpts follow.

```sh
export PATH=/tmp/maple48/labenv/bin:/tmp/maple48/pg/bin:$PATH
export PYTHONPATH=$PWD:$PWD/apps/maple-bot/src:/tmp/maple48/deps
export TMPDIR=/private/tmp MAPLE_GRAPH_RESTORE=1
python -m pytest -o addopts= -q tests/test_production_dialog.py tests/test_production_tasks.py tests/test_production_web_host.py
```

```text
.....                                                                    [100%]
5 passed in 3.56s
```

```sh
python -m pytest -o addopts= -q -s tests/test_production_recovery.py
```

```text
clients=6 requests=256 unique=64 before=32 after=32 duplicate_effects=0 admission_s=0.167 restore_reconcile_drain_s=1.343
.
1 passed in 4.93s
```

```sh
python -m pytest -o addopts= -q tests/test_production_gate.py::test_activation_rollback_pause_and_drain
```

```text
.                                                                        [100%]
1 passed in 0.84s
```

## Recheck

The working copy after bc8b2eb0 maps each tab to one space before creating the draft. The [guide](../production-dialog.md) explains the conversion. The revised integration test verifies the displayed quote and takes the edited text through approval, reopening and duplicate delivery. I repeated the original probe and the three host test files above.

```text
'[policy.md:1-1]\nReturns\twithin thirty days.'
{'runId': 'first', 'question': 'Returns', 'draft': '[policy.md:1-1]\nReturns within thirty days.', 'source': 'bot:e3f1d115d8388fe7dc7a5f6841b3fd871db924255d220afe6ecfff7384110fb9', 'revision': 1, 'status': 'draft', 'receipt': '', 'threadId': 'order'}
.....                                                                    [100%]
5 passed in 3.37s
```

## Verdict

G4 passes for the reviewed host integrations and recovery drill. No open blockers or major findings remain in this scope.

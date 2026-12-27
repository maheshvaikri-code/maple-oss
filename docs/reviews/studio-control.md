# G4 code review · Studio Control Center

Code Reviewer · 2026-12-27 · e4f90a9..8269020

Reviewed the [brief](../briefs/studio-control.md), [implementation contract](../plans/studio-control.md), [verification plan](../plans/studio-control-verification.md) and [ADR 236](../adr/236-studio-control.md).

## Findings

| Severity | Location at d285c86 | Finding and required change | State |
| --- | --- | --- | --- |
| MAJOR | tools/_studio_control_store.py:323–331 | A malformed pending row permits approval with a blank author and no open warning. Validate stored identities, time limits and incident prerequisites within the transaction. Add a regression that verifies refusal without a mute. | Fixed in e69fbaf |
| MAJOR | tools/_studio_control_store.py:278–291 | A preexisting unregistered cluster in the outbox passes through to the report and JSON download. Check persisted references and row formats before serving events or notifications. Add a regression on a reopened malformed journal. | Fixed in e69fbaf |
| MAJOR | apps/maple-web/tests/studio-control.mjs:walkControl | The native walkthrough tests refresh failure but omits the required stale peer check. Age the peer deterministically past 120 seconds and assert that only that row is marked stale. | Fixed in e69fbaf |

## Initial execution at d285c86

Synthetic local tests only. No full regression or browser lab execution in this review.

~~~text
$ python -B -m pytest -p no:cacheprovider -q tests/test_studio_control*.py
============================== 33 passed in 4.40s ==============================
~~~

For each additional check I opened a separate temporary east-only journal. The first contained a pending record with a valid ID, empty author and expiry at 121 ms. I approved it at 100 ms as a reviewer and printed the cluster. The second contained a west notification inserted through a separate SQLite connection. I printed the outbox at 2 ms. Actual output follows.

~~~text
{'name': 'east', 'points': [], 'open': [], 'muted_until': 900100, 'pending': None}
[{'at': 1, 'cluster': 'west', 'code': 'runtime.queue', 'status': 'warning', 'id': 'test'}]
~~~

## Recheck at e69fbaf

I reran both original probes with the same inputs. Both were rejected and the stored mute remained zero. The new transaction check validates stored author and request IDs, expiry and active warnings. The history reader checks the roster, format and size of each set before returning it. Regression cases isolate a missing warning, an empty author and a mismatched roster even when other fields are valid.

~~~text
pending Invalid pending decision muted 0
outbox Invalid journal entry muted 0
$ python -B -m pytest -o addopts= -p no:cacheprovider -q tests/test_studio_control*.py
................................................                         [100%]
48 passed in 1.27s
$ node --check apps/maple-web/tests/studio-control.mjs && echo "Browser test syntax OK"
Browser test syntax OK
~~~

The focused run also emitted a pytest-asyncio deprecation warning about the default event loop scope. The native browser test now ages only west by 120,001 milliseconds and checks west for the stale label and east for its absence. I reviewed these assertions and checked syntax. Native execution and archive regression are separate G5 checks.

## Final recheck at 8269020

The delta adds a list annotation and guards SQLite setlimit by Python version. I inspected the effective connection limit in a temporary journal using Python 3.12.16 and SQLite 3.55.0. I simulated the 3.10 branch by overriding the module’s version tuple. That branch retains the SQLite default, as before on runtimes without setlimit. I did not run a 3.10 interpreter.

~~~text
$ python -B -m pytest -o addopts= -p no:cacheprovider -q tests/test_studio_control*.py
................................................                         [100%]
48 passed in 1.23s
~~~

Version and connection probe output

~~~text
3.12.16 3.55.0
(3, 10) 1000000000
(3, 12) 16384
~~~

## Scope and verdict

The diff stays within private Studio and its lab. I checked minute bucketing and exact budget arithmetic, partial telemetry, transitions, reminder timing, concurrent decisions, managed HTTP checks, dialog and focus handling, and export. The plan explicitly treats the journal file as untrusted. SQLite foreign key enforcement on new writes leaves preexisting malformed rows unchecked. Operator documentation and changelog were outside the reviewed commit range.

**G4 pass at 8269020.** The initial review returned three findings to G3. All three are resolved. Proceed to G5.

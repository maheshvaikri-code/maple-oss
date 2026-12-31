# Independent Studio QA · b64be075

2026-12-31 · G5 · Scoped Python verification passed on macOS with Python 3.12.16. No blocking defect surfaced in this run.

```text
$ python -m pytest -q -p no:cacheprovider tests/test_studio_{catalog,ecosystem,exercises,intelligence}.py
collected 73 items

tests/test_studio_catalog.py ......................                      [ 30%]
tests/test_studio_ecosystem.py .....                                     [ 36%]
tests/test_studio_exercises.py .............                             [ 54%]
tests/test_studio_intelligence.py .................................      [100%]
============================== 73 passed in 4.90s ==============================
$ python -m tools.design_references
26 design references verified
```

The catalog and ecosystem tests covered role inventory, standalone references, HTTP and CLI scope, concurrent revision checks and malformed inputs. Intelligence tests covered rollback, invalid input without side effects and session restore. Exercise tests covered branch capacity, withheld release, remote probe prevention and corrupted backups.

Pytest issued a deprecation warning about the unset asyncio fixture loop scope. The parent requested an immediate report after the scoped run. Browser interactions, screenshot inspection, broader regression and security sign-off require separate evidence.

# G4 review of Studio identity administration

Code Reviewer • 2026-12-26 • `632d849..fcdd021`

Reviewed against the [brief](../briefs/studio-directory.md), [ADR 232](../adr/232-studio-directory.md) and [plan](../plans/studio-directory.md).

## Findings

**[MAJOR] Blank SCIM parameters silently broaden list queries.** In `tools/_studio_scim.py`, `_page` calls `parse_qsl` with the default blank-value handling. A client sending an empty equality filter receives an unfiltered page for its organization. Empty values also evade the unknown-field and duplicate checks. Preserve blank values during parsing so existing validation rejects malformed input. Test both collections in `test_filters_and_paging`.

Probe against the original implementation with one synthetic record, using `_page(q, [{"userName":"alex"}], "userName")` for each of `filter=`, `count=`, `unknown=` and `count=1&count=`. All four succeeded. First result below.

```text
filter= (200, {'schemas': ['urn:ietf:params:scim:api:messages:2.0:ListResponse'], 'totalResults': 1, 'startIndex': 1, 'itemsPerPage': 1, 'Resources': [{'userName': 'alex'}]})
```

## Scope and checks

The transaction wraps version checks, mutations, revocation and audit insertion. The handler rechecks directory access after reading the body and requires both the assigned capability and the database role for policy writes. The administrator has a separate data source without policy methods. SCIM projects one organization's live resources and checks member references before applying a versioned write. I reviewed the directory forms, stale-edit handling, browser test and workflow invocation. Browser and PostgreSQL qualification remain with G5.

## Local test output

```text
$ python -m pytest -o addopts= -q tests/test_{directory_boundary,studio_directory,studio_scim}.py
...................                                                      [100%]
19 passed in 2.10s
$ python -m pytest -o addopts= -q tests/test_{management_studio,studio_auth,studio_identity,studio_oidc,gate_workflows}.py
................................................................         [100%]
64 passed in 3.74s
```

Both runs emitted the pytest-asyncio deprecation warning for unset `asyncio_default_fixture_loop_scope`.

## Verdict

Return to G3 for the query validation fix and regression tests.

## Resolution at ff8307e

**G4 passed.** The parser now preserves blank values through validation. I repeated the original probe. The adapter converts the three validation exceptions below to HTTP 400, which the regression test verifies for Users and Groups alongside blank filter and startIndex cases. I also checked that redirected output stops the SCIM launcher before it creates a bearer.

```text
filter= (400, {'schemas': ['urn:ietf:params:scim:api:messages:2.0:Error'], 'status': '400', 'detail': 'Expected an equality filter.', 'scimType': 'invalidFilter'})
count= ValueError
unknown= ValueError
count=1&count= ValueError
$ python -m pytest -o addopts= -q tests/test_{directory_boundary,studio_directory,studio_scim}.py
....................                                                     [100%]
20 passed in 2.06s
```

The same pytest-asyncio warning appeared. No open G4 findings remain.

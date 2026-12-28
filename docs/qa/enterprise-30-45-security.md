# G5 security review · Enterprise 30–45

**PASS for the local source change** `d0a4773..b2662f4` against [the approved scope](../briefs/enterprise-30-45.md). No blocking security findings. Hosted dependency checks remain open.

- In `tests/_studio_submissions.py`, role, operator and workspace checks precede decisions. Reviewer decisions also require the independent key and a current digest. Storage failures leave a terminal unresolved item and prevent dispatch, including when publication succeeded before a directory sync error.
- In `tests/_studio_receipts.py`, the operator chooses a private directory. The writer checks owner, mode and identity, uses descriptor-relative random names, creates private files exclusively and publishes complete receipts without replacement. Only seven evidence fields survive. New sessions never import receipts. The trusted host owner can alter evidence, and repeated digests are linkable.
- The acceptance runner bounds repetitions and uses fixed synthetic handlers. The lifecycle drill checks size and the current in-memory snapshot digest before JSON decoding. Retrieval filters by tenant before indexing. Connector checks inspect declarations without invoking handlers. The browser test passes arguments directly to the lab process and cleans up its temporary archive.

## Local evidence

The tracked working tree matched the reviewed commit at scan time.

~~~text
$ python -B tools/check_secrets.py --base "$(git rev-parse d0a4773)"
Secret scan clean across 6 commit(s).
$ python -B -m pytest -p no:cacheprovider -q tests/test_studio_receipts.py tests/test_enterprise*.py
============================== 59 passed in 3.14s ==============================
$ python -B -m pip check
No broken requirements found.
$ git diff --name-only d0a4773..b2662f4 | grep -Ec 'requirements|pyproject|package.*json|lock$'
0
~~~

The offline dependency review found zero new packages. A pip-audit run on the empty added-pin list returned `No known vulnerabilities found`. That result covers zero packages. Full Python and web advisory checks require separate hosted evidence. This sign-off covers neither deployment nor production readiness.

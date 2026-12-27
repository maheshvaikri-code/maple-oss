# Phase 16 security and privacy review

**G5 decision — pass for synthetic qualification only.** Independent review of `e90ffb1..97fe36a` against the [brief](../briefs/studio-resilience.md) and [ADR 234](../adr/234-studio-resilience.md). No blocking findings within the trusted host and dedicated database model. No production or real-record approval.

## Security Reviewer

* Native service entry points use Custody. Bound changes validate the actor and check revocation, profile and expiry under the transaction's state lock. Emergency actions are limited to suspension, unassignment and revocation. The UI hides approvals, and the server rejects decisions. Registry uniqueness reserves each factor. Independent human custody still depends on who controls enrollment, accounts and hosts.
* Static SQL translations keep values bound. The drill uses a private generated path with a restricted alphabet and disposable nodes. Profile and archive creation use exclusive opens. Existing setup, provisioning and browser fixtures intentionally emit sensitive material to their controlling terminal or pipe. Keep these private and out of logs. Failed registration can leave a private, unregistered profile.
* Rotation retires the Studio directory key. Database login rotation remains separate. Old archive verification needs the corresponding historical key. Keep the latest witness independently and protect the key separately. The witness covers tenant and audit history. A trusted copy manifest and isolation are also required for recovery because the witness alone cannot attest to other tables or freshness. The isolated-copy flag is an operator assertion.
* Archives stream in batches. Large directory snapshots still materialize user and group records. The scale test measures audit size, leaving capacity and service limits to site testing.

## Compliance Officer

The lab uses synthetic aliases, operator mappings, role and team membership, session identifiers and approvals in private PostgreSQL. Local profiles contain password verifiers and authenticator seeds. Administrator names and credential fingerprints remain reserved after revocation. Audit events and private exports retain actors, event times, actions and targets, including identifiers. Treat copies as sensitive. No new vendor or dependency appeared in this diff.

The retention test removed eligible users, teams and sessions after the cutoff. Pruning does not expire administrator reservations, audit archives, local profiles or backup copies. Before any real records, establish permitted purposes, access and deletion procedures, retention for each copy, and residency for replicas and backups. Require site approval for those decisions.

## Local evidence

Ran `python -m pytest -q -p no:cacheprovider -o addopts= tests/test_studio_{custody,evidence,native,resilience}.py` and `python -m pip check`. Pytest also emitted a pytest-asyncio fixture loop scope deprecation warning.

~~~text
10 passed in 6.05s
No broken requirements found.
~~~

Pattern scan of added lines in outgoing commits and tracked working diff checked private key headers, common token forms, credential URLs and long literal assignments. Counts follow.

~~~text
history 0
tree 0
~~~

Offline audit of installed package versions against cached pip-audit PyPI responses. Lists show non-withdrawn advisory IDs. No live advisory refresh or full environment assurance.

~~~text
pg8000 1.31.8 []
cryptography 51.0.1 []
scramp 1.5.0 []
asn1crypto 1.5.1 []
python-dateutil 4.0.0 []
cffi 2.1.1 []
pycparser 3.12 []
~~~

# G5 privacy review • Studio directory

[ROLE: Compliance Officer] Reviewed `632d849..ff8307e` against the Phase 14 brief, ADR 232 and the local Studio directory guide.

**Cleared for local qualification with disposable synthetic identities only. Real personal data remains blocked.** The brief excludes real credentials and external deployment. No human approval for a retention policy or legal basis is inferred.

## Data flow and exposure

- Local administrators can see tenant, organization and workspace names, team names and memberships, user aliases, status, database login, role and access level. Private SQLite stores these fields for access management. The protected identity profile links the member ID to existing sign-in material.
- SQLite tracks user and session IDs, creation, expiry and closure for revocation. History stores time, actor category, action and target ID for investigation. These identifiers remain linkable. The 200-event display limit does not expire records.
- The local HTTPS SCIM adapter reads the administrative snapshot internally. It returns only the selected organization's nonretired user IDs, aliases and active flags or group IDs, names and member IDs, plus protocol metadata. No new external recipient or dependency was identified. Existing OIDC and PostgreSQL configurations remain separate trust decisions.
- Both HTTP handlers suppress request logging and set no-store responses. Reviewed SCIM error paths use fixed messages. No new analytics or credential fields in audit rows were found. The launcher deliberately prints the disposable SCIM bearer and the lab displays synthetic factors. Keep terminals private and unrecorded.

## Retention finding

In `tools/_studio_directory.py` lines 236–249, retirement removes memberships, clears the user's assignment and closes sessions. It preserves aliases and retired team names. Session deadlines limit authorization. Neither closed rows nor audit history have automatic removal. The guide delegates backup scheduling to the operator.

Before processing personal data, record a human-reviewed basis for provisioning, authorization and security history. Define retention periods and test automated expiry, access, export and erasure across profiles, SQLite, copies and restores. Resolve the history-preservation requirement with the data owner before modifying audit retention. No backup erasure was tested.

## Local evidence

A temporary directory seeded with the synthetic test user, one team membership and an open session produced the following after SCIM retirement and lookup. The audit query bound the user's opaque ID.

~~~text
SCIM DELETE, GET 204 404
select username,active,retired,operator,role from users [('Pat', 0, 1, None, None)]
select count(*) from membership [(0,)]
select closed,count(*) from sessions [(1, 1)]
select count(*) from audit where target=? [(4,)]
~~~

Focused run with `python -m pytest -p no:cacheprovider -o addopts= -q tests/test_studio_directory.py tests/test_studio_scim.py` emitted a pytest-asyncio fixture scope deprecation warning and ended with

~~~text
.............                                                            [100%]
13 passed in 0.16s
~~~

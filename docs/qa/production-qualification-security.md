# G5 security review of application integrations

**Signed off for local qualification** of `cc7d5cdf..bc8b2eb0` under [ADR 288](../adr/288-production-qualification.md). No blocking finding within the documented private host boundary. This review excludes deployment, customer authentication, provider traffic and changes after the reviewed commit.

The protected assets are the approved text, tenant records and release authority. The entry points are private Python calls from authenticated hosts. The primary risks are a handoff under the wrong principal or workspace, submission without independent approval, and repetition after an ambiguous response.

- Dialog resolves the current scoped identity on each call, keeps author and reviewer separate, pins stored turns to the release and requires the approved receipt. An exact retry after reopen produced a single observed question.
- Fleet reads a verified, independently approved run. Network rechecks the current record and reviewer session and consumes a time-limited confirmation. Both check runner submission permission and generate questions from allowlisted values. The tests cover revoked credentials and stale confirmations.
- Harness checks runner ownership and replays a completed journal. Mailbox checks the authenticated domain and peer binding. A2A checks the carrier route and ID before using the same event identity. Changed message content under an existing ID produced a conflict.
- The database gate enforces separate proposal and approval, worker eligibility and pinned plan identity. A paused release still supports receipt recovery. The adapters add no SQL or executable input handling. The only interpolated SQL in the diff uses fixed test role names in a disposable cluster.

**Deployment conditions.** Provision one workspace per tenant boundary, isolated source stores, canonical identities, host request limits and dedicated least-privilege submitter credentials. Database access by a submitter does not itself prove upstream approval. Keep the Web authority separate from lab sessions. Preserve source IDs and graph routing on retry. Source authorization and destination admission occur in separate transactions. Revocation cannot recall work already admitted.

## Local evidence

Used the existing Python lab environment with disposable PostgreSQL on a private socket.

~~~sh
python -B -m pytest -p no:cacheprovider -o addopts= -q -rs tests/test_production_{dialog,tasks,web_host,gate,service}.py
~~~

~~~text
..............                                                           [100%]
14 passed in 7.34s
~~~

pytest-asyncio warned about the future fixture loop scope default. A pattern scan for private keys, common token formats and credential URLs returned zero matches in both the added history lines and the corresponding working files. No dependency manifest or lockfile changed. Local `pip check` and a comparison of installed versions with the existing December 31 Python audit report returned the following.

~~~text
No broken requirements found.
audit rows 72 matching installed versions 72 matched advisories 0
~~~

The audit comparison uses cached evidence. Refresh the advisory scan for a release build. No remote lookup was performed.

# G5 security review of distributed work

[ROLE: Security Reviewer] Pass for isolated synthetic qualification through
a19396c, reviewed against the [brief](../briefs/distributed-work.md) from
eff0eb6. No blocking finding. Production or external release remains outside
this assessment.

## Trust boundaries and recovery

- A deployment owner controls graph definitions. The adapter admits local
  marker nodes and generates bounded pure stages. Workers resolve local
  handlers and check predecessor names. Keep handlers vetted, replay-safe
  and responsible for validating application data. A lease can expire during
  execution. Database fencing protects recorded results alone.
- Evaluation requests select from a local roster with exact fields, bounded
  IDs and integer positions. The collector checks every returned identity
  and boolean before the first ledger write. A partial commit can replay
  within the documented window. A worker can still misreport a pass, so
  trust workers and protect the ledger file. Use separate ledgers per
  authority. Producer IDs bind workspace, login and manifest but omit
  the database identity. The digest confers no authorization.
- Exchange retains a fixed definer search path and checks session identity,
  workspace and participant grants before resolving duplicates or testing
  capacity. Owner configuration uses bound values. The private limits table
  revokes public privileges. New admissions serialize by workspace when
  capped. A rejected transaction rolls back the tentative insert. A stale
  snapshot may require restarting the whole transaction. One participant
  can consume the shared backlog and learn that it is full. Isolate mutually
  untrusted groups in separate workspaces and bound transaction lifetimes.
- Inventory binds the workspace and hashes configured limits in the same
  operator snapshot. Upgrade exchange before inventory and restrict direct
  reads to a trusted operator. Retained completed mail still needs a storage
  policy. A pending limit gives no bound on retained history.

## Independent local checks

A pattern scan of added lines in the working diff and outgoing patches
checked private key markers, common token formats, credential URLs, literal
credentials, unsafe loading, dynamic execution, shell and TLS overrides.
A synthetic schedule check varied two workspaces and two logins while
holding the manifest constant.

```text
diff 0
log 0
Distinct workspace and login identities 4
```

No dependency or lock changes. Ran pip-audit on tools/durable-ci.lock with
DNS and connections blocked and cached responses allowed regardless of age.
The tool warned about LibreSSL and unhashed pins. New advisories and native
services remain outside this offline check.

```text
$ pip-audit --disable-pip --no-deps --strict -r /dev/stdin --progress-spinner off
No known vulnerabilities found
```

Ran the three feature modules with live tests excluded. Pytest warned
about the unset asyncio fixture loop scope. Live PostgreSQL concurrency
and recovery checks belong to the separate QA run.

```text
$ .venv/bin/python -B -m pytest -o addopts= -p no:cacheprovider -q -m 'not durable' tests/durable/{test_graph,test_distributed_evaluation,test_exchange_quota}.py
.........................                                                [100%]
25 passed, 12 deselected in 0.10s
```

## Follow-up on e40f6ea

Pass for the same isolated preview. The new definer routine pins its search
path, checks the session's worker capability in the supplied workspace and
compares the bounded JSONB plan with the owner-pinned definition, including
array order. It returns a boolean and gives no direct table access.
Installation revokes public execution and the guide covers renewal of
intended function grants. Claim authorization remains independent of this
startup check. Continue using trusted, version-pinned local handlers.

Reviewed the live denial and branch-order regression test. Independently
mocked the database check with None, False, 1 and the string "true" and
verified only the definition call occurred in each case.

```text
Rejected 4 non-True definition responses before registration
```

# Forward a reviewed Web record to a registered workflow

The private Python adapter in `apps/maple-web/production_host.py` reads a completed Web Fleet run or a completed Web Network referral. It submits a fixed question about the approved topic to one registered release and returns its durable run ID. A host must explicitly request each handoff. The lab browser has no route to the adapter.

## Host setup

Use the [production runtime guide](production-runtime.md) to install a question release and create a dedicated submitter. Use a unique workspace per tenant. Keep Fleet's PostgreSQL store and the relay's private SQLite directory isolated from customer data. Their own worker and federation behavior remains synthetic. Configure a **separate** Fleet Access authority for the trusted handoff service. Verify assertion audience, issuer, expiration and one-time use before issuing a runner session. Never accept a browser lab token, reuse a lab verifier or let an incoming record select the database, workspace, capability or actor. Restrict each authority to one target workspace. Keep the original host's reviewer authentication and decision evidence. The relay records the outcome without the reviewer identity. The adapter therefore requires a second, independent confirmation through a separate reviewer session before any Network handoff. Present the exact job ID, revision, topic and deployment fingerprint to that reviewer, and retain the review evidence in the host audit log.

With the checkout and `apps/maple-web` on the private Python path, supply the host's existing Access, Runs, Relay and sender Database objects. The credentials and manifest path stay with this service.

~~~python
from production_host import WebHost
from tools._production_manifest import load

bridge = WebHost(
    authority, runs, relay, sender, load(manifest_path),
    "orders", "answer@r1", "alice",
)
fleet_receipt = bridge.fleet(runner_token, completed_run_id)
# In the independently authenticated reviewer path
deliver = bridge.confirm_network(
    reviewer_token, completed_referral_id, reviewed_revision, reviewed_fingerprint
)
# The trusted host retains the action and keeps both session tokens separate.
network_receipt = deliver(runner_token, completed_referral_id)
~~~

The adapter verifies the bound actor and tenant before reading the record and checks submit authority again before dispatch. Each handoff charges two runner session checks. Network also rechecks the independent reviewer's decide permission. The confirmation is a one-use, in-process action valid for 30 seconds. Keep it inside the host. On timeout, restart or a lost response obtain a new confirmation before requesting the original receipt. Fleet verifies native frame digests and requires successful independent approval. Network requires the current relay release, an unpaused relay and a completed referral owned by the caller. Only an allowlisted topic and, for Fleet, a known workflow label enter the question. The source run ID supplies idempotency. Credentials, messages, frame details and peer identities stay in the source system.

Retain the original record until the registered service responds. After a lost response repeat the same authorized handoff with the same ID, sender and release. A changed payload or version may conflict. Keep unresolved records for reconciliation. Pausing the registered graph blocks new submissions while accepted runs drain.

## Reproduce

From the checkout with the durable test dependencies and PostgreSQL binaries on PATH, use a non-root POSIX account.

~~~sh
python -m pytest -o addopts= -q -rs tests/test_production_web_host.py
~~~

This check uses disposable PostgreSQL and SQLite, synthetic identities, real Fleet execution, relay transitions and a deterministic registered worker. It covers permission loss, wrong scope, stale, reused and self-approved confirmations, rejected review, stale relay release, pause, duplicate delivery and receipt recovery. It does not exercise remote federation, a live provider or a customer deployment.

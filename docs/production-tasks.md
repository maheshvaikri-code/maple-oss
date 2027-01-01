# Qualify reviewed tasks and incoming mail

A trusted host can forward an approved Agent Harness result or a Mailbox task to a registered workflow. The included triage workflow validates the text and evidence format, then records a suggested queue in the PostgreSQL checkpoint. English security terms take precedence over finance terms. Unmatched text goes to general review. This suggestion grants no permissions and sends no messages.

## Register the profile

Run from the source checkout. Create a fresh private manifest under an existing trusted directory. Use separate operator, approver, worker and submission logins as described in [production activation](production-runtime.md).

~~~sh
umask 077
export RELEASE="$HOME/.config/maple/triage-r1.json"
python - <<'PY'
import json
import os
from tools._production_tasks import triage_manifest
with open(os.environ["RELEASE"], "x", encoding="utf-8") as output:
    json.dump(triage_manifest("red", "orders", "r1"), output)
PY
python -m tools.production --manifest "$RELEASE" validate
~~~

Install and grant this release as owner. Use capability `triage@r1` throughout. Run this worker under supervision using the worker login and an individual agent ID. The handler factory checks the implementation and graph fingerprint before polling.

~~~python
import os
import signal
from pathlib import Path
from threading import Event
from maple.durable import Database
from tools._production_manifest import load
from tools._production_service import worker
from tools._production_tasks import triage_handlers

item = load(Path(os.environ["RELEASE"])).select("triage@r1")
stop = Event()
signal.signal(signal.SIGTERM, lambda *_: stop.set())
worker(Database.from_env(), item, "triage-01", triage_handlers(item), stop)
~~~

Propose and independently approve the exact fingerprint. The worker inputs are two strings, `task` and `evidence`. The latter is a digest for detecting conflicting replays. It does not authenticate the source. Restrict the database submitter credential to the trusted host. A direct submitter could supply its own digest.

## Attach trusted sources

Create one private TaskRoute per authorized tenant, workspace and peer route. Supply a dedicated submitter, the loaded manifest, the fixed capability, independent host tenant and workspace, an allowlisted PeerBinding and the host's private AgentHarness. Use a separate Harness journal for each workspace. Never deserialize these objects or select deployments from client fields.

- Call `route.reviewed(principal, uid)` with the authenticated original runner. The route reads the independently approved final frame through journal replay. A different actor, another tenant, an unfinished run or a denied decision cannot release text. Keep the Harness under its existing trusted synthetic execution restrictions.
- Call `route.mailbox(authenticated_domain, raw)` with a domain from verified channel identity and a complete Mailbox envelope. Only TASK_REQUEST with a nonblank body up to 4096 UTF-8 bytes and no context packet is accepted. PeerBinding checks both gateways and structured addresses.
- With the adapters extra installed, call `route.a2a(adapter, authenticated_domain, raw)` for a host-configured A2AAdapter. This private carrier accepts up to 65536 bytes of UTF-8 JSON. Its exact fields are id, sender, receiver and task. Task contains type TASK_REQUEST and parameters with a single envelope string containing the serialized Mailbox message. Outer and inner message IDs and routes must match. The adapter translates locally. This check excludes remote A2A negotiation and delivery.

Each call returns a durable run ID. Preserve that receipt and acknowledge upstream only after successful submission. Replaying the same authenticated domain and message ID through either mail transport resolves to the same registered event. A changed envelope conflicts. Keep source-to-graph routing stable and persist upstream ACKs separately. Release pause permits receipt recovery and draining. Reconcile conflicting receipts before attempting new work. The protected checkpoint contains task text and the queue value, so apply the site's data retention controls.

## Verify locally

With local PostgreSQL tools available, run the following on a private POSIX test host.

~~~sh
python -m pytest -o addopts= -q -rs tests/test_production_tasks.py tests/mailbox tests/agent_harness
~~~

The integration test uses a disposable database, an independently reviewed local Harness run, a reopened journal, direct and A2A-carried envelopes, a conflicting subject and a worker draining after pause. It checks actual queue values in completed checkpoints. No remote service is contacted.

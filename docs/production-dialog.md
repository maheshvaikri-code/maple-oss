# Submit a reviewed Bot answer from Workspace

A trusted Python host can bind one private Workspace, one author and one independent reviewer to a [registered text release](production-runtime.md). This integration uses the Bot retrieval engine, the Workspace turn parser and persistent review state. It adds no public listener or permissions to the preview applications.

Run from the source checkout with `apps/maple-bot/src` on PYTHONPATH. Supply a dedicated submitter database login, the reviewed private manifest and a new 0700 directory owned by the host. Keep the directory outside the checkout and separate from the Bot documents. The host must authenticate sessions and resolve the current grant on every invocation. Return canonical tenant, workspace, principal and role strings, or raise PermissionError on failure. Never take these values from a message. Apply host request size limits, session expiry and rate limits before calling the integration.

~~~python
from tools._production_dialog import Dialog
from tools._production_manifest import load

dialog = Dialog(
    sender, load(manifest_path), "answer@r1", private_directory,
    [policy_path], resolve_session, author="alice", reviewer="bob",
)
try:
    draft = dialog.ask(author_session, {
        "threadId": "case-14", "runId": "request-42",
        "messages": [{"id": "msg-1", "role": "user", "content": "Returns"}],
    })
    dialog.decide(author_session, {
        "threadId": "case-14", "revision": draft["revision"],
        "action": "submit", "draft": draft["draft"],
    })
    queue = dialog.state(reviewer_session)
finally:
    dialog.close()
~~~

Each tab in the retrieved quote becomes a single space before review. A search miss creates no draft. Authors can edit the retrieved text before submission. Review the complete final text, including citations, for sensitivity and accuracy. After a separate human decision call `dialog.decide` with the reviewer session, threadId, observed revision and action approve or reject. Reopen the same binding for later sessions. An approved item appears in `dialog.state(author_session)["items"]` with status completed and a receipt. Only after author confirmation call `dialog.deliver(author_session, thread_id, receipt)`. The approved text becomes the sole question submitted to the release. The result is a durable run ID. Inspect the run separately in Studio. Approval does not publish an answer or activate a release.

Preserve the original thread and run IDs on retries. The event identity includes the scope, author, thread and run. Reopening a populated directory with a different release, scope or principal fails. Use a new directory for a different binding, retain old records according to site policy and keep IDs unique across directories. Back up the private snapshot and protect it as plaintext. The local Workspace store has one process owner, up to 50 threads and eight turns per thread. Enforce site retention and independent reviewer provisioning separately.

Run `python -m pytest -o addopts= -q tests/test_production_dialog.py` as an unprivileged POSIX user with PostgreSQL binaries on PATH and pg8000 installed. The synthetic test uses a private cluster, separate release roles and a local deterministic worker.

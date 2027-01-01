"""Bot retrieval, private Workspace approval and live local graph admission."""

from __future__ import annotations

import os
from dataclasses import replace
from pathlib import Path
from threading import Event
from unittest.mock import patch

import pytest

from maple.autonomy.workflow import WorkflowContext
from maple.durable import Database, DurableError
from maple.durable.graph_runtime import Deployment, install_dispatch
from tests import test_studio_shared
from tools._production_dialog import Dialog
from tools._production_gate import control, install
from tools._production_manifest import Bundle
from tools._production_service import worker
from tools.production_agent import manifest

cluster = test_studio_shared.cluster
pytestmark = pytest.mark.skipif(
    os.name != "posix", reason="Private POSIX Workspace required"
)


@pytest.mark.durable
def test_cited_review_release_and_reopen(
    cluster: Database, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.syspath_prepend(
        str(Path(__file__).resolve().parents[1] / "apps/maple-bot/src")
    )
    entry = manifest("org", "orders", "r1", "http://127.0.0.1:6930/v1", "model")[
        "deployments"
    ][0]
    item = Deployment(workspace="orders", **entry)
    bundle = Bundle("org", "orders", (item,))
    cluster.install()
    install_dispatch(cluster)
    install(cluster, item.workspace)
    item.define(cluster)
    with cluster._transaction() as cur:
        cur.execute("CREATE ROLE dialog_submit LOGIN")
        cur.execute("CREATE ROLE dialog_operator LOGIN")
        cur.execute("CREATE ROLE dialog_approver LOGIN")
        cur.execute("CREATE ROLE dialog_worker LOGIN")
    cluster.grant("dialog_submit", "orders", "submitter")
    cluster.grant("dialog_operator", "orders", "operator")
    cluster.grant("dialog_approver", "orders", "approver")
    cluster.grant("dialog_worker", "orders", "worker", item.capability)
    sender = replace(cluster, user="dialog_submit")
    operator = replace(cluster, user="dialog_operator")
    approver = replace(cluster, user="dialog_approver")
    runner = replace(cluster, user="dialog_worker")
    directory = tmp_path / "review"
    directory.mkdir(mode=0o700)
    doc = tmp_path / "guide.md"
    doc.write_text("Returns\tare available within thirty days.")
    claims = {
        "a": ("org", "orders", "alice", "author"),
        "b": ("org", "orders", "bob", "reviewer"),
        "c": ("other", "orders", "alice", "author"),
        "d": ("org", "other", "alice", "author"),
        "e": ("org", "orders", "alice", "reviewer"),
    }

    def open_dialog(scope: Bundle = bundle) -> Dialog:
        return Dialog(
            sender,
            scope,
            item.capability,
            directory,
            [doc],
            claims.__getitem__,
            author="alice",
            reviewer="bob",
        )

    app = open_dialog()
    body = dict(
        threadId="order",
        runId="first",
        messages=[dict(id="m", role="user", content="Returns")],
    )
    try:
        for invalid in ["b", "c", "d", "e"]:
            with pytest.raises(PermissionError):
                app.ask(invalid, body)
        with pytest.raises(ValueError):
            app.ask("a", dict(body, tools=["shell"]))
        with pytest.raises(ValueError, match="No cited"):
            app.ask(
                "a", dict(body, messages=[dict(id="m", role="user", content="missing")])
            )
        assert not app.state("a")["items"]
        draft = app.ask("a", body)
        assert draft["draft"].startswith("[guide.md:1-1]")
        assert "Returns are available" in draft["draft"]
        assert app.ask("a", body) == draft
        assert not app.state("b")["items"]
        text = "Summarize this policy. " + draft["draft"]
        with pytest.raises(ValueError, match="model input limit"):
            app.decide(
                "a",
                dict(threadId="order", action="submit", revision=1, draft="😀" * 1025),
            )
        app.decide("a", dict(threadId="order", action="submit", revision=1, draft=text))
        with pytest.raises(PermissionError):
            app.deliver("a", "order", "")
        approval = dict(threadId="order", action="approve", revision=2)
        with pytest.raises(PermissionError):
            app.decide("a", approval)
        receipt = app.decide("b", approval)["items"][0]["receipt"]
        for who, key in [("b", receipt), ("a", "wrong"), ("c", receipt)]:
            with pytest.raises(PermissionError):
                app.deliver(who, "order", key)
        with pytest.raises(DurableError, match="RELEASE_INACTIVE"):
            app.deliver("a", "order", receipt)
    finally:
        app.close()
    with pytest.raises(PermissionError):
        open_dialog(replace(bundle, tenant="other"))
    control(operator, item, "propose", 0)
    stop = Event()
    ids: list[str] = []

    def idle(timeout: float) -> None:
        if ids:
            stop.set()
            return
        control(approver, item, "approve", 1)
        for _ in range(2):
            reopened = open_dialog()
            try:
                ids.append(reopened.deliver("a", "order", receipt))
            finally:
                reopened.close()
        control(operator, item, "pause", 2)

    observed: list[str] = []

    def respond(ctx: WorkflowContext) -> dict[str, str]:
        observed.append(ctx.state["question"])
        return {"answer": "ok"}

    with patch.object(stop, "wait", side_effect=idle):
        assert (
            worker(
                runner,
                item,
                "writer",
                {
                    "measure": lambda ctx: {"size": len(ctx.state["question"])},
                    "respond": respond,
                },
                stop,
            )
            == 2
        )
    assert len(ids) == 2 and ids[0] == ids[1]
    assert observed == [text]
    assert item.plan.status(sender, ids[0])["state"] == "completed"

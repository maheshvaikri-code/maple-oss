"""Operator acceptance tests for the private application rollout workflow."""

from __future__ import annotations

import hashlib
import json
import os
import secrets
from dataclasses import replace
from pathlib import Path
from threading import Event
from time import time
from typing import Any
from unittest.mock import patch

import pytest

from maple.durable import Database
from maple.durable.graph_runtime import install_dispatch
from maple.durable.registry import Registry
from maple.observe import Event as Record
from maple.observe import RateCard, sign, usage
from tests import test_studio_shared
from tools._production_gate import control, install
from tools._production_manifest import load
from tools._production_service import event, worker
from tools._production_tasks import triage_handlers
from tools.production_rollout import main

cluster = test_studio_shared.cluster
pytestmark = pytest.mark.skipif(os.name != "posix", reason="POSIX operator files")
PLAN: dict[str, Any] = dict(
    schema=1,
    tenant="northstar",
    version="r7",
    profile="triage",
    applications=["agent-harness", "mailbox", "a2a"],
    workspaces=["pilot", "orders"],
    minimum_completed=1,
)


def private(path: Path, data: bytes) -> None:
    path.touch(mode=0o600)
    path.write_bytes(data)


def create(path: Path, **settings: Any) -> list[str]:
    private(path, json.dumps({**PLAN, **settings}).encode())
    return ["--plan", str(path)]


@pytest.mark.parametrize(
    "changes",
    [
        {"applications": ["workspace"]},
        {"applications": []},
        {"applications": ["mailbox"] * 2},
        {"workspaces": ["a", "a"]},
        {"workspaces": ["../x"]},
        {"workspaces": []},
        {"minimum_completed": False},
        {"minimum_completed": 0},
        {"schema": True},
        {"handler": "run.py"},
        {"profile": "answer"},
        {"tenant": "bad/tenant"},
    ],
)
def test_bad_campaign(tmp_path: Path, changes: dict[str, Any]) -> None:
    assert main([*create(tmp_path / "plan", **changes), "prepare"]) != 0
    assert not (tmp_path / "pilot.json").exists()


def test_onboarding_is_repeatable_and_never_overwrites(
    tmp_path: Path, capsys: Any
) -> None:
    args = create(tmp_path / "plan")
    with patch.object(Database, "from_env", side_effect=AssertionError):
        assert main([*args, "prepare"]) == 0
        prepared = json.loads(capsys.readouterr().out)
        assert main([*args, "prepare"]) == 0
        assert json.loads(capsys.readouterr().out) == prepared
        assert load(tmp_path / "pilot.json").workspace == "pilot"
        altered = tmp_path / "orders.json"
        altered.write_bytes(b"other")
        assert main([*args, "prepare"]) != 0
        assert altered.read_bytes() == b"other"
        assert (
            main([*args, "check", "--pin", prepared["pin"], "--workspace", "pilot"])
            != 0
        )


@pytest.mark.durable
def test_staged_promotion(cluster: Database, tmp_path: Path, capsys: Any) -> None:
    args = create(tmp_path / "plan")
    assert main([*args, "prepare"]) == 0
    pin = json.loads(capsys.readouterr().out)["pin"]
    cluster.install()
    install_dispatch(cluster)
    with cluster._transaction() as cur:
        for name in ("publisher", "checker", "sender", "runner"):
            cur.execute(f"CREATE ROLE {name} LOGIN")
    operator = replace(cluster, user="publisher")
    checker = replace(cluster, user="checker")
    sender = replace(cluster, user="sender")
    runner = replace(cluster, user="runner")
    first, second = [
        load(tmp_path / f"{ws}.json").select("triage@r7") for ws in PLAN["workspaces"]
    ]
    registrations = {}
    for item in (first, second):
        ws = item.workspace
        install(cluster, ws)
        item.define(cluster)
        cluster.grant("publisher", ws, "operator")
        cluster.grant("checker", ws, "approver")
        cluster.grant("sender", ws, "submitter")
        cluster.grant("runner", ws, "worker", item.capability)
        registrations[ws] = Registry(runner, ws).register(
            "local", [item.capability], 120
        )

    def act(
        db: Database, command: str, ws: str, revision: int, expected: str = pin
    ) -> int:
        with patch.object(Database, "from_env", return_value=db):
            return main(
                [
                    *args,
                    command,
                    "--pin",
                    expected,
                    "--workspace",
                    ws,
                    "--revision",
                    str(revision),
                ]
            )

    assert act(operator, "propose", "orders", 0) != 0
    assert act(operator, "propose", "pilot", 0, "a" * 64) != 0
    assert act(operator, "propose", "pilot", 0) == 0
    assert act(operator, "approve", "pilot", 1) != 0
    assert act(checker, "approve", "pilot", 0) != 0
    assert act(checker, "approve", "pilot", 1) == 0
    assert act(operator, "propose", "orders", 0) != 0
    rid = event(
        sender, first, "trial", "first", dict(task="invoice", evidence="b" * 64)
    )
    assert (
        worker(runner, first, "worker", triage_handlers(first), Event(), max_steps=2)
        == 2
    )
    assert first.plan.status(sender, rid)["state"] == "completed"
    Registry(runner, "pilot").withdraw("local", registrations["pilot"])
    assert act(operator, "propose", "orders", 0) != 0
    Registry(runner, "pilot").register("restored", [first.capability], 120)
    assert act(operator, "propose", "orders", 0) == 0
    control(operator, first, "pause", 2)
    assert act(checker, "approve", "orders", 1) != 0
    assert (
        control(checker, second)["pending"] and not control(checker, second)["active"]
    )
    control(operator, first, "propose", 3)
    control(checker, first, "approve", 4)
    assert act(checker, "approve", "orders", 1) == 0
    assert control(operator, second)["active"]


def test_signed_model_quality(tmp_path: Path, capsys: Any) -> None:
    args = create(
        tmp_path / "plan",
        profile="answer",
        applications=["workspace", "bot", "web-network", "web-fleet"],
        endpoint="http://127.0.0.1:6930/v1",
        model="local",
        quality=dict(
            producer="judge",
            dataset="support",
            cases=["returns"],
            baseline="stable",
            minimum_bp=9000,
            maximum_drop_bp=200,
            maximum_cost_nusd=8,
            max_age_seconds=120,
        ),
    )
    assert main([*args, "prepare"]) == 0
    pin = json.loads(capsys.readouterr().out)["pin"]
    key = secrets.token_bytes(32)
    private(tmp_path / "key", key)

    def batch(
        release: str,
        score: int = 9400,
        price: int = 2,
        age: int = 0,
        model: str = "local",
    ) -> bytes:
        rows = []
        for kind in ("model", "eval"):
            identity = json.dumps(
                ["support", release, "returns", kind], separators=(",", ":")
            )
            record = Record(
                "northstar",
                "judge",
                hashlib.sha256(identity.encode()).hexdigest(),
                release,
                int(time() * 1000) - age * 1000,
                kind,
                "ok",
                "responder",
                model=model,
                score_bp=score if kind == "eval" else None,
            )
            rows.append(
                usage(record, 1, 1, rates=RateCard("card", price, price, 0, 0))
                if kind == "model"
                else record
            )
        return sign(rows, key)

    private(tmp_path / "before", batch("stable"))
    command = [
        *args,
        "verify",
        "--pin",
        pin,
        "--key-file",
        str(tmp_path / "key"),
        "--baseline-file",
        str(tmp_path / "before"),
        "--candidate-file",
        str(tmp_path / "after"),
    ]
    for raw in (
        batch("other"),
        batch(pin, score=9100),
        batch(pin, price=5),
        batch(pin, age=240),
        batch(pin, model="different"),
        b"bad",
    ):
        private(tmp_path / "after", raw)
        assert main(command) != 0
    private(tmp_path / "after", batch(pin))
    assert main(command) == 0

"""Release tests use the guarded engine, the real project fleet and shared meter."""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

import pytest

from tests.studio_exercise_lab import studio_lab
from tests.test_studio_fleet_http import _CONFIG, command
from tests.test_studio_graph_engine import _parent
from tools._studio_ecosystem import Lab
from tools._studio_graph_components import Components, execute

_Row = dict[str, Any]


@pytest.fixture
def setup(tmp_path: Path) -> tuple[Components, Lab, _Row, _Row]:
    lab = studio_lab(tmp_path)
    doc = _parent()
    doc["graph"]["state"].update(topic="string", previous="string")
    doc["graph"]["inputs"] += ["topic", "previous"]
    assert (
        lab.graph_request(*lab.scope, "author", dict(op="save", base=0, document=doc))[
            "version"
        ]
        == 1
    )
    lab.fleet_request(*lab.scope, "author", json.loads(command("create", 0, **_CONFIG)))
    components = Components()
    agent = components.request(lab, "author", dict(op="component-list", version=1))[
        "agents"
    ][0]
    binding = dict(
        kind="agent",
        topic="topic",
        memory="previous",
        **{k: agent[k] for k in ("id", "version", "fingerprint")},
    )
    case = dict(
        inputs=dict(amount=1, topic="access", previous="prior"),
        expect={},
        contains=dict(route="expiry date"),
    )
    body = dict(
        op="component-test",
        revision=0,
        version=1,
        bindings=dict(review=binding),
        suite=[case],
    )
    return components, lab, doc, body


_Setup = tuple[Components, Lab, _Row, _Row]


def test_reject_invalid_without_mutation(setup: _Setup) -> None:
    comp, lab, doc, body = setup
    with pytest.raises(PermissionError):
        comp.request(lab, "reviewer", body)
    changes: _Row
    for changes in (
        dict(version=True),
        dict(revision=False),
        dict(extra=True),
        dict(version=2),
        dict(bindings={"review": dict(kind="map", fields={"route": "amount"})}),
        dict(bindings={"review": dict(kind="map", fields={"route": "route"})}),
        dict(bindings={"review": dict(body["bindings"]["review"], fingerprint="bad")}),
        dict(suite=[]),
        dict(suite=body["suite"] * 9),
        dict(suite=[dict(body["suite"][0], expect={"amount": True})]),
    ):
        assert "error" in comp.request(lab, "author", dict(body, **changes))
    assert comp.pin(lab, 1, doc) == {}
    assert lab.project_meter(None, None)["used"] == 0
    lab.project_meter(1, True)
    assert "budget" in comp.request(lab, "author", body)["error"]


def test_real_fleet_repeatable_evidence_and_immutable_pin(setup: _Setup) -> None:
    comp, lab, doc, body = setup
    result = comp.request(lab, "author", body)
    assert result["evidence"]["passed"], result
    assert result["evidence"]["covered"] == ["prepare", "review"]
    assert "error" in comp.request(lab, "author", body)
    assert (
        comp.request(lab, "author", dict(body, revision=1))["evidence"]
        == result["evidence"]
    )
    assert lab.project_meter(None, None)["used"] == 2
    review = comp.request(lab, "reviewer", dict(op="component-list", version=1))
    assert review["evidence"] == result["evidence"]
    assert all(
        key not in json.dumps(review)
        for key in ("expiry date", "prior", "topic", "access")
    )
    pin = comp.pin(lab, 1, doc)
    assert "config" not in json.dumps(comp.recipe(1))
    lab.fleet_request(
        *lab.scope, "author", json.loads(command("archive", 1, "agent-1"))
    )
    with pytest.raises(ValueError, match="active"):
        comp.pin(lab, 1, doc)
    assert execute(pin, "prepare", {}) is None
    writes = execute(pin, "review", body["suite"][0]["inputs"])
    assert writes and "prior" in writes["route"] and "expiry date" in writes["route"]


def test_failed_assertions_denial_and_recovery(setup: _Setup) -> None:
    comp, lab, doc, body = setup
    case = body["suite"][0]
    bindings = dict(review=dict(kind="map", fields=dict(route="topic")))
    body.update(bindings=bindings)
    failed = comp.request(lab, "author", body)
    assert failed["evidence"]["results"][0]["missed"] == ["route"]
    with pytest.raises(ValueError, match="Pass"):
        comp.pin(lab, 1, doc)
    case["contains"]["route"] = "access"
    case["inputs"]["amount"] = 50000
    denied = comp.request(lab, "author", dict(body, revision=1))
    assert not denied["evidence"]["passed"]
    assert denied["evidence"]["uncovered"] == ["review"]
    case["inputs"]["amount"] = 1
    assert comp.request(lab, "author", dict(body, revision=2))["evidence"]["passed"]
    assert execute(comp.pin(lab, 1, doc), "review", dict(topic="other")) == {
        "route": "other"
    }


def test_fixed_writes_must_match_schema(setup: _Setup) -> None:
    comp, lab, doc, body = setup
    fixed: _Row = dict(kind="fixed", values={"route": False})
    body["bindings"] = {"review": fixed}
    assert "error" in comp.request(lab, "author", body)
    fixed["values"]["route"] = "expiry date"
    assert comp.request(lab, "author", body)["evidence"]["passed"]
    assert execute(comp.pin(lab, 1, doc), "review", {}) == fixed["values"]


@pytest.mark.skipif(os.name != "posix", reason="private Studio lab")
def test_staging_rejects_different_agent(setup: _Setup, tmp_path: Path) -> None:
    from contextlib import ExitStack
    from types import SimpleNamespace

    from tools._studio_graph_home import Home, _digest

    components, dev, doc, body = setup
    assert components.request(dev, "author", body)["evidence"]["passed"]
    artifact = dict(document=doc, recipe=components.recipe(1))
    digest = _digest(artifact)
    root = tmp_path / "home"
    root.mkdir(mode=0o700)
    folder = tmp_path / "stage"
    folder.mkdir()
    stage = Lab(folder, *dev.scope)
    changed = dict(_CONFIG, prompt="Summarize {topic}")
    stage.fleet_request(
        *stage.scope, "author", json.loads(command("create", 0, **changed))
    )
    target = Components()
    runtime = SimpleNamespace(
        _bindings=lambda: target,
        request=lambda source, message: target.request(stage, source.role, message),
    )
    source = SimpleNamespace(role="author", lab_graph=stage.graph_request)
    with ExitStack() as stack:
        home = Home(root, stack)
        project = home.bind(stage, "staging", runtime)
        active = SimpleNamespace(
            state="approved",
            admitting=True,
            running=True,
            item=SimpleNamespace(plan=SimpleNamespace(fingerprint="pin")),
        )
        home.live[_digest([*dev.scope, "development"])] = SimpleNamespace(
            _releases={1: active}
        )
        project.mail.save(
            dict(
                summary=dict(version=1, digest=digest, fingerprint="pin"),
                artifact=json.dumps(artifact),
            )
        )
        result = project.request(
            source, dict(op="project-import", digest=digest, base=0)
        )
        assert result["version"] == 1 and "warning" in result
        assert "error" in project.request(source, dict(op="propose", version=1))
        assert not target.recipe(1)

"""The production Studio port accepts only registered work and redacted reads."""

import json
import sys
from dataclasses import replace
from unittest.mock import Mock

import pytest

from maple.durable import Database, DurableError
from tests.studio_graph_runtime_lab import _invoice
from tests.studio_lab import TENANT, WORKSPACE
from tools import _production_gate, _studio_graph_runtime
from tools._production_manifest import Bundle
from tools._studio_data import StudioData
from tools._studio_graph_runtime import attach, attach_production
from tools.management_studio import StudioServer, main


@pytest.fixture
def source(monkeypatch: pytest.MonkeyPatch) -> StudioData:
    studio = StudioData(
        tenant=TENANT,
        workspace=WORKSPACE,
        role="author",
        operator=Database("operator", "policy"),
        reporting=Database("reporting", "policy"),
        runtime=Database("monitor", "runtime"),
    )
    monkeypatch.setattr(studio, "_changes", Mock())
    return studio


@pytest.fixture
def bundle() -> Bundle:
    return Bundle(TENANT, WORKSPACE, (_invoice(),))


@pytest.fixture
def control(monkeypatch: pytest.MonkeyPatch, bundle: Bundle) -> Mock:
    deployment = bundle.deployments[0]
    status = dict(
        capability=deployment.capability,
        fingerprint=deployment.plan.fingerprint,
        active=False,
        pending=True,
        workers=0,
        ready=False,
        revision=1,
        inputs="private",
        recent=[dict(action="propose", at="2027-01-01", revision=1, actor="private")],
    )
    gate = Mock(return_value=status)
    monkeypatch.setattr(_production_gate, "control", gate)
    monkeypatch.setattr(_studio_graph_runtime, "_check_login", Mock())
    return gate


LOGIN = Database("dedicated", "runtime")


def test_binding_rejects_cross_scope_and_unmanaged_listener(
    source: StudioData, bundle: Bundle, control: Mock
) -> None:
    for invalid in (
        replace(bundle, tenant="other"),
        replace(bundle, workspace="elsewhere"),
    ):
        with pytest.raises(ValueError):
            attach_production(source, LOGIN, invalid)
    with pytest.raises(ValueError):
        attach_production(source, source._runtime, bundle)
    control.assert_not_called()
    control.side_effect = DurableError("NOT_ENROLLED")
    with pytest.raises(DurableError, match="NOT_ENROLLED"):
        attach_production(source, LOGIN, bundle)
    assert "graph_runtime" not in vars(source)
    control.side_effect = None
    attach_production(source, LOGIN, bundle)
    with pytest.raises(ValueError, match="managed identity"):
        StudioServer(source)


def test_readiness_has_no_release_mutations_or_private_fields(
    source: StudioData, bundle: Bundle, control: Mock
) -> None:
    attach_production(source, LOGIN, bundle)
    control.reset_mock()
    request = vars(source)["graph_runtime"]
    for op in ("pause", "propose", "approve", "reject", "install"):
        assert "error" in request(source, "author", dict(op=op))
    assert "error" in request(source, "author", dict(op="readiness", action="approve"))
    assert not request(source, "read", dict(op="catalog"))["canSubmit"]
    with pytest.raises(PermissionError):
        request(source, "read", dict(op="submit"))
    control.assert_not_called()
    result = request(source, "read", dict(op="readiness"))
    control.assert_called_once_with(LOGIN, bundle.deployments[0])
    assert "private" not in json.dumps(result)
    assert result["deployments"][0]["workers"] == 0
    assert result["deployments"][0]["pending"]
    control.side_effect = DurableError("FORBIDDEN")
    with pytest.raises(PermissionError):
        request(source, "author", dict(op="readiness"))


def test_lab_has_no_production_port(
    source: StudioData, bundle: Bundle, control: Mock
) -> None:
    attach(source, LOGIN, bundle.deployments)
    request = vars(source)["graph_runtime"]
    assert "error" in request(source, "author", dict(op="readiness"))
    assert "production_runtime" not in vars(source)
    control.assert_not_called()


@pytest.mark.parametrize("identity", [[], ["--identity", "credentials"]])
def test_production_cli_needs_identity_and_dedicated_login(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    identity: list[str],
) -> None:
    monkeypatch.delenv("MAPLE_PRODUCTION_PG_USER", raising=False)
    if not identity:
        monkeypatch.setenv("MAPLE_PRODUCTION_PG_USER", "dedicated")
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "studio",
            "--tenant",
            TENANT,
            "--workspace",
            WORKSPACE,
            "--role",
            "author",
            "--production-manifest",
            "bundle",
            *identity,
        ],
    )
    with pytest.raises(SystemExit, match="2"):
        main()
    assert "Production requires" in capsys.readouterr().err

"""Operator comparisons and redacted governance checks."""

from __future__ import annotations

import json
from dataclasses import asdict, replace
from pathlib import Path
from unittest.mock import Mock

import pytest

from maple.security._managed_policy import Grant, Rule
from maple.security._policy_watch import Snapshot, compare, dashboard, load, offboard

_GRANT = Grant("worker", "cli", "reader", "triage", "internal", 100)
_RULE = Rule("reader", "GET", ("v1", "private"), "data:read", "triage", "internal")
_BASE = Snapshot("acme", 1, (_GRANT,), (_RULE,))
_JSON = json.dumps(asdict(_BASE))


@pytest.mark.parametrize(
    "payload",
    [
        "[]",
        "{}",
        '{"extra": null,' + _JSON[1:],
        '{"tenant": "acme",' + _JSON[1:],
        _JSON.replace('"worker"', '"worker", "subject": "worker"'),
        _JSON.replace('"acme"', '"foreign tenant"'),
        _JSON.replace('"version": 1', '"version": true'),
        _JSON.replace('"version": 1', '"version": 0'),
        _JSON.replace("100", "NaN"),
        _JSON.replace("100", "false"),
        _JSON.replace('"subject"', '"unknown"'),
        _JSON.replace('["v1", "private"]', '"private"'),
        _JSON.replace('"GET"', '"DELETE"'),
        _JSON.replace('"scope"', '"extra"'),
        json.dumps(dict(asdict(_BASE), grants={})),
        json.dumps(dict(asdict(_BASE), rules="")),
        json.dumps(dict(asdict(_BASE), grants=[asdict(_GRANT)] * 2)),
        json.dumps(dict(asdict(_BASE), rules=[asdict(_RULE)] * 2)),
        "[" * 5000 + "]" * 5000,
    ],
    ids=(
        "array empty extra duplicate_tenant duplicate_subject bad_tenant "
        "boolean_version zero_version nan boolean_expiry unknown_key path "
        "method scope grants rules duplicate_grant duplicate_rule depth"
    ).split(),
)
def test_load_rejects_malformed_snapshot(tmp_path: Path, payload: str) -> None:
    path = tmp_path / "expected.json"
    path.write_text(payload, encoding="utf-8")
    with pytest.raises(ValueError):
        load(path)


def test_load_round_trip_and_size_boundary(tmp_path: Path) -> None:
    path = tmp_path / "expected.json"
    data = _JSON.encode().ljust(1024**2)
    path.write_bytes(data)
    assert load(path) == _BASE
    for bad in (data + b" ", b"\xff"):
        path.write_bytes(bad)
        with pytest.raises(ValueError):
            load(path)


def test_offboard_removes_every_client_and_preserves_unrelated_grants() -> None:
    other = replace(_GRANT, subject="Worker")
    before = replace(_BASE, grants=(_GRANT, other, replace(_GRANT, client_id="web")))
    after = offboard(before, "worker")
    assert after == replace(_BASE, grants=(other,))
    assert offboard(after, "worker") == after
    assert len(before.grants) == 3
    with pytest.raises(ValueError):
        offboard(before, "worker ")


def test_compare_shows_exact_changes_and_order() -> None:
    new = replace(_GRANT, expires_at=200)
    route = replace(_RULE, method="POST")
    after = Snapshot("acme", 2, (new,), (route,))
    diff = compare(_BASE, after)
    assert diff["before_version"] == 1 and diff["after_version"] == 2
    assert diff["grants_added"] == [asdict(new)]
    assert diff["grants_removed"] == [asdict(_GRANT)]
    assert diff["rules_added"] == [dict(asdict(route), path=["v1", "private"])]
    assert diff["rules_removed"] == [dict(asdict(_RULE), path=["v1", "private"])]
    assert json.loads(json.dumps(diff)) == diff
    pair = replace(_BASE, grants=(_GRANT, new))
    assert compare(pair, replace(pair, grants=(new, _GRANT)))["grants_reordered"]


@pytest.fixture
def authority() -> Mock:
    source = Mock(tenant="acme")
    source.current.return_value = (1, _BASE.grants, _BASE.rules)
    source.report.return_value = {"one": {"allowed": 2, "denied": 3}}
    return source


def test_tenant_mismatch_rejected_before_io(authority: Mock) -> None:
    foreign = replace(_BASE, tenant="other")
    with pytest.raises(ValueError):
        compare(_BASE, foreign)
    with pytest.raises(ValueError):
        dashboard(authority, foreign)
    assert not authority.mock_calls


def test_dashboard_redacts_detects_drift_and_counts_live_expiry(
    authority: Mock, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("maple.security._policy_watch.time", lambda: 100)
    assert dashboard(authority, _BASE) == {
        "version": 1,
        "drift": False,
        "expired_grants": 1,
        "nodes": {"one": {"allowed": 2, "denied": 3}},
    }
    for expected in (
        replace(_BASE, version=2),
        replace(_BASE, grants=()),
        replace(_BASE, rules=()),
    ):
        assert dashboard(authority, expected)["drift"] is True
    authority.current.return_value = (2, (replace(_GRANT, expires_at=101),), ())
    assert dashboard(authority, _BASE)["expired_grants"] == 0


@pytest.mark.parametrize("operation", ["current", "report"])
def test_dashboard_propagates_outage(authority: Mock, operation: str) -> None:
    getattr(authority, operation).side_effect = TimeoutError
    with pytest.raises(TimeoutError):
        dashboard(authority, _BASE)

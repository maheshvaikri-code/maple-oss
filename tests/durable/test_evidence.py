"""Manifest validation and CLI tests without a database or driver."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from unittest.mock import Mock

import pytest

from maple.durable import Database, DurableError, evidence

DB = Database("operator", "lab")
NAMES = (
    "grants runs tasks events definitions capacity mail coordination succession".split()
)


def pin(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


@pytest.fixture
def snapshot(monkeypatch: pytest.MonkeyPatch) -> Mock:
    read = Mock(return_value=dict.fromkeys(NAMES, (0, "a" * 64)))
    monkeypatch.setattr(evidence, "inventory", read)
    return read


@pytest.mark.parametrize(
    "case",
    [
        "version",
        "bool_version",
        "workspace",
        "bad_workspace",
        "missing",
        "extra",
        "null",
        "unknown",
        "negative",
        "boolean",
        "overflow",
        "float",
        "hex",
        "duplicate",
        "invalid",
        "nested",
        "oversize",
        "wrong_pin",
        "changed_bytes",
    ],
)
def test_reject_before_read(snapshot: Mock, case: str) -> None:
    original = evidence.capture(DB, "lab")
    snapshot.reset_mock()
    doc = json.loads(original)
    categories = doc["categories"]
    row = categories["mail"]
    if case in ("version", "bool_version"):
        doc["version"] = 2 if case == "version" else True
    elif case == "workspace":
        doc["workspace"] = "other"
    elif case == "bad_workspace":
        doc["workspace"] = "invalid workspace"
    elif case == "missing":
        del categories["mail"]
    elif case == "extra":
        categories["extra"] = row
    elif case == "null":
        categories["mail"] = None
    elif case == "unknown":
        row["payload"] = "private"
    elif case == "hex":
        row["sha256"] = "g" * 64
    elif case in ("negative", "boolean", "overflow", "float"):
        row["count"] = {
            "negative": -1,
            "boolean": False,
            "overflow": 2**63,
            "float": 0.0,
        }[case]
    data = (json.dumps(doc, sort_keys=True, separators=(",", ":")) + "\n").encode()
    if case == "duplicate":
        data = b'{"version":1,' + data[1:]
    elif case == "invalid":
        data = b"\xff"
    elif case == "nested":
        data = b"[" * 4000 + b"]" * 4000
    elif case == "oversize":
        data = data.ljust(16385)
    elif case == "changed_bytes":
        data = data.replace(b'"count":0', b'"count":1')
    expected = {"wrong_pin": "x", "changed_bytes": pin(original)}.get(case, pin(data))
    with pytest.raises(DurableError):
        evidence.compare(
            DB,
            "invalid workspace" if case == "bad_workspace" else "lab",
            data,
            expected_sha256=expected,
        )
    snapshot.assert_not_called()


def test_capture_and_compare(snapshot: Mock) -> None:
    data = evidence.capture(DB, "lab")
    snapshot.assert_called_once_with(DB, "lab")
    assert data == evidence.capture(DB, "lab")
    assert data.endswith(b"\n")
    assert json.loads(data) == {
        "version": 1,
        "workspace": "lab",
        "categories": {name: {"count": 0, "sha256": "a" * 64} for name in NAMES},
    }
    assert evidence.compare(DB, "lab", data, expected_sha256=pin(data)) == ()
    snapshot.return_value["tasks"] = (0, "b" * 64)
    snapshot.return_value["mail"] = (1, "a" * 64)
    assert evidence.compare(DB, "lab", data, expected_sha256=pin(data)) == (
        "mail",
        "tasks",
    )


def test_command(
    snapshot: Mock,
    tmp_path: Path,
    capsysbinary: pytest.CaptureFixture[bytes],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("MAPLE_PG_USER", "operator")
    monkeypatch.setenv("MAPLE_PG_DATABASE", "lab")
    assert evidence.main(["capture", "lab"]) == 0
    data = capsysbinary.readouterr().out
    assert data == evidence.capture(DB, "lab")
    path = tmp_path / "private"
    path.write_bytes(data)
    args = ["compare", "lab", str(path), "--sha256", pin(data)]
    assert evidence.main(args) == 0
    assert json.loads(capsysbinary.readouterr().out) == {"matched": True, "changed": []}
    snapshot.return_value["events"] = (1, "b" * 64)
    assert evidence.main(args) == 1
    assert json.loads(capsysbinary.readouterr().out) == {
        "matched": False,
        "changed": ["events"],
    }
    snapshot.side_effect = DurableError("PRIVATE_DATABASE_DETAIL")
    assert evidence.main(args) == 2
    snapshot.reset_mock()
    path.write_bytes(data.ljust(16385))
    assert evidence.main(args) == 2
    assert evidence.main(args[:-2]) == 2
    assert evidence.main(["private"]) == 2
    snapshot.assert_not_called()
    out, err = capsysbinary.readouterr()
    assert not out and err and b"private" not in err.lower()


@pytest.mark.parametrize("flag", ["--help", "-h", "-hh"])
def test_help_cannot_bypass_comparison(flag: str, snapshot: Mock) -> None:
    assert evidence.main(["compare", flag, "missing", "--sha256", "bad"]) == 2
    assert evidence.main(["compare", "lab", flag, "--sha256", "bad"]) == 2
    assert evidence.main(["capture", "lab", flag]) == 2
    snapshot.assert_not_called()


def test_literal_help_names(
    snapshot: Mock,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsysbinary: pytest.CaptureFixture[bytes],
) -> None:
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("MAPLE_PG_USER", "operator")
    monkeypatch.setenv("MAPLE_PG_DATABASE", "lab")
    assert evidence.main(["capture", "--", "--help"]) == 0
    data = capsysbinary.readouterr().out
    Path("-h").write_bytes(data)
    assert evidence.main(["compare", "--sha256", pin(data), "--", "--help", "-h"]) == 0
    assert json.loads(capsysbinary.readouterr().out) == {"matched": True, "changed": []}
    assert snapshot.call_count == 2

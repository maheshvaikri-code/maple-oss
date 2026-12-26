"""Exercise actual ledger and CLI paths."""

import json
import os
import sys

import pytest

from maple.observe import Ledger
from maple.operations.__main__ import main
from maple.operations.observe import publish
from maple.operations.runtime import Boundary, Failure
from maple.operations.telemetry import Recorder, RotatingJSONL


def test_report_check_and_ledger(tmp_path, monkeypatch, capsys):
    tmp_path.chmod(0o700)
    path = tmp_path / "closed.jsonl"
    ops = Boundary("synthetic", recorder=Recorder(sink=RotatingJSONL(path)))
    ops.call("agent", "actor", lambda: True)
    monkeypatch.setattr(sys, "argv", ["operations", str(path), "--format", "check"])
    assert main() == 0
    capsys.readouterr()
    with pytest.raises(Failure) as exc:
        ops.call(
            "agent", "actor", lambda: (_ for _ in ()).throw(TimeoutError("private"))
        )
    assert exc.value.status == 504 and not exc.value.error["retryable"]
    assert main() == 1
    assert json.loads(capsys.readouterr().out)["agent"]["severity"] == "SEV2"
    request_id = exc.value.error["request_id"]
    monkeypatch.setattr(
        sys,
        "argv",
        ["operations", str(path), "--format", "html", "--request-id", request_id],
    )
    assert main() == 0
    page = capsys.readouterr().out
    assert request_id in page and "private" not in page
    ledger_path = tmp_path / "ledger"
    if os.name != "posix":
        with pytest.raises(ValueError, match="ledger requires POSIX private storage"):
            Ledger(ledger_path, "synthetic")
        assert not ledger_path.exists()
        return
    ledger = Ledger(ledger_path, "synthetic")
    assert publish(ops, ledger, "ops") == 2
    assert publish(ops, ledger, "ops") == 0
    with pytest.raises(ValueError, match="tenant mismatch"):
        publish(ops, Ledger(tmp_path / "other", "other"), "ops")
    events = {e.event_id: e for e in ledger.read()}
    assert events[request_id].trace_id == exc.value.error["trace_id"]
    assert events[request_id].status == "error"


@pytest.mark.parametrize("data", [b"", b"{", b'{"key":"private"}\n', b"x" * 1025])
def test_bad_snapshot_reports_unknown(tmp_path, data, monkeypatch, capsys):
    path = tmp_path / "snap"
    path.write_bytes(data)
    monkeypatch.setattr(sys, "argv", ["operations", str(path), "--format", "check"])
    assert main() == 2
    assert "private" not in str(capsys.readouterr())

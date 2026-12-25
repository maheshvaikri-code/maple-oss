import json
import sys
from pathlib import Path

import pytest

from maple.connect.__main__ import main


def test_cli_lifecycle(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    root = tmp_path / "desk"

    def run(command: str, *args: str, status: int = 0) -> str:
        monkeypatch.setattr(sys, "argv", ["connect", command, str(root), *args])
        assert main() == status
        captured = capsys.readouterr()
        assert not (captured.out and captured.err)
        return (captured.err or captured.out).strip()

    assert json.loads(run("init"))["initialized"]
    assert run("init", status=4) == "directory_exists"
    assert len(json.loads(run("catalog"))) == 3
    assert len(json.loads(run("catalog", "inventory"))) == 1
    for name in ("inventory", "catalog", "records"):
        assert json.loads(run("call", name + ".lookup", "A1"))["id"] == "A1"
    assert run("call", "catalog.lookup", "missing") == "null"
    assert run("call", "other.read", "A1", status=3) == "denied"
    events = run("history")
    assert "A1" not in events and len(json.loads(events)) == 10
    (root / "audit.sqlite").rename(root / "archived")
    assert run("history", status=3) == "audit_unavailable"

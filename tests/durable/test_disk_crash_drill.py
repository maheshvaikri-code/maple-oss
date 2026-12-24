"""A clean restart or missing redo cannot qualify as crash recovery."""

import plistlib
from contextlib import nullcontext
from pathlib import Path
from unittest.mock import Mock

import pytest

from tools import durable_disk_crash_drill as drill


@pytest.mark.parametrize(
    "missing", ["automatic recovery in progress", "redo starts at", "redo done at"]
)
def test_require_redo_rejects_missing_evidence(missing: str) -> None:
    evidence = (
        "automatic recovery in progress\nredo starts at 0/111\nredo done at 0/222"
    )
    drill._require_redo(evidence)
    with pytest.raises(RuntimeError, match="WAL"):
        drill._require_redo(evidence.replace(missing, ""))


@pytest.mark.parametrize("device", ["tmpfs", "/dev/ram0", "overlay", "server:/tmp"])
def test_reject_non_disk_lab(device: str, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        drill.subprocess,
        "check_output",
        Mock(return_value=f"Filesystem\n{device} 123 10 113 5% /tmp\n"),
    )
    with pytest.raises(RuntimeError, match="disk"):
        drill._disk(Path("/tmp"))


@pytest.mark.parametrize("protocol", ["RAM Disk", "Disk Image"])
def test_reject_virtual_disk(protocol: str, monkeypatch: pytest.MonkeyPatch) -> None:
    info = {
        "Internal": True,
        "APFSPhysicalStores": ["disk0s2"],
        "BusProtocol": protocol,
    }
    monkeypatch.setattr(
        drill.subprocess,
        "check_output",
        Mock(
            side_effect=[
                "Filesystem\n/dev/disk3s5 123 10 113 5% /tmp\n",
                plistlib.dumps(info),
            ]
        ),
    )
    with pytest.raises(RuntimeError, match="disk-backed"):
        drill._disk(Path("/tmp"))


def test_missing_open_transaction_aborts_before_stop(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    client, command, cursor = Mock(), Mock(), Mock()
    cursor.fetchone.return_value = ({"run_id": "unfinished"},)
    client.db._transaction.return_value = nullcontext(cursor)
    client.submit.return_value = {"run_id": "prior"}
    monkeypatch.setattr(drill, "_client", Mock(return_value=client))
    monkeypatch.setattr(drill, "_scalar", Mock(return_value=False))
    monkeypatch.setattr(drill, "_command", command)
    with pytest.raises(RuntimeError, match="open sender"):
        drill._crash(Mock(), Path("unused"), {"run_id": "prior"})
    command.assert_not_called()

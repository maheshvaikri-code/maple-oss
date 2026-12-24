"""Rollback admission and history checks, without a PostgreSQL dependency."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import Mock, patch

import pytest

from maple.durable import Database
from tools import durable_rollback_drill as drill


def _history() -> list[dict[str, object]]:
    return [
        {"kind": kind}
        for kind in ("accepted", "queued", "claimed", "completed", "succeeded")
    ]


@pytest.mark.parametrize(
    "error",
    ["version", "receipt", "history", "result", "plan", "state", "queued history"],
)
def test_mismatch_never_starts_worker(error: str) -> None:
    db = Database("owner", "postgres")
    client = Mock()
    client.status.return_value = {"state": "running" if error == "state" else "queued"}
    client.result.return_value = {"echo": "wrong" if error == "result" else "done"}
    events = _history()
    if error == "history":
        events[0]["principal"] = "unexpected"
    queued = _history()[:2]
    if error == "queued history":
        queued[0]["principal"] = "unexpected"
    client.history.side_effect = [events, queued]
    with patch.object(drill, "_previous") as previous, patch.object(
        drill, "_reconcile"
    ) as reconcile, patch.object(drill, "_client", return_value=client), patch.object(
        drill, "_scalar", return_value=error != "plan"
    ):
        previous.return_value = "wrong" if error == "version" else drill._VERSION
        if error == "receipt":
            reconcile.side_effect = RuntimeError("receipt mismatch")
        with pytest.raises(RuntimeError, match=error):
            drill._resume(
                db,
                Path("/trusted/maple"),
                {"done": {"run_id": "one"}, "pending": {"run_id": "two"}},
                _history(),
                _history()[:2],
            )
        assert all(call.args[-1] == "--version" for call in previous.call_args_list)


@pytest.mark.parametrize("change", ["duplicate", "missing", "reordered", "prefix"])
def test_changed_completion_history_refused(change: str) -> None:
    events = _history()
    if change == "duplicate":
        events.insert(2, events[2])
    elif change == "missing":
        events.pop()
    elif change == "reordered":
        events.reverse()
    else:
        events[0]["principal"] = "changed"
    with pytest.raises(RuntimeError, match="history"):
        drill._check_history(events, _history()[:2])


def test_single_completion_preserves_prefix() -> None:
    drill._check_history(_history(), _history()[:2])

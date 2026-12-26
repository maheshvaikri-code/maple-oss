"""Public evidence surface and redaction."""

from __future__ import annotations

import json
import secrets
from pathlib import Path

import pytest

from maple.security.access_policy import Permission
from maple.security.governance import AuditJournal, control_report


def test_report_only_aggregates_retained_decisions(tmp_path: Path) -> None:
    journal = AuditJournal(
        tmp_path / "journal",
        tenant="tenant-abc",
        key=secrets.token_bytes(32),
        retention_seconds=60,
    )
    assert control_report(journal)["evidence"] == "empty"
    permission = Permission(
        "tenant-abc",
        "reviewer",
        "console",
        "POST",
        ("private-path",),
        "approval:decide",
    )
    for outcome, reviewed in (("denied", False), ("allowed", True), ("allowed", False)):
        assert journal.record(
            permission,
            version=721,
            outcome=outcome,
            classification="restricted",
            reviewed=reviewed,
        )
    counts = {
        label: {"allowed": 0, "denied": 0}
        for label in ("unknown", "public", "internal", "confidential")
    }
    counts["restricted"] = {"allowed": 2, "denied": 1}
    assert json.loads(json.dumps(control_report(journal))) == {
        "evidence": "observed",
        "decisions": 3,
        "independently_reviewed_allows": 1,
        "by_classification": counts,
    }


def test_unavailable_journal_never_reports_empty(tmp_path: Path) -> None:
    path = tmp_path / "journal"
    journal = AuditJournal(
        path,
        tenant="one",
        key=secrets.token_bytes(32),
        retention_seconds=60,
    )
    path.rename(tmp_path / "offline")
    with pytest.raises(ValueError):
        control_report(journal)

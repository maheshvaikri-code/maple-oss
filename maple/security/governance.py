# Copyright (C) 2025 Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)
"""Opt-in managed admission and local control evidence for EnterpriseRunServer."""

from __future__ import annotations

from ._governance_journal import AuditJournal, AuditRecord
from ._managed_policy import Grant, ManagedPolicy, Rule

__all__ = [
    "AuditJournal",
    "AuditRecord",
    "Grant",
    "ManagedPolicy",
    "Rule",
    "control_report",
]


def control_report(journal: AuditJournal) -> dict[str, object]:
    """Summarize one retained snapshot. Read failures propagate to the caller.

    Counts describe decisions, including denials during preflight. An independent
    assignment check does not imply a particular human decision or workflow effect.
    """
    records = journal.snapshot()
    counts = {
        label: {"allowed": 0, "denied": 0}
        for label in ("unknown", "public", "internal", "confidential", "restricted")
    }
    reviewed = 0
    for row in records:
        if row.classification not in counts or row.outcome not in ("allowed", "denied"):
            raise ValueError("Invalid evidence category")
        counts[row.classification][row.outcome] += 1
        if row.reviewed and row.outcome == "allowed":
            reviewed += 1
    return {
        "evidence": "observed" if records else "empty",
        "decisions": len(records),
        "independently_reviewed_allows": reviewed,
        "by_classification": counts,
    }

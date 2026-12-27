"""The reference installer must detect drift and never overwrite local edits."""

import hashlib
import json
from pathlib import Path

import pytest

from tools import design_references as refs


def test_design_reference_pins() -> None:
    rows = json.loads(refs._LOCK.read_text())
    assert len({r["path"] for r in rows}) == len(rows) == 26
    assert {r["revision"][:8] for r in rows} == {"bada7b70", "82d613b2", "46fe6de8"}


def test_local_edits_preserved(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    lock = tmp_path / "lock"
    doc = tmp_path / "guide.md"
    doc.write_text("original")
    row = {"path": doc.name, "sha256": hashlib.sha256(doc.read_bytes()).hexdigest()}
    lock.write_text(json.dumps([row]))
    monkeypatch.setattr(refs, "_LOCK", lock)
    assert refs.verify(tmp_path) == 1
    doc.write_text("edited")
    with pytest.raises(ValueError):
        refs.verify(tmp_path, install=True)
    assert doc.read_text() == "edited"

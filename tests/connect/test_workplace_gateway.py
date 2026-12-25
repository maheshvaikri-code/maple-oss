# Copyright (C) 2025 Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)
"""Workplace discovery and gateway conformance."""

import json
import sys
from collections import Counter
from http.client import HTTPSConnection
from typing import Any
from unittest.mock import patch

import pytest
from reader_checks import check_approved_read, check_configuration_and_failure_redaction
from test_workplace_collaboration import CASES as COLLABORATION
from test_workplace_hr import CASES as HR
from test_workplace_itsm import CASES as ITSM
from test_workplace_productivity import CASES as PRODUCTIVITY

from maple.connect import ConnectError, workplace_inventory, workplace_reader
from maple.connect.__main__ import main
from maple.connect.workplace import _PROFILES

CASES = {**PRODUCTIVITY, **COLLABORATION, **HR, **ITSM}


def test_catalog(capsys: Any) -> None:
    rows = workplace_inventory()
    assert len(rows) == len(CASES) == len(_PROFILES) == 50
    assert Counter(r["category"] for r in rows) == {
        "productivity": 12,
        "collaboration": 12,
        "hr": 12,
        "itsm": 14,
    }
    assert {r["operation"] for r in rows} == {name + ".read" for name in CASES}
    assert all(r["approval"] and r["auth"] != "none" for r in rows)
    slugs = ["catalog", "inventory", "records"]
    with patch.object(HTTPSConnection, "connect") as network:
        for command in ("messaging", "devops", "data", "business", "workplace"):
            with patch.object(sys, "argv", ["connect", command]):
                assert main() == 0
                slugs.extend(
                    row["operation"].split(".")[0]
                    for row in json.loads(capsys.readouterr().out)
                )
        assert len(slugs) == len(set(slugs)) == 195
        with patch.object(sys, "argv", ["connect", "workplace", "ITSM"]):
            assert main() == 0
            assert json.loads(capsys.readouterr().out) == [
                r for r in rows if r["category"] == "itsm"
            ]
        with patch.object(sys, "argv", ["connect", "workplace", "x" * 129]):
            assert main() == 3
            assert capsys.readouterr().err.strip() == "invalid"
        network.assert_not_called()
    rows[0]["parameters"].clear()
    assert workplace_inventory()[0]["parameters"]
    assert workplace_inventory("!" * 128) == []
    with pytest.raises(ConnectError, match="invalid"):
        workplace_reader("unknown", {})


@pytest.mark.parametrize("name", CASES)
def test_approved_read(name: str) -> None:
    check_approved_read(name, workplace_reader, _PROFILES[name], *CASES[name])


@pytest.mark.parametrize("name", CASES)
def test_configuration_and_failure_redaction(name: str) -> None:
    check_configuration_and_failure_redaction(
        name, workplace_reader, _PROFILES[name], *CASES[name]
    )

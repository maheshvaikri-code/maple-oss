# Copyright (C) 2025 Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)
"""Synthetic business operations through the Core registry and HTTP serializer."""

import json
import sys
from collections import Counter
from http.client import HTTPSConnection
from typing import Any
from unittest.mock import patch

import pytest
from reader_checks import check_approved_read, check_configuration_and_failure_redaction
from test_business_crm import CASES as CRM
from test_business_erp import CASES as ERP
from test_business_finance import CASES as FINANCE

from maple.connect import (
    ConnectError,
    business_inventory,
    business_reader,
    data_inventory,
    developer_inventory,
)
from maple.connect.__main__ import main
from maple.connect.business import _PROFILES

CASES = {**CRM, **ERP, **FINANCE}


def test_catalog(capsys: Any) -> None:
    rows = business_inventory()
    assert len(rows) == len(CASES) == len(_PROFILES) == 50
    assert Counter(r["category"] for r in rows) == {"crm": 17, "erp": 16, "finance": 17}
    assert {r["operation"] for r in rows} == {name + ".read" for name in CASES}
    assert (
        len({r["operation"] for r in rows + data_inventory() + developer_inventory()})
        == 125
    )
    rows[0]["parameters"].clear()
    assert business_inventory()[0]["parameters"]
    with patch.object(sys, "argv", ["connect", "business", "FINANCE"]), patch.object(
        HTTPSConnection, "connect"
    ) as network:
        assert main() == 0
        assert json.loads(capsys.readouterr().out) == [
            r for r in rows if r["category"] == "finance"
        ]
        network.assert_not_called()
    assert business_inventory("!" * 128) == []
    with pytest.raises(ConnectError, match="invalid"):
        business_inventory("!" * 129)


@pytest.mark.parametrize("name", CASES)
def test_approved_read(name: str) -> None:
    check_approved_read(name, business_reader, _PROFILES[name], *CASES[name])


@pytest.mark.parametrize("name", CASES)
def test_configuration_and_failure_redaction(name: str) -> None:
    check_configuration_and_failure_redaction(
        name, business_reader, _PROFILES[name], *CASES[name]
    )

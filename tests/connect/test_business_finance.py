# Copyright (C) 2025 Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)
"""Synthetic finance contracts, including each nested response envelope."""

from copy import deepcopy
from typing import Dict, Tuple

import pytest

from maple.connect.business.finance import PROFILES
from maple.connect.contract import ConnectError
from maple.connect.devops.profile import Data, Parts

CASES: Dict[str, Tuple[Parts, Data]] = {
    "adyen": (("store",), {"id": "store", "status": "Active"}),
    "dodopayments": (("pdt_1",), {"product_id": "pdt_1", "is_recurring": False}),
    "flutterwave": (
        ("25",),
        {"status": "success", "data": {"id": 25, "interval": "weekly"}},
    ),
    "freshbooks": (
        ("acct", "74"),
        {
            "response": {
                "result": {
                    "invoice": {"accountid": "acct", "id": 74, "v3_status": "paid"}
                }
            }
        },
    ),
    "gocardless": (("PM1",), {"payments": {"id": "PM1", "status": "confirmed"}}),
    "lago": (("monthly",), {"plan": {"code": "monthly", "pay_in_advance": True}}),
    "lemonsqueezy": (
        ("5",),
        {"data": {"type": "products", "id": "5", "attributes": {"status": "draft"}}},
    ),
    "mollie": (("tr_1",), {"resource": "payment", "id": "tr_1", "status": "paid"}),
    "orb": (("plan1",), {"id": "plan1", "status": "draft"}),
    "paddle": (("pro_1",), {"data": {"id": "pro_1", "status": "archived"}}),
    "paypal": (("P-1",), {"id": "P-1", "status": "ACTIVE"}),
    "paystack": (
        ("PLN_1",),
        {"status": True, "data": {"plan_code": "PLN_1", "send_invoices": True}},
    ),
    "polar": (("product1",), {"id": "product1", "is_archived": False}),
    "razorpay": (("pay_1",), {"entity": "payment", "id": "pay_1", "captured": True}),
    "square": (("L1",), {"location": {"id": "L1", "status": "INACTIVE"}}),
    "stripe": (("prod_1",), {"object": "product", "id": "prod_1", "active": True}),
    "wise": (("55",), {"id": 55, "status": "processing"}),
}

_EXPECTED = {
    "adyen": (
        "management-live.adyen.com/v3/merchants/store",
        "header:X-API-Key",
        {"status": "Active"},
    ),
    "dodopayments": (
        "live.dodopayments.com/products/pdt_1",
        "bearer",
        {"is_recurring": False},
    ),
    "flutterwave": (
        "api.flutterwave.com/v3/payment-plans/25",
        "bearer",
        {"interval": "weekly"},
    ),
    "freshbooks": (
        "api.freshbooks.com/accounting/account/acct/invoices/invoices/74",
        "bearer",
        {"status": "paid"},
    ),
    "gocardless": (
        "api.gocardless.com/payments/PM1",
        "bearer",
        {"status": "confirmed"},
    ),
    "lago": (
        "api.getlago.com/api/v1/plans/monthly",
        "bearer",
        {"pay_in_advance": True},
    ),
    "lemonsqueezy": (
        "api.lemonsqueezy.com/v1/products/5",
        "bearer",
        {"status": "draft"},
    ),
    "mollie": ("api.mollie.com/v2/payments/tr_1", "bearer", {"status": "paid"}),
    "orb": ("api.withorb.com/v1/plans/plan1", "bearer", {"status": "draft"}),
    "paddle": ("api.paddle.com/products/pro_1", "bearer", {"status": "archived"}),
    "paypal": ("api-m.paypal.com/v1/billing/plans/P-1", "bearer", {"status": "ACTIVE"}),
    "paystack": ("api.paystack.co/plan/PLN_1", "bearer", {"send_invoices": True}),
    "polar": ("api.polar.sh/v1/products/product1", "bearer", {"is_archived": False}),
    "razorpay": ("api.razorpay.com/v1/payments/pay_1", "basic", {"captured": True}),
    "square": (
        "connect.squareup.com/v2/locations/L1",
        "bearer",
        {"status": "INACTIVE"},
    ),
    "stripe": ("api.stripe.com/v1/products/prod_1", "bearer", {"active": True}),
    "wise": ("api.wise.com/2026Q4/transfers/55", "bearer", {"status": "processing"}),
}


def _reject_invalid(name: str, data: Data, node: Data, parts: Parts) -> None:
    for key, value in list(node.items()):
        if isinstance(value, dict):
            _reject_invalid(name, data, value, parts)
        del node[key]
        with pytest.raises(ConnectError):
            PROFILES[name].project(data, parts)
        for bad in (None, [0], 1, "unknown"):
            node[key] = bad
            with pytest.raises(ConnectError):
                PROFILES[name].project(data, parts)
        node[key] = value


@pytest.mark.parametrize("name", CASES)
def test_rejects_wrong_identity_and_invalid_fields(name: str) -> None:
    parts, raw = deepcopy(CASES[name])
    project = PROFILES[name].project
    for index in range(len(parts)):
        with pytest.raises(ConnectError):
            project(raw, parts[:index] + ("99",) + parts[index + 1 :])
    _reject_invalid(name, raw, raw, parts)
    for key in ("error", "errors"):
        with pytest.raises(ConnectError):
            project({**raw, key: "private"}, parts)


@pytest.mark.parametrize("name", CASES)
def test_fixed_route_and_scalar_projection(name: str) -> None:
    parts, raw = CASES[name]
    route, auth, result = _EXPECTED[name]
    profile = PROFILES[name]
    assert profile.host + profile.path.format(*parts) == route
    assert profile.auth == auth
    assert (
        profile.project({**raw, "customer": "private", "balance": 55}, parts) == result
    )


def test_inventory_and_protocol_headers() -> None:
    assert set(CASES) == set(PROFILES) == set(_EXPECTED)
    assert len(PROFILES) == 17
    assert dict(PROFILES["gocardless"].headers)["GoCardless-Version"] == "2015-07-06"
    assert dict(PROFILES["polar"].headers)["Polar-Version"] == "2026-10"
    assert dict(PROFILES["square"].headers)["Square-Version"] == "2026-11-18"
    assert dict(PROFILES["lemonsqueezy"].headers) == {
        "Accept": "application/vnd.api+json",
        "Content-Type": "application/vnd.api+json",
    }

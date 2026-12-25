# Copyright (C) 2025 Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)
"""Offline contracts for the ERP and commerce readers."""

from copy import deepcopy
from typing import Dict, Tuple

import pytest

from maple.connect.business.erp import PROFILES
from maple.connect.contract import ConnectError
from maple.connect.devops.profile import Data, Parts

_COMPANY = "00000000-0000-4000-8000-000000000004"
_ITEM = "00000000-0000-4000-8000-000000000007"

CASES: Dict[str, Tuple[Parts, Data]] = {
    "akeneo": (("item-7",), {"identifier": "item-7", "enabled": True}),
    "businesscentral": (
        ("Production", _COMPANY, _ITEM),
        {"id": _ITEM, "blocked": False},
    ),
    "commercetools": (
        ("demo", _ITEM),
        {"id": _ITEM, "masterData": {"published": True}},
    ),
    "ebay": (("7",), {"offerId": "7", "status": "PUBLISHED"}),
    "ecwid": (("4", "7"), {"id": 7, "enabled": False}),
    "erpnext": (("item-7",), {"data": {"name": "item-7", "disabled": 0}}),
    "katana": (("7",), {"id": 7, "is_sellable": True}),
    "magento": (("item-7",), {"sku": "item-7", "status": 2}),
    "printful": (
        ("7",),
        {"code": 200, "result": {"sync_product": {"id": 7, "is_ignored": False}}},
    ),
    "printify": (("4", "item-7"), {"shop_id": 4, "id": "item-7", "visible": True}),
    "shipstation": (("7",), {"warehouseId": 7, "isDefault": True}),
    "shopify": (("7",), {"location": {"id": 7, "active": False}}),
    "snipeit": (("7",), {"id": 7, "requestable": True}),
    "squarespace": (("item-7",), {"products": [{"id": "item-7", "isVisible": True}]}),
    "swell": (("item-7",), {"id": "item-7", "active": False}),
    "woocommerce": (("7",), {"id": 7, "featured": True}),
}

# Host, route, credential scheme, projected result, wire field to corrupt.
_EXPECTED = {
    "akeneo": (
        "",
        "/api/rest/v1/products/item-7",
        "bearer",
        {"enabled": True},
        "enabled",
    ),
    "businesscentral": (
        "api.businesscentral.dynamics.com",
        f"/v2.0/Production/api/v2.0/companies({_COMPANY})/items({_ITEM})",
        "bearer",
        {"blocked": False},
        "blocked",
    ),
    "commercetools": (
        "",
        f"/demo/products/{_ITEM}",
        "bearer",
        {"published": True},
        "masterData.published",
    ),
    "ebay": (
        "api.ebay.com",
        "/sell/inventory/v1/offer/7",
        "bearer",
        {"status": "PUBLISHED"},
        "status",
    ),
    "ecwid": (
        "app.ecwid.com",
        "/api/v3/4/products/7",
        "bearer",
        {"enabled": False},
        "enabled",
    ),
    "erpnext": (
        "",
        "/api/resource/Item/item-7",
        "bearer",
        {"disabled": False},
        "data.disabled",
    ),
    "katana": (
        "api.katanamrp.com",
        "/v1/products/7",
        "bearer",
        {"sellable": True},
        "is_sellable",
    ),
    "magento": (
        "",
        "/rest/default/V1/products/item-7",
        "bearer",
        {"enabled": False},
        "status",
    ),
    "printful": (
        "api.printful.com",
        "/sync/products/7",
        "bearer",
        {"ignored": False},
        "result.sync_product.is_ignored",
    ),
    "printify": (
        "api.printify.com",
        "/v1/shops/4/products/item-7.json",
        "bearer",
        {"visible": True},
        "visible",
    ),
    "shipstation": (
        "ssapi.shipstation.com",
        "/warehouses/7",
        "basic",
        {"default": True},
        "isDefault",
    ),
    "shopify": (
        "",
        "/admin/api/2026-07/locations/7.json",
        "header:X-Shopify-Access-Token",
        {"active": False},
        "location.active",
    ),
    "snipeit": (
        "",
        "/api/v1/hardware/7",
        "bearer",
        {"requestable": True},
        "requestable",
    ),
    "squarespace": (
        "api.squarespace.com",
        "/v2/commerce/products/item-7",
        "bearer",
        {"visible": True},
        "products.0.isVisible",
    ),
    "swell": (
        "api.swell.store",
        "/products/item-7",
        "basic",
        {"active": False},
        "active",
    ),
    "woocommerce": (
        "",
        "/wp-json/wc/v3/products/7",
        "basic",
        {"featured": True},
        "featured",
    ),
}


@pytest.mark.parametrize("service", CASES)
def test_rejects_wrong_resource_and_malformed_field(service: str) -> None:
    parts, raw = CASES[service]
    project = PROFILES[service].project
    with pytest.raises(ConnectError):
        project(raw, parts[:-1] + ("8",))
    bad = deepcopy(raw)
    *parents, key = _EXPECTED[service][-1].split(".")
    target = bad
    for parent in parents:
        target = target[parent] if isinstance(target, dict) else target[int(parent)]
    for value in (None, "unexpected", True if type(target[key]) is int else 1):
        target[key] = value
        with pytest.raises(ConnectError):
            project(bad, parts)


@pytest.mark.parametrize(
    "service,override",
    [
        ("erpnext", {"data": {"name": "item-7", "disabled": 2}}),
        ("magento", {"status": 0}),
        ("printful", {"code": 400}),
        ("printify", {"shop_id": 5}),
        ("squarespace", {"products": []}),
        ("squarespace", {"products": [{"id": "item-7", "isVisible": True}, {}]}),
        ("squarespace", {"products": [None]}),
        ("woocommerce", {"id": "7"}),
    ],
)
def test_rejects_ambiguous_or_invalid_records(service: str, override: Data) -> None:
    parts, raw = CASES[service]
    with pytest.raises(ConnectError):
        PROFILES[service].project({**raw, **override}, parts)


@pytest.mark.parametrize("service", CASES)
def test_erp_contract(service: str) -> None:
    assert CASES.keys() == PROFILES.keys() == _EXPECTED.keys()
    profile = PROFILES[service]
    parts, raw = CASES[service]
    host, path, auth, expected, _ = _EXPECTED[service]
    assert len(profile.params) == len(parts)
    assert (profile.host, profile.path.format(*parts), profile.auth) == (
        host,
        path,
        auth,
    )
    result = profile.project({**raw, "notes": "private"}, parts)
    assert result == expected
    assert type(next(iter(result.values()))) is type(next(iter(expected.values())))

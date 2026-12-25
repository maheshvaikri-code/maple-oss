# Copyright (C) 2025 Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)
"""Synthetic storage API responses and expected request targets."""

from typing import Dict, Tuple

import pytest

from maple.connect.contract import ConnectError
from maple.connect.data.storage import PROFILES
from maple.connect.devops.profile import Data, Parts

_ARM = "/subscriptions/sub/resourceGroups/group/providers/"
_ACCOUNT = _ARM + "Microsoft.Storage/storageAccounts/store"
_DISK = _ARM + "Microsoft.Compute/disks/disk"

CASES: Dict[str, Tuple[Parts, Data]] = {
    "googledrive": (("doc",), {"id": "doc", "trashed": False}),
    "onedrive": (("item",), {"id": "item", "size": 0}),
    "box": (("234",), {"type": "file", "id": "234", "size": 12}),
    "sharepoint": (
        ("site.example", "collection", "web"),
        {"id": "site.example,collection,web", "isPersonalSite": False},
    ),
    "gcs": (("bucket",), {"name": "bucket", "metageneration": "123"}),
    "azurestorage": (
        ("sub", "group", "store"),
        {"id": _ACCOUNT, "properties": {"supportsHttpsTrafficOnly": True}},
    ),
    "azuredisks": (
        ("sub", "group", "disk"),
        {"id": _DISK, "properties": {"diskSizeGB": 10}},
    ),
    "r2": (
        ("account", "bucket"),
        {
            "success": True,
            "errors": [],
            "result": {"name": "bucket", "storage_class": "Standard"},
        },
    ),
    "digitaloceanvolumes": (("vol",), {"volume": {"id": "vol", "size_gigabytes": 32}}),
    "linodevolumes": (("76",), {"id": 76, "size": 20}),
    "hetznervolumes": (("77",), {"volume": {"id": 77, "size": 21}}),
    "vultrblock": (("vol",), {"block": {"id": "vol", "size_gb": 22}}),
    "cinder": (("vol",), {"volume": {"id": "vol", "size": 23}}),
    "scalewayblock": (
        ("fr-par-1", "vol"),
        {"id": "vol", "zone": "fr-par-1", "size": 1024},
    ),
}

_EXPECTED = {
    "googledrive": ("/drive/v3/files/doc?fields=id,trashed", {"trashed": False}),
    "onedrive": ("/v1.0/me/drive/items/item?$select=id,size", {"size_bytes": 0}),
    "box": ("/2.0/files/234?fields=id,type,size", {"size_bytes": 12}),
    "sharepoint": (
        "/v1.0/sites/site.example,collection,web?$select=id,isPersonalSite",
        {"personal": False},
    ),
    "gcs": ("/storage/v1/b/bucket?fields=name,metageneration", {"metageneration": 123}),
    "azurestorage": (_ACCOUNT + "?api-version=2024-01-01", {"https_only": True}),
    "azuredisks": (_DISK + "?api-version=2026-03-02", {"size_gb": 10}),
    "r2": (
        "/client/v4/accounts/account/r2/buckets/bucket",
        {"storage_class": "Standard"},
    ),
    "digitaloceanvolumes": ("/v2/volumes/vol", {"size_gib": 32}),
    "linodevolumes": ("/v4/volumes/76", {"size_gib": 20}),
    "hetznervolumes": ("/v1/volumes/77", {"size_gb": 21}),
    "vultrblock": ("/v2/blocks/vol", {"size_gb": 22}),
    "cinder": ("/v3/volumes/vol", {"size_gib": 23}),
    "scalewayblock": ("/block/v1/zones/fr-par-1/volumes/vol", {"size_bytes": 1024}),
}


@pytest.mark.parametrize("slug", sorted(PROFILES))
def test_storage_contract(slug: str) -> None:
    assert CASES.keys() == _EXPECTED.keys() == PROFILES.keys()
    parts, raw = CASES[slug]
    profile = PROFILES[slug]
    path, result = _EXPECTED[slug]
    assert len(profile.params) == len(parts)
    assert profile.path.format(*parts) == path
    assert (
        profile.project(dict(raw, description="private", url="private"), parts)
        == result
    )
    for malformed in ({}, dict(raw, error="denied"), dict(raw, errors=["denied"])):
        with pytest.raises(ConnectError):
            profile.project(malformed, parts)
    for i in range(len(parts)):
        if slug == "r2" and i == 0:
            continue  # R2 only echoes the bucket name.
        with pytest.raises(ConnectError):
            profile.project(raw, parts[:i] + ("999",) + parts[i + 1 :])


@pytest.mark.parametrize("bad", [-1, 2**63, True, None, "10", 1.5])
def test_size_is_bounded_integer(bad: object) -> None:
    with pytest.raises(ConnectError):
        PROFILES["onedrive"].project({"id": "item", "size": bad}, ("item",))


@pytest.mark.parametrize("bad", ["-1", "١", "1.0", "0" * 19 + "1", str(2**63), 1])
def test_metageneration_is_decimal_string(bad: object) -> None:
    with pytest.raises(ConnectError):
        PROFILES["gcs"].project({"name": "bucket", "metageneration": bad}, ("bucket",))


def test_r2_rejects_failures_and_untrusted_class() -> None:
    parts, raw = CASES["r2"]
    for response in (
        dict(raw, success=1),
        dict(raw, result={"name": "bucket", "storage_class": "private"}),
    ):
        with pytest.raises(ConnectError):
            PROFILES["r2"].project(response, parts)

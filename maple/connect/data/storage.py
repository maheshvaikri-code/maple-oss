# Copyright (C) 2025 Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)
"""Single-resource storage metadata. Supply read-only bearer tokens except
where indicated. OneDrive requires delegated Files.Read for the token owner's
drive. SharePoint takes the three components of the site's composite ID.
https://developers.google.com/workspace/drive/api/reference/rest/v3/files/get
https://learn.microsoft.com/en-us/graph/api/driveitem-get
https://developer.box.com/reference/get-files-id
https://learn.microsoft.com/en-us/graph/api/site-get
https://cloud.google.com/storage/docs/json_api/v1/buckets/get
https://learn.microsoft.com/en-us/rest/api/storagerp/storage-accounts/get-properties
https://learn.microsoft.com/en-us/rest/api/compute/disks/get

R2 requires an account-scoped token for the default jurisdiction. The account
is bound by the path and token, only the bucket name is echoed.
https://developers.cloudflare.com/api/r2/buckets/methods/get/
https://github.com/digitalocean/godo/blob/master/storage.go
https://techdocs.akamai.com/linode-api/reference/get-volume
https://docs.hetzner.cloud/reference/cloud#volumes-get-a-volume
https://github.com/vultr/govultr/blob/master/block_storage.go

X-Auth-Token carries a project-scoped Keystone token for a dedicated Cinder
3.67+ host with /v3 at the root, or a Scaleway secret key for Block Storage.
https://docs.openstack.org/api-ref/block-storage/v3/
https://www.scaleway.com/en/developers/api/block/
"""

from typing import Dict

from ..devops.profile import Data, Parts, Profile, field, require

_ARM = "/subscriptions/{0}/resourceGroups/{1}/providers/"
_ACCOUNT = _ARM + "Microsoft.Storage/storageAccounts/{2}"
_DISK = _ARM + "Microsoft.Compute/disks/{2}"


def _identify(data: Data, expected: str, path: str = "id") -> None:
    require("error" not in data and "errors" not in data)
    require(field(data, path, str) == expected)


def _count(data: Data, path: str) -> int:
    value = field(data, path, int)
    require(0 <= value < 2**63)
    return value


def _drive(data: Data, parts: Parts) -> Data:
    _identify(data, parts[0])
    return {"trashed": field(data, "trashed", bool)}


def _item(data: Data, parts: Parts) -> Data:
    _identify(data, parts[0])
    return {"size_bytes": _count(data, "size")}


def _box(data: Data, parts: Parts) -> Data:
    require(field(data, "type", str) == "file")
    return _item(data, parts)


def _site(data: Data, parts: Parts) -> Data:
    _identify(data, ",".join(parts))
    return {"personal": field(data, "isPersonalSite", bool)}


def _bucket(data: Data, parts: Parts) -> Data:
    _identify(data, parts[0], "name")
    version = field(data, "metageneration", str)
    require(1 <= len(version) <= 19 and version.isascii() and version.isdecimal())
    number = int(version)
    require(number < 2**63)
    return {"metageneration": number}


def _account(data: Data, parts: Parts) -> Data:
    _identify(data, _ACCOUNT.format(*parts))
    return {"https_only": field(data, "properties.supportsHttpsTrafficOnly", bool)}


def _disk(data: Data, parts: Parts) -> Data:
    _identify(data, _DISK.format(*parts))
    return {"size_gb": _count(data, "properties.diskSizeGB")}


def _r2(data: Data, parts: Parts) -> Data:
    require(
        "error" not in data and data.get("success") is True and data.get("errors") == []
    )
    require(field(data, "result.name", str) == parts[1])
    storage = field(data, "result.storage_class", str)
    require(storage in ("Standard", "InfrequentAccess"))
    return {"storage_class": storage}


def _digitalocean(data: Data, parts: Parts) -> Data:
    _identify(data, parts[0], "volume.id")
    return {"size_gib": _count(data, "volume.size_gigabytes")}


def _linode(data: Data, parts: Parts) -> Data:
    require("error" not in data and "errors" not in data)
    require(str(_count(data, "id")) == parts[0])
    return {"size_gib": _count(data, "size")}


def _hetzner(data: Data, parts: Parts) -> Data:
    require("error" not in data and "errors" not in data)
    require(str(_count(data, "volume.id")) == parts[0])
    return {"size_gb": _count(data, "volume.size")}


def _vultr(data: Data, parts: Parts) -> Data:
    _identify(data, parts[0], "block.id")
    return {"size_gb": _count(data, "block.size_gb")}


def _cinder(data: Data, parts: Parts) -> Data:
    _identify(data, parts[0], "volume.id")
    return {"size_gib": _count(data, "volume.size")}


def _scaleway(data: Data, parts: Parts) -> Data:
    _identify(data, parts[1])
    require(field(data, "zone", str) == parts[0])
    return {"size_bytes": _count(data, "size")}


PROFILES: Dict[str, Profile] = {
    "googledrive": Profile(
        "Google Drive file",
        "www.googleapis.com",
        ("file",),
        "/drive/v3/files/{0}?fields=id,trashed",
        "bearer",
        _drive,
    ),
    "onedrive": Profile(
        "OneDrive item",
        "graph.microsoft.com",
        ("item",),
        "/v1.0/me/drive/items/{0}?$select=id,size",
        "bearer",
        _item,
    ),
    "box": Profile(
        "Box file",
        "api.box.com",
        ("file",),
        "/2.0/files/{0}?fields=id,type,size",
        "bearer",
        _box,
    ),
    "sharepoint": Profile(
        "SharePoint site",
        "graph.microsoft.com",
        ("hostname", "collection", "web"),
        "/v1.0/sites/{0},{1},{2}?$select=id,isPersonalSite",
        "bearer",
        _site,
    ),
    "gcs": Profile(
        "Google Cloud Storage bucket",
        "storage.googleapis.com",
        ("bucket",),
        "/storage/v1/b/{0}?fields=name,metageneration",
        "bearer",
        _bucket,
    ),
    "azurestorage": Profile(
        "Azure Storage account",
        "management.azure.com",
        ("subscription", "group", "account"),
        _ACCOUNT + "?api-version=2024-01-01",
        "bearer",
        _account,
    ),
    "azuredisks": Profile(
        "Azure Managed Disks",
        "management.azure.com",
        ("subscription", "group", "disk"),
        _DISK + "?api-version=2026-03-02",
        "bearer",
        _disk,
    ),
    "r2": Profile(
        "Cloudflare R2 bucket",
        "api.cloudflare.com",
        ("account", "bucket"),
        "/client/v4/accounts/{0}/r2/buckets/{1}",
        "bearer",
        _r2,
    ),
    "digitaloceanvolumes": Profile(
        "DigitalOcean volume",
        "api.digitalocean.com",
        ("volume",),
        "/v2/volumes/{0}",
        "bearer",
        _digitalocean,
    ),
    "linodevolumes": Profile(
        "Linode volume",
        "api.linode.com",
        ("volume",),
        "/v4/volumes/{0}",
        "bearer",
        _linode,
    ),
    "hetznervolumes": Profile(
        "Hetzner volume",
        "api.hetzner.cloud",
        ("volume",),
        "/v1/volumes/{0}",
        "bearer",
        _hetzner,
    ),
    "vultrblock": Profile(
        "Vultr block storage",
        "api.vultr.com",
        ("block",),
        "/v2/blocks/{0}",
        "bearer",
        _vultr,
    ),
    "cinder": Profile(
        "OpenStack Cinder volume",
        "",
        ("volume",),
        "/v3/volumes/{0}",
        "header:X-Auth-Token",
        _cinder,
        headers=(("OpenStack-API-Version", "volume 3.67"),),
    ),
    "scalewayblock": Profile(
        "Scaleway block storage",
        "api.scaleway.com",
        ("zone", "volume"),
        "/block/v1/zones/{0}/volumes/{1}",
        "header:X-Auth-Token",
        _scaleway,
    ),
}

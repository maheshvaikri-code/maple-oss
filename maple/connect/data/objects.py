# Copyright (C) 2025 Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)
"""Amazon S3 HeadObject using one host-supplied presigned HEAD URL."""

from http.client import HTTPSConnection
from typing import Dict, Mapping, Optional
from urllib.parse import parse_qsl

from ..contract import ConnectError, Operation
from ..devops import _COMPONENT
from ..devops.profile import Data, Parts, require
from ..messaging import _matches

_REQUIRED = {
    "X-Amz-Algorithm",
    "X-Amz-Credential",
    "X-Amz-Date",
    "X-Amz-Expires",
    "X-Amz-SignedHeaders",
    "X-Amz-Signature",
}
_ALLOWED = _REQUIRED | {"X-Amz-Security-Token", "X-Amz-Content-Sha256", "x-id"}


def _query(url: str, expected: str) -> str:
    # Forward the original encoding. S3 authenticates the signature and expiry.
    base, _, query = url.partition("?")
    require(base == expected and _matches(r"[A-Za-z0-9%._~=&+-]{1,8192}", query))
    pairs = parse_qsl(
        query, strict_parsing=True, keep_blank_values=True, max_num_fields=9
    )
    params = dict(pairs)
    require(len(params) == len(pairs) and _REQUIRED <= params.keys() <= _ALLOWED)
    require(all(params.values()) and params["X-Amz-SignedHeaders"] == "host")
    require(params["X-Amz-Algorithm"] == "AWS4-HMAC-SHA256")
    require(params.get("x-id", "HeadObject") == "HeadObject")
    return query


def s3_reader(resources: Mapping[str, Parts], credential: Optional[str]) -> Operation:
    if not isinstance(resources, Mapping) or len(resources) != 1:
        raise ConnectError("invalid")
    name, parts = next(iter(resources.items()))
    if not _matches(_COMPONENT, name) or type(parts) is not tuple or len(parts) != 3:
        raise ConnectError("invalid")
    bucket, region, key = parts
    if (
        not _matches(r"[a-z0-9][a-z0-9-]{1,61}[a-z0-9]", bucket)
        or not _matches(r"[a-z]{2}-[a-z0-9-]{1,48}-[0-9]+", region)
        or len(region) > 63
        or type(key) is not str
        or len(key) > 1024
        or not all(_matches(_COMPONENT, part) for part in key.split("/"))
    ):
        raise ConnectError("invalid")
    host = f"{bucket}.s3.{region}.amazonaws.com"

    def lookup(args: Dict[str, str], secret: Optional[str]) -> Data:
        if args["resource"] != name or not secret:
            raise ConnectError("denied")
        try:
            query = _query(secret, f"https://{host}/{key}")
            connection = HTTPSConnection(host, timeout=10)
            try:
                connection.request("HEAD", f"/{key}?{query}")
                response = connection.getresponse()
                size = response.getheader("Content-Length")
                require(response.status == 200 and _matches(r"[0-9]{1,16}", size))
                require(response.getheader("Content-Range") is None)
                return {"size_bytes": int(size or "")}
            finally:
                connection.close()
        except Exception:
            failure = ConnectError("failed")
        raise failure

    return Operation(
        "s3.read",
        "Read approved S3 object size.",
        ("resource",),
        lookup,
        credential=credential,
    )

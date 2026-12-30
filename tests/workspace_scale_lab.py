"""Start two private Workspace gateways and bounded offline workers per stage."""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from collections.abc import Iterator
from contextlib import ExitStack, closing, contextmanager
from http.client import HTTPConnection
from typing import Any
from urllib.parse import urlsplit

from maple.durable import Database, Registry
from tests.workspace_runtime_lab import NODES, cluster, launch
from tools._workspace_team import TENANTS

Gateways = tuple[dict[str, Any], dict[str, Any]]


def post(
    gateway: dict[str, Any], tenant: str, path: str, body: dict[str, str]
) -> dict[str, Any]:
    """Use the listener's own synthetic author or Studio reader credentials."""
    profile = gateway["tenants"][tenant]
    if path == "/api/snapshot":
        url, key = profile["studio"]["url"], profile["studio"]["key"]
    else:
        url, key = gateway["url"], profile["alice"]
    port = urlsplit(url).port
    if not port or url != f"http://127.0.0.1:{port}":
        raise ValueError("Loopback required")
    with closing(HTTPConnection("127.0.0.1", port, timeout=40)) as conn:
        conn.request(
            "POST",
            path,
            json.dumps(body),
            {
                "Origin": url,
                "Authorization": "Bearer " + key,
                "Content-Type": "application/json",
            },
        )
        response = conn.getresponse()
        if response.status != 200:
            raise RuntimeError(f"Unexpected status {response.status}")
        data = json.loads(response.read())
        if not isinstance(data, dict):
            raise ValueError("Expected a JSON object")
        return data


def _ready(env: dict[str, str], gateways: Gateways, replicas: int) -> None:
    db = Database(
        env["MAPLE_PG_USER"], env["MAPLE_PG_DATABASE"], unix_sock=env["MAPLE_PG_SOCKET"]
    )
    if gateways[0]["url"] == gateways[1]["url"]:
        raise RuntimeError("Expected distinct gateways")
    for tenant in TENANTS:
        agents = Registry(db, tenant).discover("handbook@v1-pure")
        stages = Counter(str(row["agent_id"]).partition("-")[0] for row in agents)
        if stages != dict.fromkeys(NODES, replicas):
            raise RuntimeError("Incomplete worker registrations")
        for gateway in gateways:
            state = post(gateway, tenant, "/state", {})
            if (
                state["tenant"] != tenant
                or state["actor"] != "alice"
                or state["items"]
                or state["runtime"]["model"] is not None
                or state["runtime"]["pending"] is not None
            ):
                raise RuntimeError("Expected fresh offline workspace")


@contextmanager
def scaled(replicas: int) -> Iterator[Gateways]:
    """Publish credentials only after registrations and authenticated probes."""
    if type(replicas) is not int or not 1 <= replicas <= 3:
        raise ValueError("Expected 1 to 3 replicas per stage")
    with cluster() as env, launch(env, initialize=True) as first, launch(
        env
    ) as second, ExitStack() as stack:
        for node in NODES:
            for _ in range(replicas):
                if stack.enter_context(launch(env, node)) != {"node": node}:
                    raise RuntimeError("Unexpected worker identity")
        gateways = first, second
        _ready(env, gateways, replicas)
        yield gateways


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--replicas", type=int, choices=(1, 2, 3), default=1)
    args = parser.parse_args()
    try:
        with scaled(args.replicas) as gateways:
            print(json.dumps(gateways), flush=True)
            sys.stdin.readline()
    except KeyboardInterrupt:
        raise SystemExit(130) from None


if __name__ == "__main__":
    main()

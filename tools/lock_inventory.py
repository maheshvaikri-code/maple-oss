"""Emit a CycloneDX inventory of the qualification pins and flat Web v3 lock."""

from __future__ import annotations

import base64
import hashlib
import json
import re
import sys
from pathlib import Path
from typing import Any

PYTHON = Path("tools/durable-ci.lock")
WEB = Path("apps/maple-web/package-lock.json")
MAX_BYTES = 4 * 1024 * 1024
GROUPS = ("dependencies", "devDependencies", "optionalDependencies", "peerDependencies")


def require(condition: bool) -> None:
    if not condition:
        raise ValueError("invalid inventory input")


def read(path: Path) -> bytes:
    require(path.resolve() == Path.cwd() / path and path.is_file())
    with path.open("rb") as stream:
        data = stream.read(MAX_BYTES + 1)
    require(0 < len(data) <= MAX_BYTES)
    return data


def unique(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result = dict(pairs)
    require(len(result) == len(pairs))
    return result


def reject_constant(_: str) -> None:
    raise ValueError("invalid JSON number")


def parse(data: bytes) -> dict[str, Any]:
    result = json.loads(
        data.decode(), object_pairs_hook=unique, parse_constant=reject_constant
    )
    if not isinstance(result, dict):
        raise ValueError("expected JSON object")
    return result


def component(kind: str, name: str, version: str) -> dict[str, object]:
    return {
        "type": "library",
        "name": name,
        "version": version,
        "purl": f"pkg:{kind}/{name.replace('@', '%40')}@{version}",
    }


def python_components(data: bytes) -> list[dict[str, object]]:
    pins = {}
    for line in data.decode().splitlines():
        line = line.strip(" \t\r")
        if not line or line.startswith("#"):
            continue
        name, _, version = line.partition("==")
        require(
            re.fullmatch(r"[a-zA-Z0-9](?:[a-zA-Z0-9_.-]*[a-zA-Z0-9])?", name)
            is not None
        )
        name = re.sub(r"[-_.]+", "-", name.lower())
        require(
            name not in pins
            and re.fullmatch(r"[0-9]+(?:\.[0-9]+)*", version) is not None
        )
        pins[name] = component("pypi", name, version)
    require(bool(pins))
    return list(pins.values())


def web_components(data: bytes) -> list[dict[str, object]]:
    # npm gives a shrinkwrap precedence over the inventoried lock.
    try:
        WEB.with_name("npm-shrinkwrap.json").lstat()
    except FileNotFoundError:
        pass
    else:
        raise ValueError("alternate lock")
    manifest = parse(read(WEB.with_name("package.json")))
    lock = parse(data)
    require(lock["lockfileVersion"] == 3)
    packages = lock["packages"]
    require(isinstance(packages, dict))
    root = packages.pop("")
    for field in ("name", "version"):
        require(isinstance(manifest[field], str) and bool(manifest[field]))
        require(manifest[field] == root[field] == lock[field])
    for group in GROUPS:
        require(manifest.get(group, {}) == root.get(group, {}))
    result = []
    for path, entry in packages.items():
        prefix, separator, name = path.partition("node_modules/")
        require(
            not prefix
            and bool(separator)
            and re.fullmatch(r"(?:@[a-z0-9][a-z0-9._-]*/)?[a-z0-9][a-z0-9._-]*", name)
            is not None
        )
        require(entry.get("name", name) == name and "link" not in entry)
        version = entry["version"]
        require(
            re.fullmatch(r"(?:0|[1-9][0-9]*)(?:\.(?:0|[1-9][0-9]*)){2}", version)
            is not None
        )
        tarball = f"{name.split('/')[-1]}-{version}.tgz"
        require(entry["resolved"] == f"https://registry.npmjs.org/{name}/-/{tarball}")
        digest = base64.b64decode(entry["integrity"][7:], validate=True)
        require(
            len(digest) == 64
            and entry["integrity"] == "sha512-" + base64.b64encode(digest).decode()
        )
        item = component("npm", name, version)
        item["hashes"] = [{"alg": "SHA-512", "content": digest.hex()}]
        result.append(item)
    for parent in [root, *packages.values()]:
        seen: set[str] = set()
        for group in GROUPS:
            for name, version in parent.get(group, {}).items():
                require(
                    name not in seen
                    and packages[f"node_modules/{name}"]["version"] == version
                )
                seen.add(name)
        if parent is root:
            require(bool(seen))
    return result


def main() -> int:
    try:
        python, web = read(PYTHON), read(WEB)
        items = python_components(python) + web_components(web)
    except (
        ValueError,
        TypeError,
        KeyError,
        AttributeError,
        OSError,
        RuntimeError,
    ):
        print("Inventory failed. Check lockfiles and Web manifest.", file=sys.stderr)
        return 1
    properties = [
        {
            "name": f"maple:sha256:{path.as_posix()}",
            "value": hashlib.sha256(data).hexdigest(),
        }
        for path, data in ((PYTHON, python), (WEB, web))
    ]
    print(
        json.dumps(
            {
                "bomFormat": "CycloneDX",
                "specVersion": "1.5",
                "version": 1,
                "metadata": {"properties": properties},
                "components": sorted(items, key=lambda item: str(item["purl"])),
            },
            sort_keys=True,
        )
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())

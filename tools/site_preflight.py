"""Offline, advisory site qualification for one three-host exercise."""

from __future__ import annotations

import hashlib
import json
import os
import platform
import re
import stat
import subprocess
import sys
import time
from importlib.metadata import PackageNotFoundError, version
from itertools import product
from pathlib import Path
from uuid import UUID

_USAGE = """python -m tools.site_preflight collect EXERCISE WHEEL SHA256 ROLE
python -m tools.site_preflight check EXERCISE WHEEL SHA256 REPORT REPORT REPORT
Use a fresh 32-character lowercase hex exercise ID and a pinned wheel.
Roles are observer (Mac), primary and standby (Linux). See docs/site-preflight.md."""
_SYSTEMS = {"observer": "Darwin", "primary": "Linux", "standby": "Linux"}
_ARCHES = {"Darwin": ("arm64", "x86_64"), "Linux": ("aarch64", "x86_64")}
_MAX_AGE = 900
_POSTGRES_MAJORS = ("17", "18")
_POSTGRES_PATHS = (
    "/usr/lib/postgresql/{major}/bin",
    "/usr/pgsql-{major}/bin",
)


def _require(condition: bool) -> None:
    if not condition:
        raise ValueError("preflight rejected")


def _read(path: str, limit: int) -> bytes:
    with open(
        path,
        "rb",
        opener=lambda p, f: os.open(p, f | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_NOCTTY),
    ) as stream:
        info = os.fstat(stream.fileno())
        _require(stat.S_ISREG(info.st_mode) and 0 < info.st_size <= limit)
        data = stream.read(limit + 1)
        _require(len(data) == info.st_size)
        return data


def _probe(*args: str) -> str:
    return (
        subprocess.run(
            args,
            check=True,
            timeout=5,
            env={"LC_ALL": "C"},
            stdin=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
        )
        .stdout.decode()
        .strip()
    )


def _postgres() -> str:
    for major, pattern in product(_POSTGRES_MAJORS, _POSTGRES_PATHS):
        directory = pattern.format(major=major)
        versions = set()
        for name in ("postgres", "pg_ctl", "pg_basebackup", "psql"):
            try:
                output = _probe(f"{directory}/{name}", "--version")
            except FileNotFoundError:
                break
            match = re.fullmatch(
                rf"{name} \(PostgreSQL\) ({major}\.[0-9]+)(?: \([^\n]*\))?", output
            )
            if not match:
                raise ValueError("wrong tool version")
            versions.add(match[1])
        else:
            _require(len(versions) == 1)
            return versions.pop()
    raise ValueError("missing PostgreSQL tools")


def _linux_id() -> str:
    return _read("/etc/machine-id", 64).decode("ascii").strip()


def _identifier(system: str) -> str:
    if system == "Linux":
        raw = _linux_id()
        _require(bool(re.fullmatch("[0-9a-f]{32}", raw)))
    else:
        output = _probe("/usr/sbin/ioreg", "-rd1", "-c", "IOPlatformExpertDevice")
        (raw,) = re.findall(r'"IOPlatformUUID"\s*=\s*"([0-9a-fA-F-]{36})"', output)
    identity = UUID(raw)
    _require(identity.int != 0)
    return identity.hex


def _python() -> str:
    return f"{sys.version_info.major}.{sys.version_info.minor}"


def _collect(role: str, pins: dict[str, str]) -> dict[str, object]:
    system = platform.system()
    _require(_SYSTEMS.get(role) == system)
    host = hashlib.sha256((pins["exercise"] + _identifier(system)).encode()).hexdigest()
    return dict(
        pins,
        role=role,
        system=system,
        host=host,
        arch=platform.machine(),
        python=_python(),
        postgres=_postgres() if system == "Linux" else "",
        collected=int(time.time()),
    )


def _unique(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result = dict(pairs)
    _require(len(result) == len(pairs))
    return result


def _validate(reports: list[object], pins: dict[str, str]) -> None:
    now = int(time.time())
    hosts = set()
    roles = set()
    servers = set()
    for report in reports:
        if not isinstance(report, dict):
            raise ValueError("expected object")
        _require(
            report.keys()
            == pins.keys()
            | {"role", "host", "system", "arch", "python", "postgres", "collected"}
        )
        _require(all(report[k] == v for k, v in pins.items()))
        _require(all(isinstance(v, str) for k, v in report.items() if k != "collected"))
        role = report["role"]
        system = report["system"]
        _require(_SYSTEMS.get(role) == system)
        _require(report["arch"] in _ARCHES[system])
        _require(bool(re.fullmatch(r"3\.(1[1-9]|[2-9][0-9])", report["python"])))
        _require(bool(re.fullmatch("[a-f0-9]{64}", report["host"])))
        stamp = report["collected"]
        _require(type(stamp) is int and 0 <= now - stamp <= _MAX_AGE)
        if system == "Linux":
            major, _, minor = report["postgres"].partition(".")
            _require(major in _POSTGRES_MAJORS and bool(re.fullmatch("[0-9]+", minor)))
            servers.add((report["arch"], report["postgres"]))
        else:
            _require(report["postgres"] == "")
        hosts.add(report["host"])
        roles.add(role)
    _require(len(hosts) == len(roles) == len(reports) and len(servers) <= 1)


def main(argv: list[str] | None = None) -> int:
    """Return 0 on success, 1 on rejection and 2 on malformed invocation."""
    args = sys.argv[1:] if argv is None else argv
    if args in (["--help"], ["-h"], ["collect", "--help"], ["check", "--help"]):
        print(_USAGE)
        return 0
    if (
        not args
        or len(args) != {"collect": 5, "check": 7}.get(args[0])
        or any(a.startswith("-") for a in args)
    ):
        print(_USAGE, file=sys.stderr)
        return 2
    command, exercise, wheel, digest, *inputs = args
    try:
        _require(os.name == "posix" and platform.system() in _ARCHES)
        _require(bool(re.fullmatch("[a-f0-9]{32}", exercise)))
        release = version("maple-oss")
        _require(
            bool(
                re.fullmatch(
                    r"[0-9]+\.[0-9]+\.[0-9]+(?:\.dev0\+g[0-9a-f]{7,40})?", release
                )
            )
        )
        _require(Path(wheel).name == f"maple_oss-{release}-py3-none-any.whl")
        _require(hashlib.sha256(_read(wheel, 64 * 1024 * 1024)).hexdigest() == digest)
        pins = {"exercise": exercise, "sha256": digest, "version": release}
        if command == "collect":
            result = _collect(inputs[0], pins)
            _validate([result], pins)
        else:
            reports = [
                json.loads(_read(path, 4096).decode(), object_pairs_hook=_unique)
                for path in inputs
            ]
            _validate(reports, pins)
            result = dict(pins, status="preflight_passed")
    except (
        OSError,
        ValueError,
        RecursionError,
        PackageNotFoundError,
        subprocess.SubprocessError,
    ):
        print(
            "Preflight rejected. Check wheel, host requirements and report freshness.",
            file=sys.stderr,
        )
        return 1
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

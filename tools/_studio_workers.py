"""Lazy pinned SSH channels for dedicated non-production worker accounts."""

from __future__ import annotations

import hashlib
import ipaddress
import json
import re
import shlex
import subprocess
from contextlib import ExitStack, contextmanager
from dataclasses import dataclass
from pathlib import Path
from threading import Lock
from typing import Callable, Iterator

from maple._http_contract import decode_object
from tools._studio_channel import SCRIPT, Channel
from tools._studio_control_store import _private
from tools._studio_placement import _name


def _commands(directory: Path, hosts: list[str]) -> tuple[dict[str, list[str]], str]:
    # OpenSSH expands tokens in path options. Restrict the complete spelling.
    if (
        not directory.is_absolute()
        or not re.fullmatch(r"/[a-zA-Z0-9._/-]+", str(directory))
        or ".." in directory.parts
    ):
        raise ValueError("Expected absolute private worker directory")
    _private(directory, directory=True)
    identity, pins, roster = (
        directory / n for n in ("identity", "known_hosts", "hosts.json")
    )
    for path in (identity, pins, roster):
        _private(path)
        if not 0 < path.stat().st_size <= 16384:
            raise ValueError("Invalid worker file size")
    entries = decode_object(roster.read_bytes(), max_depth=2)
    if not 1 <= len(entries) <= 16 or sorted(entries) != sorted(hosts):
        raise ValueError("Worker map must match configured hosts")
    aliases = []
    keys = {}
    for line in pins.read_text(encoding="ascii").splitlines():
        fields = line.split()
        if len(fields) < 3 or fields[1] != "ssh-ed25519":
            raise ValueError("Expected pinned Ed25519 keys")
        aliases.append(fields[0])
        keys[fields[0]] = fields[2]
    if sorted(aliases) != sorted(entries) or len(set(keys.values())) != len(entries):
        raise ValueError("Expected one exact host pin per worker")
    commands = {}
    for host, row in entries.items():
        _name(host)
        if not isinstance(row, dict) or row.keys() != {"address", "user", "port"}:
            raise ValueError("Invalid worker")
        user, port, address = row["user"], row["port"], row["address"]
        if (
            type(user) is not str
            or not re.fullmatch("[a-z_][a-z0-9_-]{0,30}", user)
            or user == "root"
            or type(port) is not int
            or not 1 <= port <= 65535
            or type(address) is not str
            or str(ipaddress.IPv4Address(address)) != address
        ):
            raise ValueError("Invalid worker address")
        options = [
            "BatchMode=yes",
            "IdentitiesOnly=yes",
            "IdentityAgent=none",
            "ForwardAgent=no",
            "ClearAllForwardings=yes",
            "StrictHostKeyChecking=yes",
            "UpdateHostKeys=no",
            "GlobalKnownHostsFile=/dev/null",
            "ConnectTimeout=2",
            "HostKeyAlgorithms=ssh-ed25519",
            "PreferredAuthentications=publickey",
            f"UserKnownHostsFile={pins}",
            f"HostKeyAlias={host}",
        ]
        commands[host] = [
            "/usr/bin/ssh",
            "-T",
            "-F",
            "/dev/null",
            "-i",
            str(identity),
            "-p",
            str(port),
            *["-o" + s for s in options],
            user + "@" + address,
            shlex.join(["python3", "-I", "-B", "-S", "-u", "-c", SCRIPT]),
        ]
    canonical = json.dumps(
        [entries, keys], sort_keys=True, separators=(",", ":")
    ).encode()
    return commands, "ssh-" + hashlib.sha256(canonical).hexdigest()


def _close(process: subprocess.Popen[bytes]) -> None:
    if process.stdin:
        process.stdin.close()
    try:
        process.wait(timeout=2)
    except subprocess.TimeoutExpired:
        process.kill()
        process.wait(timeout=2)
    finally:
        if process.stdout:
            process.stdout.close()


@dataclass(frozen=True)
class Bound:
    binding: str
    execute: Callable[[str, str, int], bool]

    def __call__(self, host: str, skill: str, value: int) -> bool:
        return self.execute(host, skill, value)


@contextmanager
def workers(directory: Path, hosts: list[str]) -> Iterator[Bound]:
    """Validate the operator roster first. Open a pipe only after lease admission."""
    commands, binding = _commands(directory, hosts)
    channels: dict[str, Channel] = {}
    lock = Lock()
    with ExitStack() as stack:

        def execute(host: str, skill: str, value: int) -> bool:
            if host not in commands:
                return False
            with lock:
                if host not in channels:
                    process = subprocess.Popen(
                        commands[host],
                        stdin=subprocess.PIPE,
                        stdout=subprocess.PIPE,
                        stderr=subprocess.DEVNULL,
                        env={"PATH": "/usr/bin:/bin"},
                    )
                    stack.callback(_close, process)
                    if process.stdin is None or process.stdout is None:
                        raise RuntimeError("Missing worker pipe")
                    channels[host] = Channel(host, process.stdout, process.stdin)
            return channels[host](host, skill, value)

        yield Bound(binding, execute)

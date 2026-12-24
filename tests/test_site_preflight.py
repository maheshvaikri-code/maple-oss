"""Offline report collection and rejection tests."""

from __future__ import annotations

import hashlib
import json
import os
import platform
import time
from pathlib import Path, PurePosixPath

import pytest

from tools import site_preflight as site


@pytest.fixture
def kit(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> list[str]:
    if os.name != "posix":
        pytest.skip("requires POSIX file descriptors")
    wheel = tmp_path / "maple_oss-2.2.0-py3-none-any.whl"
    wheel.write_bytes(b"pinned bytes")
    monkeypatch.setattr(site, "version", lambda _: "2.2.0")
    monkeypatch.setattr(site, "_python", lambda: "3.11")
    monkeypatch.setattr(time, "time", lambda: 1800000000)
    return ["a" * 32, str(wheel), hashlib.sha256(wheel.read_bytes()).hexdigest()]


@pytest.mark.parametrize(
    "args", [[], ["check"], ["collect", "secret", "--help"], ["--help", "check"]]
)
def test_usage_rejects_mixed_help(
    args: list[str], capsys: pytest.CaptureFixture[str]
) -> None:
    assert site.main(args) == 2
    captured = capsys.readouterr()
    assert not captured.out and "secret" not in captured.err


@pytest.fixture
def trio(
    kit: list[str],
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> list[str]:
    reports = []
    for index, role in enumerate(("observer", "primary", "standby")):
        identifier = str(index + 1) * 32
        monkeypatch.setattr(platform, "system", lambda: "Linux" if index else "Darwin")
        monkeypatch.setattr(platform, "machine", lambda: "x86_64" if index else "arm64")
        monkeypatch.setattr(site, "_linux_id", lambda: identifier)

        def probe(*args: str) -> str:
            if index == 0:
                return '"IOPlatformUUID" = "11111111-1111-1111-1111-111111111111"'
            return f"{Path(args[0]).name} (PostgreSQL) 17.4 (Debian)"

        monkeypatch.setattr(site, "_probe", probe)
        assert site.main(["collect", *kit, role]) == 0
        data = capsys.readouterr().out
        assert (
            identifier not in data
            and "11111111-" not in data
            and str(tmp_path) not in data
        )
        report = tmp_path / role
        report.write_text(data)
        reports.append(str(report))
    return ["check", *kit, *reports]


@pytest.mark.parametrize(
    "directory", ["/usr/lib/postgresql/18/bin", "/usr/pgsql-18/bin"]
)
@pytest.mark.parametrize("psql", ["18.4", "18.5", "17.4"])
def test_postgres_18_tools(
    directory: str, psql: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    observed = []

    def probe(path: str, flag: str) -> str:
        assert flag == "--version"
        # The remote tool paths are Linux paths, even on Windows runners.
        if str(PurePosixPath(path).parent) != directory:
            raise FileNotFoundError
        observed.append(path)
        name = PurePosixPath(path).name
        version = psql if name == "psql" else "18.4"
        return f"{name} (PostgreSQL) {version}"

    monkeypatch.setattr(site, "_probe", probe)
    if psql == "18.4":
        assert site._postgres() == "18.4"
    else:
        reason = "wrong tool version" if psql == "17.4" else "preflight rejected"
        with pytest.raises(ValueError, match=reason):
            site._postgres()
    assert observed == [
        f"{directory}/{name}"
        for name in ("postgres", "pg_ctl", "pg_basebackup", "psql")
    ]


def test_prefer_existing_17(monkeypatch: pytest.MonkeyPatch) -> None:
    def probe(path: str, flag: str) -> str:
        major = "17" if "17" in path else "18"
        return f"{Path(path).name} (PostgreSQL) {major}.4"

    monkeypatch.setattr(site, "_probe", probe)
    assert site._postgres() == "17.4"


def test_matching_postgres_18_reports(trio: list[str]) -> None:
    for filename in trio[-2:]:
        path = Path(filename)
        report = json.loads(path.read_text())
        report["postgres"] = "18.4"
        path.write_text(json.dumps(report))
    assert site.main(trio) == 0
    report["postgres"] = "18.5"
    path.write_text(json.dumps(report))
    assert site.main(trio) == 1


def test_check(trio: list[str], monkeypatch: pytest.MonkeyPatch) -> None:
    assert site.main(trio) == 0
    assert site.main(trio[:-1]) != 0
    assert site.main(trio + trio[-1:]) != 0
    assert site.main(trio[:-1] + trio[-2:-1]) != 0
    assert site.main(["check", "b" * 32, *trio[2:]]) != 0
    assert site.main([*trio[:3], "c" * 64, *trio[4:]]) != 0
    monkeypatch.setattr(site, "version", lambda _: "2.3.0")
    assert site.main(trio) != 0


@pytest.mark.parametrize(
    ("key", "bad"),
    [
        ("role", "observer"),
        ("arch", "aarch64"),
        ("system", "Darwin"),
        ("python", "3.10"),
        ("postgres", "16.2"),
        ("postgres", "17.5"),
        ("postgres", "18.4"),
        ("version", "2.1.0"),
        ("sha256", "b" * 64),
        ("exercise", "b" * 32),
        ("collected", 1800000001),
        ("collected", 1799999099),
        ("collected", 1800000000.0),
        ("collected", True),
        ("host", None),
        ("extra", []),
    ],
)
def test_invalid_report(trio: list[str], key: str, bad: object) -> None:
    path = Path(trio[-1])
    report = json.loads(path.read_text())
    report[key] = bad
    path.write_text(json.dumps(report))
    assert site.main(trio) == 1


def test_duplicate_host(trio: list[str]) -> None:
    path = Path(trio[-1])
    report = json.loads(path.read_text())
    report["host"] = json.loads(Path(trio[-2]).read_text())["host"]
    path.write_text(json.dumps(report))
    assert site.main(trio) == 1


def test_file_limits(trio: list[str], tmp_path: Path) -> None:
    path = Path(trio[-1])
    link = tmp_path / "link"
    link.symlink_to(path)
    assert site.main([*trio[:-1], str(link)]) == 1
    pipe = tmp_path / "pipe"
    os.mkfifo(pipe)
    assert site.main([*trio[:-1], str(pipe)]) == 1
    data = path.read_bytes()
    for payload in [
        b'{"role":"standby",' + data[1:],
        b" " * 4096 + data,
        b"\xff",
        b"[" * 1500,
        b"{}",
        b"null",
    ]:
        path.write_bytes(payload)
        assert site.main(trio) == 1


@pytest.mark.parametrize(
    "output", ["postgres (PostgreSQL) 16.0", "Usage: postgres 17.1", ""]
)
def test_bad_linux_tools(
    kit: list[str], monkeypatch: pytest.MonkeyPatch, output: str
) -> None:
    monkeypatch.setattr(platform, "system", lambda: "Linux")
    monkeypatch.setattr(site, "_linux_id", lambda: "1" * 32)
    monkeypatch.setattr(site, "_probe", lambda *args: output)
    assert site.main(["collect", *kit, "primary"]) == 1


def test_probe_and_machine_failures(
    kit: list[str], monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    def missing(*args: str) -> str:
        raise FileNotFoundError("sensitive path")

    monkeypatch.setattr(site, "_probe", missing)
    monkeypatch.setattr(platform, "system", lambda: "Linux")
    monkeypatch.setattr(site, "_linux_id", lambda: "1" * 32)
    assert site.main(["collect", *kit, "primary"]) == 1
    assert site.main(["collect", *kit, "observer"]) == 1
    monkeypatch.setattr(platform, "system", lambda: "Darwin")
    monkeypatch.setattr(site, "_probe", lambda *args: "sensitive path")
    assert site.main(["collect", *kit, "observer"]) == 1
    captured = capsys.readouterr()
    assert not captured.out and "sensitive path" not in captured.err


def test_expired_set_and_tampered_wheel(
    trio: list[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(time, "time", lambda: 1800000900)
    assert site.main(trio) == 0
    monkeypatch.setattr(time, "time", lambda: 1800000901)
    assert site.main(trio) == 1
    monkeypatch.setattr(time, "time", lambda: 1800000000)
    Path(trio[2]).write_bytes(b"other build")
    assert site.main(trio) == 1


def test_local_development_kit(kit: list[str], monkeypatch: pytest.MonkeyPatch) -> None:
    release = "2.3.0.dev0+g03aad7f"
    wheel = Path(kit[1])
    development = wheel.with_name(f"maple_oss-{release}-py3-none-any.whl")
    development.write_bytes(wheel.read_bytes())
    monkeypatch.setattr(site, "version", lambda _: release)
    monkeypatch.setattr(platform, "system", lambda: "Darwin")
    monkeypatch.setattr(platform, "machine", lambda: "arm64")
    monkeypatch.setattr(
        site,
        "_probe",
        lambda *args: '"IOPlatformUUID" = "11111111-1111-1111-1111-111111111111"',
    )
    assert site.main(["collect", kit[0], str(development), kit[2], "observer"]) == 0


def test_unsupported_host_rejected_before_file_access(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(platform, "system", lambda: "Windows")
    monkeypatch.setattr(site, "_read", lambda *_: pytest.fail("file opened"))
    monkeypatch.setattr(site, "version", lambda _: "2.2.0")
    args = ["a" * 32, "maple_oss-2.2.0-py3-none-any.whl", "0" * 64]
    assert site.main(["collect", *args, "observer"]) == 1
    assert site.main(["check", *args, "one", "two", "three"]) == 1
    assert not capsys.readouterr().out

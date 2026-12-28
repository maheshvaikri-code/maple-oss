# MAPLE creator: Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)

"""Exercise the supervisor with synthetic child processes."""

from __future__ import annotations

import os
import signal
import subprocess
import sys
from pathlib import Path

import pytest

from tools import connect_qualification as trial


def test_real_qualification() -> None:
    result = subprocess.run(
        [sys.executable, "-I", "-B", trial.__file__],
        capture_output=True,
        timeout=60,
    )
    if os.name == "posix":
        assert result.returncode == 0
        assert result.stdout == b'{"checks":9,"connectors":3,"passed":true}\n'
        assert not result.stderr
    else:
        assert result.returncode == 1
        assert not result.stdout
        assert result.stderr.splitlines() == [b"Connect qualification failed"]


def test_refuse_arguments_and_unsupported_platforms(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(trial, "_run", lambda name: pytest.fail("unexpected launch"))
    monkeypatch.setattr(sys, "argv", ["trial", "sensitive"])
    assert trial.main() == 1
    monkeypatch.setattr(sys, "argv", ["trial"])
    with monkeypatch.context() as patch:
        patch.setattr(os, "name", "other")
        assert trial.main() == 1
    output = capsys.readouterr()
    assert output.out == ""
    assert output.err == "Connect qualification failed\n" * 2


@pytest.fixture
def probe(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    if os.name != "posix":
        pytest.skip("POSIX subprocess exercise")
    script = tmp_path / "probe.py"
    monkeypatch.setattr(sys, "argv", ["trial"])
    monkeypatch.setattr(trial, "_PROBE", script)
    return script


def test_missing_child_is_redacted(
    probe: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert not probe.exists()
    assert trial.main() == 1
    output = capsys.readouterr()
    assert output.out == ""
    assert output.err == "Connect qualification failed\n"


def test_fresh_private_workers(
    probe: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    log = probe.with_suffix(".log")
    monkeypatch.setenv("CONNECT_TEST_MARKER", "sensitive")
    with probe.open("w") as script:
        os.set_inheritable(script.fileno(), True)
        script.write(f"""
import os, pathlib, stat, sys
assert sys.flags.isolated and sys.dont_write_bytecode
assert 'CONNECT_TEST_MARKER' not in os.environ
assert not sys.stdin.read()
try:
    os.fstat({script.fileno()})
except OSError:
    pass
else:
    raise AssertionError
assert os.getpid() == os.getpgrp() == os.getsid(0)
cwd = pathlib.Path.cwd()
assert not list(cwd.iterdir())
assert stat.S_IMODE(cwd.stat().st_mode) == 0o700
(cwd / 'marker').touch()
with open({str(log)!r}, 'a') as log:
    print(sys.argv[1], cwd, file=log)
print(sys.argv[1], "OK")
""")
        script.flush()
        assert trial.main() == 0
    output = capsys.readouterr()
    assert output.out == '{"checks":9,"connectors":3,"passed":true}\n'
    assert output.err == ""
    names, dirs = zip(*(line.split(" ", 1) for line in log.read_text().splitlines()))
    assert names == ("catalog.lookup", "records.lookup", "inventory.lookup")
    assert len(set(dirs)) == 3
    assert all(not Path(path).exists() for path in dirs)


@pytest.mark.parametrize(
    "code",
    [
        "pass",
        "print('records.lookup OK')",
        "print('catalog.lookup OK', end='')",
        "print('catalog.lookup OK'); raise SystemExit(1)",
        "print('catalog.lookup OK'); print('sensitive',file=sys.stderr)",
        "print('catalog.lookup OK'); print('sensitive')",
        "sys.stdout.buffer.write(b'\\xff' * 1000000)",
        "sys.stderr.buffer.write(b'X' * 1000000)",
        "print(sys.argv[1], 'OK'); sys.exit(int(sys.argv[1]=='inventory.lookup'))",
    ],
)
def test_reject_incomplete_or_unexpected_evidence(
    probe: Path, code: str, capsys: pytest.CaptureFixture[str]
) -> None:
    probe.write_text("import sys\n" + code)
    assert trial.main() == 1
    output = capsys.readouterr()
    assert output.out == ""
    assert output.err == "Connect qualification failed\n"


@pytest.mark.parametrize("close_pipes", [True, False])
def test_timeout_stops_and_reaps_worker(
    probe: Path, monkeypatch: pytest.MonkeyPatch, close_pipes: bool
) -> None:
    probe.write_text(
        "import os, time\n"
        "print('catalog.lookup OK',flush=True)\n"
        + ("os.close(1)\nos.close(2)\n" if close_pipes else "")
        + "time.sleep(30)"
    )
    groups = []
    killpg = os.killpg

    def stop(group: int, sig: int) -> None:
        groups.append((group, sig))
        killpg(group, sig)

    monkeypatch.setattr(os, "killpg", stop)
    monkeypatch.setattr(trial, "_TIMEOUT_SECONDS", 0.5)
    assert trial.main() == 1
    ((pid, sig),) = groups
    assert sig == signal.SIGKILL
    with pytest.raises(ChildProcessError):
        os.waitpid(pid, os.WNOHANG)


@pytest.mark.skipif(os.name != "posix", reason="POSIX source qualification")
def test_source_receipt_ignores_stdout_encoding() -> None:
    result = subprocess.run(
        [sys.executable, "-m", "tools.connect_qualification"],
        cwd=Path(trial.__file__).resolve().parents[1],
        env={**os.environ, "PYTHONIOENCODING": "utf-16"},
        capture_output=True,
        timeout=60,
    )
    assert result.returncode == 0
    assert result.stdout == b'{"checks":9,"connectors":3,"passed":true}\n'
    assert not result.stderr

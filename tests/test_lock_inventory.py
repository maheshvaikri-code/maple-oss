"""Offline lock inventory command tests."""

from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "tools/lock_inventory.py"
PYTHON = Path("tools/durable-ci.lock")
WEB = Path("apps/maple-web/package-lock.json")
MANIFEST = WEB.with_name("package.json")


def run_inventory(root: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-I", str(SCRIPT)],
        cwd=root,
        capture_output=True,
        text=True,
        timeout=10,
    )


@pytest.mark.parametrize(
    "path,old,new",
    [
        (PYTHON, "pytest==", "pytest>="),
        (PYTHON, "pytest==", "# note\rprivate-marker>=1\npytest=="),
        (PYTHON, "pytest==", "PyTest==1\npytest=="),
        (PYTHON, "pytest==", "pytest==* # "),
        (PYTHON, "pytest==", "private-marker\npytest=="),
        (WEB, '"packages":', '"packages": {}, "packages":'),
        (WEB, '"lockfileVersion": 3', '"lockfileVersion": 2'),
        (WEB, '"node_modules/playwright-core"', '"node_modules/missing"'),
        (WEB, "registry.npmjs.org/", "registry.npmjs.org@private-marker/"),
        (WEB, "sha512-", "sha512-AA=="),
        (WEB, '"integrity":', '"missing":'),
        (WEB, '"devDependencies":', '"dependencies":'),
        (MANIFEST, '"playwright":', '"other":'),
        (MANIFEST, '"devDependencies":', '"devDependencies":null,"other":'),
    ],
)
def test_invalid_lock_is_redacted(
    tmp_path: Path, path: Path, old: str, new: str
) -> None:
    for source in (PYTHON, WEB, MANIFEST):
        target = tmp_path / source
        target.parent.mkdir(parents=True, exist_ok=True)
        data = source.read_text()
        if source == path:
            assert old in data
            data = data.replace(old, new, 1)
        target.write_text(data)
    result = run_inventory(tmp_path)
    assert result.returncode == 1 and not result.stdout
    assert "private-marker" not in result.stderr and "Traceback" not in result.stderr


def test_missing_locks_fail(tmp_path: Path) -> None:
    result = run_inventory(tmp_path)
    assert result.returncode and not result.stdout


def test_repository_inventory_is_complete_and_repeatable() -> None:
    result = run_inventory(Path.cwd())
    result.check_returncode()
    assert run_inventory(Path.cwd()).stdout == result.stdout
    bom = json.loads(result.stdout)
    assert (bom["bomFormat"], bom["specVersion"]) == ("CycloneDX", "1.5")
    assert {p["name"]: p["value"] for p in bom["metadata"]["properties"]} == {
        f"maple:sha256:{path.as_posix()}": hashlib.sha256(path.read_bytes()).hexdigest()
        for path in (PYTHON, WEB)
    }
    expected = {
        "pkg:pypi/" + line.replace("==", "@")
        for line in PYTHON.read_text().splitlines()
        if "==" in line and not line.startswith("#")
    }
    expected.update(
        f"pkg:npm/{key.split('/')[-1]}@{value['version']}"
        for key, value in json.loads(WEB.read_text())["packages"].items()
        if key
    )
    assert sorted(c["purl"] for c in bom["components"]) == sorted(expected)


@pytest.mark.parametrize(
    "dangling", [False, True] if sys.platform != "win32" else [False]
)
def test_alternate_lock_blocks_inventory_and_audit(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, dangling: bool
) -> None:
    from unittest.mock import patch

    from tools import check_web_audit

    for source in (PYTHON, WEB, MANIFEST):
        path = tmp_path / source
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(source.read_bytes())
    shadow = (tmp_path / WEB).with_name("npm-shrinkwrap.json")
    if dangling:
        shadow.symlink_to("absent")
    else:
        shadow.write_bytes(WEB.read_bytes())
    result = run_inventory(tmp_path)
    assert result.returncode == 1 and not result.stdout
    monkeypatch.setattr(check_web_audit, "ROOT", tmp_path)
    with patch("subprocess.run") as npm:
        assert check_web_audit.main() == 1
        npm.assert_not_called()

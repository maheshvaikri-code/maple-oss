"""Python audit and static analysis evidence must match the candidate."""

import json
from pathlib import Path

import pytest

from tools.check_python_reports import main


@pytest.mark.parametrize("tool", ["audit", "bandit"])
def test_incomplete_reports(
    tool: str,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.chdir(tmp_path)
    args = [tool] if tool == "audit" else [tool, "0"]
    report = Path(tool + "-report.json")
    assert main(args) == 1
    for data in ("", "{}", "private", '{"errors":[],"errors":[]}'):
        report.write_text(data)
        assert main(args) == 1
    assert "private" not in capsys.readouterr().err


def test_exact_packages(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(tmp_path)
    Path("third-party.txt").write_text("Example_One==1.0\n")
    dep = {"name": "example-one", "version": "1.0", "vulns": []}
    for deps in (
        [dep],
        [],
        [dep, dep],
        [dict(dep, version="1.1")],
        [dict(dep, vulns=["private"])],
        [dict(dep, skip_reason="private")],
    ):
        Path("audit-report.json").write_text(json.dumps({"dependencies": deps}))
        assert main(["audit"]) == int(deps != [dep])


def test_bandit_coverage(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(tmp_path)
    Path("maple").mkdir()
    file = "maple/x.py"
    Path(file).touch()
    totals = {
        f"SEVERITY.{s}": int(s == "LOW") for s in ("LOW", "MEDIUM", "HIGH", "UNDEFINED")
    }
    valid = {
        "metrics": {"_totals": totals, file: totals.copy()},
        "results": [{"filename": file, "issue_severity": "LOW"}],
        "errors": [],
    }
    report = Path("bandit-report.json")
    report.write_text(json.dumps(valid))
    assert main(["bandit", "1"]) == 0
    for status in ("0", "2"):
        assert main(["bandit", status]) == 1
    for change in (
        {"errors": ["private"]},
        {"results": [{"filename": file, "issue_severity": "HIGH"}]},
        {"metrics": {"_totals": totals}},
    ):
        report.write_text(json.dumps({**valid, **change}))
        assert main(["bandit", "1"]) == 1


@pytest.mark.parametrize("key", ["_totals", "maple/x.py"])
@pytest.mark.parametrize("invalid", [False, 0.0, -1, 1, None])
def test_reject_inconsistent_counts(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, key: str, invalid: object
) -> None:
    monkeypatch.chdir(tmp_path)
    Path("maple").mkdir()
    Path("maple/x.py").touch()
    totals = {f"SEVERITY.{s}": 0 for s in ("LOW", "MEDIUM", "HIGH", "UNDEFINED")}
    metrics: dict[str, object] = {"_totals": totals, "maple/x.py": totals}
    metrics[key] = None if invalid is None else {**totals, "SEVERITY.HIGH": invalid}
    Path("bandit-report.json").write_text(
        json.dumps({"metrics": metrics, "results": [], "errors": []})
    )
    assert main(["bandit", "0"]) == 1

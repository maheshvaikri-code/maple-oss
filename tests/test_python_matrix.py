"""Preserve the supported hosted test lanes."""

from pathlib import Path

import yaml


def test_hosted_python_matrix() -> None:
    workflow = Path(__file__).parents[1] / ".github" / "workflows" / "ci.yml"
    jobs = yaml.safe_load(workflow.read_text(encoding="utf-8"))["jobs"]
    matrix = jobs["test"]["strategy"]["matrix"]
    runs = {
        (os, version)
        for os in matrix["os"]
        for version in matrix["python-version"]
        if {"os": os, "python-version": version} not in matrix["exclude"]
    }
    assert runs == {
        ("ubuntu-latest", "3.10"),
        ("ubuntu-latest", "3.11"),
        ("ubuntu-latest", "3.12"),
        ("macos-latest", "3.12"),
        ("windows-latest", "3.12"),
    }

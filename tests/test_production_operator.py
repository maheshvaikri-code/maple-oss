"""Smoke the operator commands with a disposable private authority."""

import json
import os
from pathlib import Path
from typing import Any
from unittest.mock import patch

import pytest

from maple.durable import Database
from tests import test_studio_shared
from tests.studio_graph_runtime_lab import _invoice
from tools.production import main

pytestmark = pytest.mark.skipif(os.name != "posix", reason="POSIX private manifests")
cluster = test_studio_shared.cluster


def test_operator(cluster: Database, tmp_path: Path, capsys: Any) -> None:
    doc = _invoice().document
    doc["policy"]["tenant"] = "studio"
    path = tmp_path / "manifest"
    path.touch(mode=0o600)
    path.write_text(
        json.dumps(
            dict(
                schema=1,
                tenant="example",
                workspace="procurement",
                deployments=[dict(document=doc, version="r1", implementation="sample")],
            )
        )
    )
    args = ["--manifest", str(path)]
    with patch.object(Database, "from_env", side_effect=AssertionError):
        assert main([*args, "validate"]) == 0
    report = json.loads(capsys.readouterr().out)
    assert report["deployments"][0]["capability"] == "invoice@r1"
    assert "threshold" not in str(report)
    with patch.object(Database, "from_env", return_value=cluster):
        assert main([*args, "install"]) == 0
        assert main([*args, "install"]) == 0
        assert main([*args, "status", "invoice@bad"]) != 0
        assert "UNKNOWN_CAPABILITY" in capsys.readouterr().err
        with pytest.raises(SystemExit):
            main([*args, "approve", "invoice@r1"])

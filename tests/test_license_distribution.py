"""Keep the independently packaged distributions aligned with the repository."""

import hashlib
import json
from pathlib import Path

import maple

ROOT = Path(__file__).resolve().parents[1]


def test_distribution_terms_match() -> None:
    integration = ROOT / "n8n-integration"
    license_text = (ROOT / "LICENSE").read_bytes().replace(b"\r\n", b"\n")
    assert hashlib.sha256(license_text).hexdigest() == (
        "cfc7749b96f63bd31c3c42b5c471bf756814053e847c10f3eb003417bc523d30"
    )
    assert maple.__license__ == "Apache-2.0"
    if integration.is_dir():
        package = json.loads((integration / "package.json").read_text(encoding="utf-8"))
        assert package["license"] == maple.__license__
        for name in ("LICENSE", "NOTICE"):
            assert name in package["files"]
            assert (integration / name).read_bytes() == (ROOT / name).read_bytes()

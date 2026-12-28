"""Offline workflow review proposals. No submission or persistence."""

import hashlib
import json
import re
from typing import Any

from tools._studio_sandbox import sandbox


def prepare_review(
    body: dict[str, Any], tenant: str, workspace: str, policy: int
) -> dict[str, str]:
    text, version = body.get("text"), body.get("version")
    if (
        set(body) != {"op", "text", "version"}
        or body["op"] != "prepare"
        or not isinstance(version, str)
        or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,62}", version)
        or not isinstance(text, str)
        or len(text.encode()) > 65536
        or not sandbox({"op": "graph", "text": text})["valid"]
    ):
        raise ValueError("Invalid review proposal")
    manifest = json.dumps(
        dict(
            format="maple.studio.proposal/1",
            tenant=tenant,
            workspace=workspace,
            policy=str(policy),
            version=version,
            definition=text,
            blockers=[
                "Independent approval required",
                "Trusted runtime bindings required",
            ],
        ),
        sort_keys=True,
        separators=(",", ":"),
    )
    return dict(manifest=manifest, sha256=hashlib.sha256(manifest.encode()).hexdigest())

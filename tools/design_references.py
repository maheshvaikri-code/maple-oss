"""Check or provision the pinned Markdown design references for coding agents."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from urllib.request import urlopen

_LOCK = Path(__file__).resolve().parents[1] / "design/ui-references.json"


def verify(root: Path, *, install: bool = False) -> int:
    entries = json.loads(_LOCK.read_text(encoding="utf-8"))
    for entry in entries:
        relative = Path(entry["path"])
        dest = root / relative
        if (
            relative.suffix != ".md"
            or relative.is_absolute()
            or not dest.resolve().is_relative_to(root.resolve())
        ):
            raise ValueError("Unsafe design path")
        if install and not dest.exists():
            url = "https://raw.githubusercontent.com/{repo}/{revision}/{source}".format(
                **entry
            )
            with urlopen(
                url, timeout=30
            ) as response:  # nosec B310 - fixed HTTPS origin
                data = response.read(1024 * 1024)
            if hashlib.sha256(data).hexdigest() != entry["sha256"]:
                raise ValueError(f"Unexpected download for {relative}")
            dest.parent.mkdir(parents=True, exist_ok=True)
            with dest.open("xb") as out:
                out.write(data)
        if hashlib.sha256(dest.read_bytes()).hexdigest() != entry["sha256"]:
            raise ValueError(f"Unexpected content for {relative}")
    return len(entries)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--install", action="store_true", help="Download missing references only"
    )
    parser.add_argument("--root", type=Path, default=Path.home() / ".codex/skills")
    args = parser.parse_args()
    print(verify(args.root, install=args.install), "design references verified")

"""Keep the translated command blocks and their badge targets usable."""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_quickstart_badges_and_commands() -> None:
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    targets = re.findall(r"\]\((docs/quickstart/[^)]+\.md)\)", readme)
    guides = list((ROOT / "docs/quickstart").glob("*.md"))
    assert len(guides) >= 10
    assert sorted(targets) == sorted(p.relative_to(ROOT).as_posix() for p in guides)

    install = (
        readme.split("## Installation\n", 1)[1]
        .split("```sh\n", 1)[1]
        .split("```", 1)[0]
    )
    windows = install.replace(". .venv/bin/activate", r".venv\Scripts\Activate.ps1")
    for guide in guides:
        text = guide.read_text(encoding="utf-8")
        assert f"```sh\n{install}```" in text, guide
        assert f"```powershell\n{windows}```" in text, guide
        assert "../../README.md#installation" in text

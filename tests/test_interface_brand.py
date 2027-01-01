"""Keep separately packaged, offline MAPLE pages aligned with Studio."""

from __future__ import annotations

import hashlib
import re
from pathlib import Path

import pytest

from maple._report_style import LOGO, THEME

ROOT = Path(__file__).resolve().parents[1]
STUDIO = ROOT / "tools/studio/index.html"
PALETTE = {"#141415", "#f8f7f2", "#ff4a26", "#b42a0d", "#ff785d"}


def _art(markup: str) -> list[str]:
    # Ignore the wrapper, which can be an SVG symbol or a standalone image.
    logo = markup.split('viewBox="28 38 764 210"', 1)[1]
    return re.findall(r"<(?:path|g)\b[^>]*>", re.split(r"</(?:symbol|svg)>", logo)[0])


def _assert_brand(markup: str, css: str) -> None:
    expected = _art(STUDIO.read_text(encoding="utf-8"))
    assert sum(tag.startswith("<path") for tag in expected) == 8
    assert _art(markup) == expected
    assert not PALETTE.difference(re.findall(r"#[a-f0-9]{6}\b", css.lower()))


@pytest.mark.parametrize(
    "page",
    sorted(
        path.relative_to(ROOT)
        for folder in (
            "tools/studio",
            "maple/designer/static",
            "apps/maple-web/public",
            "apps/maple-web/networks",
            "apps/maple-web/extension",
        )
        for path in (ROOT / folder).glob("*.html")
    ),
    ids=str,
)
def test_browser_brand(page: Path) -> None:
    path = ROOT / page
    markup = path.read_text(encoding="utf-8")
    styles = re.findall(r'href="([^"]+\.css)"', markup)
    css = "\n".join(
        (path.parent / Path(style).name).read_text(encoding="utf-8") for style in styles
    )
    _assert_brand(markup, css)


def test_offline_report_brand() -> None:
    _assert_brand(LOGO, THEME)


@pytest.mark.parametrize("page", ["index", "enterprise"])
def test_workspace_brand(page: str) -> None:
    root = ROOT / "apps/maple-workspace"
    markup = (root / (page + ".html")).read_text(encoding="utf-8")
    assert 'src="/logo-light.png"' in markup
    stem = "workspace" if page == "index" else page
    assert "/logo-dark.png" in (root / (stem + ".js")).read_text(encoding="utf-8")
    css = (root / (stem + ".css")).read_text(encoding="utf-8")
    assert all(color in css for color in PALETTE)
    for mode, digest in (
        ("dark", "30061aedb271f05d3122780efd229859e2f1494122f4dbba9d0724f040331c05"),
        ("white", "3a378edbd9d123ec061ecd1dc7f4c77bd8d3c637d47d0a47c22243108c10b7df"),
    ):
        logo = ROOT / "assets" / f"MAPLE-MuseoModerno-{mode}.png"
        assert hashlib.sha256(logo.read_bytes()).hexdigest() == digest

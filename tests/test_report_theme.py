"""Guard the Studio artwork and offline theme across all four HTML documents."""

from maple._report_style import LOGO, THEME
from maple.connect.admin_dashboard import render_dashboard
from maple.connect.console_ui import console_html
from maple.observe.analytics import summarize
from maple.observe.dashboard import render as observe
from maple.operations.report import render as operations


def test_reports_embed_studio_logo_and_system_palette() -> None:
    for page in (
        console_html(),
        render_dashboard(
            dict(revision=0, observe_failures=0, audit_failures=0, operations=[])
        ),
        observe(summarize([]), []),
        operations([]),
    ):
        header = page.split("<header>")[1].split("</header>")[0]
        assert LOGO in header and 'aria-label="MAPLE"' in header
        assert THEME in page and "prefers-color-scheme:dark" in page
        assert "default-src 'none'" in page

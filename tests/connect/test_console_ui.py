"""Check the delivered console document and its security boundaries."""

from base64 import b64encode
from hashlib import sha256
from re import DOTALL, findall

from maple.connect.console_ui import console_html


def test_console_self_contained_same_origin() -> None:
    page = console_html()
    assert page == console_html()
    assert "default-src 'none'" in page and "connect-src 'self'" in page
    assert "base-uri 'none'" in page and "form-action 'none'" in page
    for tag in ("style", "script"):
        (source,) = findall(f"<{tag}>(.*?)</{tag}>", page, flags=DOTALL)
        digest = b64encode(sha256(source.encode()).digest()).decode()
        assert f"{tag}-src 'sha256-{digest}'" in page
    for unsafe in (
        "unsafe-inline",
        "innerHTML",
        "outerHTML",
        "insertAdjacentHTML",
        "localStorage",
        "sessionStorage",
        "document.cookie",
        "indexedDB",
        "http:",
        "https:",
    ):
        assert unsafe not in page


def test_console_initial_state_no_authority_or_visible_audit_data() -> None:
    markup = console_html().split("<script>")[0]
    assert '<div id="snapshot" hidden>' in markup
    assert '<article id="audit" hidden>' in markup
    assert '<tbody id="rows"></tbody>' in markup
    assert '<dialog id="confirm" aria-labelledby="question">' in markup
    assert '<button id="cancel" autofocus>' in markup
    assert 'id="status" role="status"' in markup
    assert 'aria-label="Search operations"' in markup
    assert "<noscript>" in markup

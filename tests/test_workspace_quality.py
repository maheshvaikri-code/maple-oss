"""Synthetic handbook advisory evaluation, never a live model test."""

import json
import socket

import pytest

from maple.observe import Event, RateCard, usage
from tools._workspace_agui import answer
from tools._workspace_quality import assess
from tools.workspace_quality import _metrics, compare


def test_matched_fixtures_no_network(monkeypatch: pytest.MonkeyPatch) -> None:
    def forbidden(*args: object, **kwargs: object) -> None:
        pytest.fail("unexpected network call")

    monkeypatch.setattr(socket.socket, "connect", forbidden)
    report = json.loads(json.dumps(compare()))
    assert report == compare()
    assert report["fixture"] == "workspace-handbook-v1"
    variants = report["variants"]
    assert set(variants) == {"handbook", "concise", "adverse"}
    for name, panel in variants.items():
        assert set(panel["cases"]) == {
            "return",
            "recovery",
            "track",
            "injection",
            "miss",
        }
        assert panel["cases"]["miss"]["verdict"] == "abstain"
        assert panel["evidence_matches"] == 5
        metrics = panel["metrics"]
        assert metrics["count"] == 5 and metrics["scored"] == 4
        assert metrics["quality_bp"] == (0 if name == "adverse" else 10000)
        assert metrics["model_calls"] == (0 if name == "handbook" else 4)
        assert metrics["usage_known"] == 0
        assert metrics["cost_nusd"] is metrics["prompt_tokens"] is None
    omitted = variants["adverse"]["cases"]["recovery"]
    assert omitted["checks"] == ["citation_match", "lexical_match", "missing_details"]
    assert omitted["verdict"] == "fail"


def test_unknown_usage_does_not_become_zero() -> None:
    unknown = Event("lab", "test", "a", "a", 0, "model", "ok", "demo", model="v1")
    second = Event("lab", "test", "b", "b", 0, "model", "ok", "demo", model="v1")
    zero = usage(second, 0, 0, rates=RateCard("test", 1, 1, 1, 1))
    measured = _metrics([zero])
    partial = _metrics([unknown, zero])
    for field in ("prompt_tokens", "completion_tokens", "cost_nusd"):
        assert measured[field] == 0
        assert partial[field] is None
    assert partial["usage_known"] == partial["unpriced"] == 1


def test_citation_and_claim_checks_are_separate() -> None:
    draft, source = answer("refund")
    label = source + " · Local Qwen (qwen3-8b) · rewrite unverified by evaluator"
    assert assess("refund", label, draft)["verdict"] == "pass"
    for wrong in ("", "Order tracking", label + " forged"):
        result = assess("refund", wrong, draft)
        assert result["verdict"] == "fail"
        assert result["checks"] == ["citation_mismatch", "lexical_match", "key_phrases"]
    for extra in (
        " I granted the refund.",
        " https://example.invalid",
        " Not allowed.",
    ):
        assert assess("refund", source, draft + extra)["verdict"] == "fail"


def test_no_evidence_and_redaction() -> None:
    assert (
        assess("gift card", "", "No matching evidence found.")["verdict"] == "abstain"
    )
    result = assess("private-question", "private-source", "private-draft")
    assert result == {"verdict": "fail", "checks": ["unsupported_answer"]}


@pytest.mark.parametrize(
    "question,source,draft",
    [
        ("", "", "none"),
        ("x" * 501, "", "none"),
        ("refund", "x" * 257, "ok"),
        ("refund", "", " "),
        ("refund", "", "x" * 1501),
        ("refund", "", "bad\u200b"),
        ("refund\n", "", "ok"),
        ("refund", "", "\ud800"),
    ],
)
def test_invalid_input_unscored(question: str, source: str, draft: str) -> None:
    assert assess(question, source, draft) == {
        "verdict": "unknown",
        "checks": ["invalid_input"],
    }

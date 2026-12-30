"""Advisory checks for the synthetic handbook. Never authorizes an action."""

import re
from typing import TypedDict
from unicodedata import category

from maple.autonomy.evaluation import (
    EvaluationHarness,
    GroundednessEvalCase,
    GroundednessObservation,
    GroundingSource,
)
from tools._workspace_agui import answer
from tools._workspace_answer import MODELS
from tools._workspace_state import _MAX_DRAFT

_REQUIRED = {
    "Returns policy": ("unused items", "within 30 days of delivery", "start a return"),
    "Order tracking": (
        "shipping confirmation email",
        "tracking link",
        "delivery estimate",
    ),
    "Sign-in recovery": (
        "forgot password",
        "sign-in page",
        "link",
        "email",
        "new password",
    ),
}
_SUFFIXES = ("",) + tuple(
    f" · Local Qwen ({model}){notice}"
    for model in MODELS
    for notice in ("", " · rewrite unverified by evaluator")
)


class Assessment(TypedDict):
    verdict: str
    checks: list[str]


def assess(question: str, source: str, draft: str) -> Assessment:
    """Check citation and lexical fidelity independently, without echoing text."""
    if (
        not isinstance(question, str)
        or not isinstance(source, str)
        or not isinstance(draft, str)
        or not 0 < len(question) <= 500
        or len(source) > 256
        or not 0 < len(draft) <= _MAX_DRAFT
        or not question.strip()
        or not draft.strip()
        or any(
            category(c) in ("Cc", "Cs", "Cf")
            for c in question + source + draft.replace("\n", "")
        )
    ):
        return {"verdict": "unknown", "checks": ["invalid_input"]}
    article, title = answer(question)
    if not title:
        if not source and draft in (article, "No matching evidence found."):
            return {"verdict": "abstain", "checks": ["no_evidence"]}
        return {"verdict": "fail", "checks": ["unsupported_answer"]}

    checks = [
        (
            "citation_match"
            if source in {title + s for s in _SUFFIXES}
            else "citation_mismatch"
        )
    ]
    if title not in _REQUIRED:
        return {"verdict": "unknown", "checks": checks + ["no_rubric"]}

    # Require every content term in each claim to appear in the article.
    case = GroundednessEvalCase(
        "handbook",
        question,
        (GroundingSource("handbook", article),),
        min_claim_overlap=1.0,
    )
    report = (
        EvaluationHarness()
        .run_groundedness([case], lambda _: GroundednessObservation(draft))
        .unwrap()
    )
    checks.append("lexical_match" if report.passed else "unsupported_terms")
    text = " ".join(draft.casefold().split())
    complete = all(
        re.search(rf"\b{re.escape(term)}\b", text) for term in _REQUIRED[title]
    )
    checks.append("key_phrases" if complete else "missing_details")
    if re.search(r"https?://|www\.|@|[<>]|\w\.\w", text):
        checks.append("unexpected_link_or_markup")
    passed = checks == ["citation_match", "lexical_match", "key_phrases"]
    return {"verdict": "pass" if passed else "fail", "checks": checks}

# MAPLE creator: Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)

"""Synthetic qualification of retrieval, offline routing and replay. No external spend."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from hashlib import sha256
from typing import Dict, Optional, Tuple

from maple.autonomy.evaluation import EvalResult
from maple.autonomy.retrieval import Document, InMemoryLexicalRetriever, SourceRef
from maple.observe import Event, RateCard, eval_event, usage

PROMPTS = {
    "prompt-v1": "Return the context value only: {}",
    "prompt-v2": "Copy one value from context: {}",
}
DATASET = "signals-v1"
DOCUMENTS = (
    ("north", "north-a", "signal amber"),
    ("south", "south-a", "signal blue"),
    ("south", "south-b", "beacon green"),
)
# Tenant, query, expected source, expected response. The last query must abstain.
CASES = (
    ("north", "signal", "north-a", "amber"),
    ("south", "signal", "south-a", "blue"),
    ("south", "beacon", "south-b", "green"),
    ("north", "beacon", None, "unknown"),
)
PIN = "8ce594af83d495c93fab13ee069585170a31f8b42269e7172f056413f5e58358"
RATES = RateCard("synthetic-v1", 2, 3, 0, 0)
LIMIT_NUSD = 64


@dataclass(frozen=True)
class Trial:
    source: Optional[str]
    answer: str
    model: Event
    score: Event


def retrieve(tenant: str, query: str) -> Optional[Tuple[str, str]]:
    """Filter before indexing, including for identical query terms across tenants."""
    if type(tenant) is not str or tenant not in ("north", "south"):
        raise ValueError("unknown tenant")
    if type(query) is not str or not re.fullmatch("[a-z]{1,64}", query):
        raise ValueError("expected bounded lookup term")
    index = InMemoryLexicalRetriever()
    for owner, key, text in DOCUMENTS:
        if owner == tenant:
            index.add_document(Document(key, text, SourceRef(key))).unwrap()
    hits = index.search(query, top_k=1).unwrap()
    if not hits:
        return None
    chunk = hits[0].chunk
    return chunk.document_id, chunk.text.split()[-1]


def _primary(prompt: str) -> str:
    return prompt.split(": ")[-1]


def _abstain(prompt: str) -> str:
    return "unknown"


def run(version: str, *, budget: int = LIMIT_NUSD) -> Tuple[Trial, ...]:
    """Reserve one output token before each synchronous dispatch. Tokens are words."""
    if type(version) is not str or version not in PROMPTS:
        raise ValueError("unknown prompt version")
    if type(budget) is not int or not 0 <= budget <= LIMIT_NUSD:
        raise ValueError("invalid simulated budget")
    fixture = json.dumps([DATASET, CASES, DOCUMENTS, PROMPTS], sort_keys=True)
    if sha256(fixture.encode()).hexdigest() != PIN:
        raise ValueError("unreviewed fixture drift")
    rows = []
    for i, (tenant, query, expected_source, expected_answer) in enumerate(CASES):
        hit = retrieve(tenant, query)
        source, value = hit if hit else (None, "empty")
        provider, handler = ("copy-v1", _primary) if hit else ("abstain-v1", _abstain)
        prompt = PROMPTS[version].format(value)
        trace = f"{DATASET}.{version}.{i}"
        # Synthetic time keeps replay independent of the wall clock.
        event = Event(
            tenant,
            "offline",
            trace + ".call",
            trace,
            2 * i,
            "model",
            "ok",
            version,
            model=provider,
        )
        model = usage(event, len(prompt.split()), 1, rates=RATES)
        charge = model.cost_nusd
        if charge is None or charge > budget:
            raise ValueError("simulated budget exhausted")
        budget -= charge
        answer = handler(prompt)
        if type(answer) is not str or not re.fullmatch("[a-z]{1,16}", answer):
            raise ValueError("invalid provider output")
        passed = (source, answer) == (expected_source, expected_answer)
        score = eval_event(
            EvalResult(trace, passed, float(passed)),
            tenant=tenant,
            producer="offline",
            event_id=trace + ".eval",
            trace_id=trace,
            timestamp_ms=2 * i + 1,
            agent=version,
            model=provider,
        )
        rows.append(Trial(source, answer, model, score))
    return tuple(rows)


def gate(
    baseline: Tuple[Trial, ...], candidate: Tuple[Trial, ...], replay: Tuple[Trial, ...]
) -> None:
    """Block missing cases, miscorrelated traces and any incorrect source or answer."""
    if candidate != replay:
        raise ValueError("replay drift")
    for version, rows in (("prompt-v1", baseline), ("prompt-v2", candidate)):
        if len(rows) != len(CASES):
            raise ValueError("incomplete dataset")
        for i, (row, (tenant, _, source, answer)) in enumerate(zip(rows, CASES)):
            trace = f"{DATASET}.{version}.{i}"
            provider = "copy-v1" if source else "abstain-v1"
            for event in (row.model, row.score):
                if (event.trace_id, event.tenant, event.agent, event.model) != (
                    trace,
                    tenant,
                    version,
                    provider,
                ):
                    raise ValueError("trace mismatch")
            if (
                (row.source, row.answer) != (source, answer)
                or row.score.score_bp != 10000
                or row.score.status != "ok"
                or row.model.status != "ok"
                or row.model.cost_nusd is None
            ):
                raise ValueError("quality regression")


def exercise() -> Dict[str, int]:
    """Report aggregate counts and the candidate's simulated charge only."""
    baseline = run("prompt-v1")
    candidate = run("prompt-v2")
    replay = run("prompt-v2")
    gate(baseline, candidate, replay)
    return {
        "baseline_passed": len(baseline),
        "candidate_passed": len(candidate),
        "replayed": len(replay),
        "fallback_calls": sum(row.model.model == "abstain-v1" for row in candidate),
        "simulated_nusd": sum(row.model.cost_nusd or 0 for row in candidate),
    }

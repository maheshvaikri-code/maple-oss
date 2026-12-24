# MAPLE creator: Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)

"""Private, finite campaigns of pure local evaluations over durable runs."""

from __future__ import annotations

import re
from dataclasses import dataclass
from hashlib import sha256
from typing import Callable, Mapping

from maple.autonomy.evaluation import EvalResult
from maple.monitoring.distributed import EvaluationLedger, evaluation_frame

from .client import DurableClient, encode

_MAX_CASES = 256  # Keep the entire campaign in the default ledger replay window.


def evaluation_plan() -> list[list[dict[str, str]]]:
    """Return the owner-installed definition for workflow 'evaluation'."""
    return [[{"name": "evaluate", "policy": "pure"}]]


def _identifier(value: object) -> bool:
    return type(value) is str and bool(re.fullmatch(r"[A-Za-z0-9_.:-]{1,128}", value))


def _identity(producer: str, sequence: int, case_id: str) -> dict[str, object]:
    return {"producer": producer, "sequence": sequence, "case_id": case_id}


def evaluation_handler(
    cases: Mapping[str, Callable[[], EvalResult]],
) -> Callable[[object, object, str], dict[str, object]]:
    """Snapshot a trusted, version-pinned roster. Only return identified pass flags."""
    local = dict(cases)
    if not local or any(
        not _identifier(k) or not callable(v) for k, v in local.items()
    ):
        raise ValueError("invalid local evaluation cases")

    def evaluate(payload: object, prior: object, key: str) -> dict[str, object]:
        if (
            type(payload) is not dict
            or payload.keys() != {"producer", "sequence", "case_id"}
            or type(payload["producer"]) is not str
            or not re.fullmatch("[a-f0-9]{64}", payload["producer"])
            or type(payload["sequence"]) is not int
            or not 1 <= payload["sequence"] <= _MAX_CASES
            or not _identifier(payload["case_id"])
            or payload["case_id"] not in local
        ):
            raise ValueError("invalid evaluation request")
        result = local[payload["case_id"]]()
        if not isinstance(result, EvalResult) or result.case_id != payload["case_id"]:
            raise ValueError("evaluation case mismatch")
        return {**payload, **evaluation_frame(payload["sequence"], result)}

    return evaluate


@dataclass(frozen=True)
class _Batch:
    client: DurableClient
    producer: str
    case_ids: tuple[str, ...]
    run_ids: tuple[str, ...]

    def collect(self, ledger: EvaluationLedger) -> int:
        """Validate all results, commit in order and count new frames."""
        frames = []
        for seq, run_id in enumerate(self.run_ids, 1):
            result = self.client.result(run_id)
            if type(result) is not dict or result.keys() != {"evaluate"}:
                raise ValueError("missing evaluation outcome")
            outcome = result["evaluate"]
            expected = _identity(self.producer, seq, self.case_ids[seq - 1])
            if (
                type(outcome) is not dict
                or type(outcome.get("sequence")) is not int
                or type(outcome.get("passed")) is not bool
                or outcome != {**expected, "passed": outcome["passed"]}
            ):
                raise ValueError("invalid evaluation outcome")
            frames.append({"sequence": seq, "passed": outcome["passed"]})
        return sum(ledger.record(self.producer, frame) for frame in frames)


def schedule(
    client: DurableClient, campaign: str, version: str, case_ids: tuple[str, ...]
) -> _Batch:
    """Submit or resume one ordered campaign for this workspace and submitter."""
    if (
        not _identifier(campaign)
        or type(case_ids) is not tuple
        or not 1 <= len(case_ids) <= _MAX_CASES
        or not all(_identifier(case) for case in case_ids)
        or len(set(case_ids)) != len(case_ids)
    ):
        raise ValueError("invalid evaluation campaign")
    # Pin the whole manifest on every request, including the first. A change
    # even to the tail must conflict before a partial submission can resume.
    manifest = [client.workspace, client.db.user, campaign, version, list(case_ids)]
    producer = sha256(encode(manifest).encode()).hexdigest()
    run_ids = tuple(
        client.submit(
            f"evaluation:{campaign}:{seq}",
            "evaluation",
            version,
            _identity(producer, seq, case),
            evaluation_plan(),
        )["run_id"]
        for seq, case in enumerate(case_ids, 1)
    )
    return _Batch(client, producer, case_ids, run_ids)

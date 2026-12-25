"""Private, single-attempt SnapLLM probe for the operator's local Qwen model."""

import json
import time
from threading import Timer
from contextlib import closing
from ops_sender import _expire
from dataclasses import replace
from http.client import HTTPConnection, HTTPException
from uuid import uuid4

from maple.observe import Event, RateCard, usage

_MODEL = "qwen3-8b"
_MAX_REQUEST = 16 * 1024
_MAX_RESPONSE = 256 * 1024


def _invalid_constant(_: str) -> None:
    raise ValueError("non-finite JSON number")


def _unique(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("duplicate response key")
    return result


def _request(prompt: str) -> dict:
    if type(prompt) is not str or len(prompt) > _MAX_REQUEST or not prompt.strip():
        raise ValueError("invalid prompt")
    body = json.dumps(
        dict(model=_MODEL, stream=False, messages=[dict(role="user", content=prompt)]),
        ensure_ascii=False,
    ).encode()
    if len(body) > _MAX_REQUEST:
        raise ValueError("request too large")
    deadline = time.monotonic() + 30
    connection = HTTPConnection("127.0.0.1", 6930, timeout=30)
    try:
        connection.request(
            "POST", "/v1/chat/completions", body, {"Content-Type": "application/json"}
        )
        remaining = deadline - time.monotonic()
        if remaining <= 0 or connection.sock is None:
            raise TimeoutError()
        timer = Timer(remaining, _expire, args=(connection.sock,))
        timer.start()
        try:
            with closing(connection.getresponse()) as response:
                if response.status != 200:
                    raise ValueError("unexpected status")
                raw = response.read(_MAX_RESPONSE + 1)
                if response.length or time.monotonic() >= deadline:
                    raise ValueError("incomplete or late response")
        finally:
            timer.cancel()
    finally:
        connection.close()
    if len(raw) > _MAX_RESPONSE:
        raise ValueError("response too large")
    data = json.loads(
        raw.decode(), object_pairs_hook=_unique, parse_constant=_invalid_constant
    )
    if not isinstance(data, dict) or data.get("model") != _MODEL or "error" in data:
        raise ValueError("unexpected model response")
    return data


def _answer(data: dict) -> str:
    choices = data.get("choices")
    if not isinstance(choices, list) or len(choices) != 1:
        raise ValueError("expected one choice")
    choice = choices[0]
    if not isinstance(choice, dict) or choice.get("finish_reason") != "stop":
        raise ValueError("incomplete answer")
    message = choice.get("message")
    if not isinstance(message, dict) or message.get("role") != "assistant":
        raise ValueError("invalid assistant message")
    content = message.get("content")
    if not isinstance(content, str) or not content.strip():
        raise ValueError("missing answer")
    content.encode()  # Reject unpaired JSON surrogate escapes.
    return content


def _detail(counts: dict, group: str, key: str) -> int | None:
    details = counts.get(group, {})
    if not isinstance(details, dict):
        raise ValueError("invalid usage details")
    values = [source[key] for source in (counts, details) if key in source]
    if any(type(value) is not int or value != values[0] for value in values):
        raise ValueError("invalid or conflicting usage details")
    return values[0] if values else None


def _measure(event: Event, counts: object, rates: RateCard | None) -> Event:
    if counts is None:
        return event
    if not isinstance(counts, dict):
        raise ValueError("invalid usage")
    prompt = counts.get("prompt_tokens")
    completion = counts.get("completion_tokens")
    if type(prompt) is not int or type(completion) is not int:
        raise ValueError("incomplete usage")
    total = counts.get("total_tokens", prompt + completion)
    if type(total) is not int or total != prompt + completion:
        raise ValueError("inconsistent usage")
    cached = _detail(counts, "prompt_tokens_details", "cached_tokens")
    reasoning = _detail(counts, "completion_tokens_details", "reasoning_tokens")
    # A cache hit says nothing about the number of billable cached tokens.
    if rates and (
        (cached is None and rates.input_rate != rates.cached_rate)
        or (reasoning is None and rates.output_rate != rates.reasoning_rate)
    ):
        rates = None
    return usage(
        event,
        prompt,
        completion,
        cached_tokens=cached or 0,
        reasoning_tokens=reasoning or 0,
        rates=rates,
    )


def complete(
    prompt: str, tenant: str, producer: str, *, rates: RateCard | None = None
) -> tuple[str, Event]:
    """Return answer and metrics separately. Raise ValueError on failure."""
    if rates is not None and type(rates) is not RateCard:
        raise ValueError("invalid rate card")
    event = Event(
        tenant,
        producer,
        uuid4().hex,
        uuid4().hex,
        time.time_ns() // 1_000_000,
        "model",
        "ok",
        "snapllm",
        model=_MODEL,
    )
    start = time.monotonic_ns()
    try:
        data = _request(prompt)
        event = replace(event, duration_ms=(time.monotonic_ns() - start) // 1_000_000)
        return _answer(data), _measure(event, data.get("usage"), rates)
    except (OSError, HTTPException, RecursionError, ValueError):
        raise ValueError("local Qwen request failed or invalid response") from None

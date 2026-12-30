# Copyright (C) 2025 Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)

# MAPLE - Multi Agent Protocol Language Engine.
# Created by: Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri).
"""Boundary tests for private HTTP JSON contracts."""

from __future__ import annotations

import json
from email import message_from_string
from email.message import Message

import pytest

from maple._http_contract import InvalidMedia, decode_object, json_length


def _headers(media: str = "application/json", length: str = "2") -> Message:
    headers = Message()
    headers["Content-Type"] = media
    headers["Content-Length"] = length
    return headers


@pytest.mark.parametrize(
    "length", ["", "+2", "-1", "２", " 2", "2 ", "2,2", "2_0", "0" * 13]
)
def test_invalid_length(length: str) -> None:
    with pytest.raises(ValueError):
        json_length(_headers(length=length))


@pytest.mark.parametrize("name", ["Content-Length", "Content-Type"])
def test_required_single_headers(name: str) -> None:
    headers = _headers()
    headers[name.lower()] = headers[name]
    with pytest.raises(ValueError):
        json_length(headers)
    del headers[name]
    with pytest.raises(ValueError):
        json_length(headers)


@pytest.mark.parametrize("name", ["transfer-Encoding", "Content-Encoding", "Expect"])
def test_reject_even_empty_codings_and_expectations(name: str) -> None:
    headers = _headers()
    headers[name] = ""
    with pytest.raises(ValueError):
        json_length(headers)


@pytest.mark.parametrize(
    "extra", ["bad line", "Bad(Name): x", "X: a\x00", "X: a\n folded"]
)
def test_malformed_headers(extra: str) -> None:
    headers = message_from_string(
        f"Content-Type: application/json\nContent-Length: 2\n{extra}\n\n"
    )
    with pytest.raises(ValueError):
        json_length(headers)


@pytest.mark.parametrize(
    "media",
    [
        "text/json",
        "application/json, application/json",
        "application/json;",
        "application/json; charset=utf-16",
        "application/json; charset=utf-8; charset=utf-8",
        'application/json; charset="utf-8',
        "application/json; other=utf-8",
    ],
)
def test_invalid_media(media: str) -> None:
    with pytest.raises(InvalidMedia):
        json_length(_headers(media))


@pytest.mark.parametrize(
    "media",
    [
        "APPLICATION/JSON",
        "application/json;charset=utf-8",
        'Application/JSON ; Charset="UTF-8"',
    ],
)
def test_media_policy(media: str) -> None:
    assert json_length(_headers(media)) == 2
    with pytest.raises(InvalidMedia):
        json_length(_headers(media), exact_media=True)


def test_header_limits() -> None:
    assert json_length(_headers(length="000002"), digits=6, exact_media=True) == 2
    with pytest.raises(ValueError):
        json_length(_headers(length="0000002"), digits=6)


@pytest.mark.parametrize(
    "data",
    [
        b"",
        b"{}{}",
        b'{"x":1,"x":2}',
        rb'{"a":[{"x":1,"\u0078":2}]}',
        b'{"x":"\xff"}',
        rb'{"\ud800":1}',
        rb'{"a":["\udfff"]}',
        b'{"x":NaN}',
        b'{"x":Infinity}',
        b'{"x":-Infinity}',
        b'{"a":[-1e999]}',
        b'{"x":' + b"[" * 2000 + b"]" * 2000 + b"}",
        b"[]",
        b"null",
        b"1",
        b'"x"',
        b"true",
    ],
)
def test_reject_invalid_json(data: bytes) -> None:
    with pytest.raises(ValueError):
        decode_object(data)


def test_depth_limit_counts_values_from_zero() -> None:
    assert decode_object(b"{}", max_depth=0) == {}
    data = b'{"a":[{"x":1}]}'
    assert decode_object(data, max_depth=3) == {"a": [{"x": 1}]}
    with pytest.raises(ValueError):
        decode_object(data, max_depth=2)


@pytest.mark.parametrize("escape", [True, False])
def test_valid_round_trip(escape: bool) -> None:
    value = {"🍁": [None, True, -3, 1e308, {"🍁": "é"}]}
    assert decode_object(json.dumps(value, ensure_ascii=escape).encode()) == value


def test_web_media_error_precedes_framing_errors() -> None:
    headers = _headers("text/plain", "invalid")
    headers["Expect"] = "100-continue"
    headers["Bad(Name)"] = "x"
    with pytest.raises(InvalidMedia):
        json_length(headers, exact_media=True)


@pytest.mark.parametrize(
    "extra",
    [
        "bad line",
        "X: a\n folded",
        "Content-Type: text/plain",
        "Content-Type: application/json\nContent-Type: application/json",
        "Expect: 100-continue",
        "Content-Length: 0\nContent-Length: 0",
    ],
)
def test_optional_entity_requires_valid_headers(extra: str) -> None:
    with pytest.raises(ValueError):
        json_length(message_from_string(extra + "\n\n"), allow_empty=True)


def test_rejection_finishes_response_before_bounded_discard() -> None:
    import socket
    from unittest.mock import Mock, call

    from maple._http_contract import finish_rejection

    peer = Mock(spec=socket.socket)
    peer.recv.return_value = b"x" * 8192
    finish_rejection(peer)
    assert peer.mock_calls[0] == call.shutdown(socket.SHUT_WR)
    assert 0 < peer.recv.call_count <= 8
    assert all(args.args[0] <= 8192 for args in peer.recv.call_args_list)
    assert peer.settimeout.call_count == peer.recv.call_count
    assert all(0 < args.args[0] <= 0.2 for args in peer.settimeout.call_args_list)
    for failure in (TimeoutError, ConnectionResetError):
        peer.reset_mock()
        peer.recv.side_effect = failure
        finish_rejection(peer)
        peer.recv.assert_called_once()

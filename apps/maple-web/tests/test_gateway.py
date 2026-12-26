"""Exercise the connected gateway over real loopback sockets."""

import json
import secrets
import socket
import unittest
from concurrent.futures import ThreadPoolExecutor
from http.client import HTTPConnection, HTTPResponse
from threading import Event, Thread
from unittest.mock import Mock, patch

from gateway import create_server


class GatewayTest(unittest.TestCase):
    def setUp(self) -> None:
        self.token = secrets.token_hex(32)
        self.dispatch = Mock(return_value={"answer": "ready"})
        self.server = create_server(self.token, port=0, dispatch=self.dispatch)
        thread = Thread(target=self.server.serve_forever, args=(0.01,))
        thread.start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(thread.join)
        self.addCleanup(self.server.shutdown)
        self.host = f"127.0.0.1:{self.server.server_port}"
        self.headers = {
            "Host": self.host,
            "Origin": f"http://{self.host}",
            "Authorization": f"Bearer {self.token}",
            "Content-Type": "application/json",
        }

    def request(
        self,
        path: str = "/api/ask",
        body: bytes = b"{}",
        *,
        method: str = "POST",
        extra: dict[str, str] | None = None,
    ) -> tuple[int, bytes]:
        connection = HTTPConnection(self.host, timeout=3)
        try:
            headers = self.headers if method == "POST" else {"Host": self.host}
            connection.request(method, path, body, {**headers, **(extra or {})})
            response = connection.getresponse()
            self.assertIsNone(response.getheader("Access-Control-Allow-Origin"))
            self.assertEqual(response.getheader("Cache-Control"), "no-store")
            policy = str(response.getheader("Content-Security-Policy"))
            self.assertIn("connect-src 'self'", policy)
            self.assertIn("frame-ancestors 'none'", policy)
            data = response.read()
            self.assertNotIn(self.token.encode(), data)
            return response.status, data
        finally:
            connection.close()

    def test_authority_and_framing(self) -> None:
        for bad in [
            {"Host": "localhost"},
            {"Origin": "null"},
            {"Authorization": "Bearer wrong"},
            {"Authorization": "Bearer ä"},
            {"Transfer-Encoding": "chunked"},
            {"Content-Encoding": "gzip"},
            {"Content-Type": "text/plain"},
            {"Content-Length": "+2"},
            {"Content-Length": "2", "content-length": "2"},
            *({key.lower(): value} for key, value in self.headers.items()),
        ]:
            with self.subTest(header=list(bad)):
                self.assertTrue(400 <= self.request(extra=bad)[0] < 500)
        for key in ("Origin", "Authorization", "Content-Type"):
            value = self.headers.pop(key)
            self.assertTrue(400 <= self.request()[0] < 500)
            self.headers[key] = value
        self.dispatch.assert_not_called()

    def test_gateway_request_limits(self) -> None:
        for media in ("application/json; charset=utf-8", "Application/JSON"):
            status, data = self.request(extra={"Content-Type": media})
            self.assertEqual(status, 415)
            self.assertEqual(
                json.loads(data)["error"]["code"], "UNSUPPORTED_MEDIA_TYPE"
            )
        self.assertEqual(self.request(extra={"Content-Length": "00000000002"})[0], 400)
        body = b'{"custom":' + b"[" * 32 + b"]" * 32 + b"}"
        self.assertEqual(self.request(body=body.replace(b"[]", b"[0]"))[0], 400)
        self.dispatch.assert_not_called()
        headers = {"Content-Length": f"{len(body):010d}"}
        self.assertEqual(self.request(body=body, extra=headers)[0], 200)
        self.dispatch.assert_called_once_with("ask", json.loads(body))

    def test_invalid_objects(self) -> None:
        for body in [
            b'{"n":{"a":1,"a":2}}',
            b'{"n":NaN}',
            b'{"n":Infinity}',
            b'{"n":1e900}',
            b'{"n":"\xff"}',
            b"[]",
            b"null",
            b"{",
            b'{"n":' + b"[" * 2000 + b"]" * 2000 + b"}",
        ]:
            self.assertEqual(self.request(body=body)[0], 400)
        limit = b"{}".ljust(16384)
        self.assertEqual(self.request(body=limit + b" ")[0], 413)
        self.dispatch.assert_not_called()
        self.assertEqual(self.request(body=limit)[0], 200)

    def test_truncated_and_stalled_requests(self) -> None:
        headers = "".join(f"{k}: {v}\r\n" for k, v in self.headers.items())
        request = f"POST /api/ask HTTP/1.1\r\n{headers}Content-Length: 3\r\n\r\n{{}}"
        with socket.create_connection(
            ("127.0.0.1", self.server.server_port), timeout=2
        ) as conn:
            conn.sendall(request.encode())
            conn.shutdown(socket.SHUT_WR)
            with HTTPResponse(conn) as response:
                response.begin()
                self.assertEqual(response.status, 400)
        with patch.object(self.server.RequestHandlerClass, "timeout", 0.05):
            with socket.create_connection(
                ("127.0.0.1", self.server.server_port), timeout=2
            ) as conn:
                conn.sendall(request.encode())
                self.assertEqual(conn.recv(1), b"")
        self.dispatch.assert_not_called()

    def test_closed_routes(self) -> None:
        self.assertEqual(self.server.server_address[0], "127.0.0.1")
        status, html = self.request("/", method="GET")
        self.assertEqual(status, 200)
        self.assertIn(b'<meta name="maple-gateway" content="enabled">', html)
        self.assertEqual(self.request("/style.css", method="GET")[0], 200)
        for path in (
            "/gateway.py",
            "/dist/other.js",
            "/style.css?q",
            "//style.css",
            "/api/ask",
        ):
            self.assertEqual(self.request(path, method="GET")[0], 404)
        for path in ("/api/send", "/api/ask?", "//api/status"):
            self.assertEqual(self.request(path)[0], 404)
        self.assertEqual(self.request(method="OPTIONS")[0], 405)
        self.dispatch.assert_not_called()

    def test_dispatch_and_opaque_errors(self) -> None:
        for action in ("ask", "submit", "status"):
            status, data = self.request(f"/api/{action}", b'{"key":42}')
            self.assertEqual(status, 200)
            self.assertEqual(json.loads(data), {"answer": "ready"})
            self.dispatch.assert_called_with(action, {"key": 42})
        for error, code in (
            (ValueError(self.token), 400),
            (RuntimeError(self.token), 503),
        ):
            self.dispatch.side_effect = error
            self.assertEqual(self.request()[0], code)

    def test_session(self) -> None:
        for token in ("", "A" * 64, "a" * 63, "z" * 64):
            with self.assertRaises(ValueError):
                create_server(token, port=0, dispatch=self.dispatch)
        with patch("gateway.monotonic", return_value=float("inf")):
            self.assertEqual(self.request()[0], 401)
        self.dispatch.assert_not_called()

    def test_rate_limit(self) -> None:
        for _ in range(60):
            self.assertEqual(self.request()[0], 200)
        self.assertEqual(self.request()[0], 429)
        self.assertEqual(self.dispatch.call_count, 60)

    def test_concurrency(self) -> None:
        waiting, release = Event(), Event()

        def block(action: str, body: dict[str, object]) -> dict[str, object]:
            if self.dispatch.call_count == 4:
                waiting.set()
            release.wait(3)
            return {}

        self.dispatch.side_effect = block
        with ThreadPoolExecutor(4) as pool:
            futures = [pool.submit(self.request) for _ in range(4)]
            try:
                self.assertTrue(waiting.wait(2))
                self.assertEqual(self.request()[0], 429)
            finally:
                release.set()
            for future in futures:
                self.assertEqual(future.result()[0], 200)

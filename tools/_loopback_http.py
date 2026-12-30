"""Local HTTP listeners for the private Workspace and Studio applications."""

from http.server import ThreadingHTTPServer
from socketserver import TCPServer


class LoopbackHTTPServer(ThreadingHTTPServer):
    """Keep the numeric address when binding, even when DNS is unavailable."""

    def server_bind(self) -> None:
        if self.server_address[0] != "127.0.0.1":
            raise ValueError("Expected IPv4 loopback")
        # HTTPServer.server_bind calls getfqdn after binding. Both private
        # applications use the numeric host and need only the assigned port.
        TCPServer.server_bind(self)
        self.server_name, self.server_port = self.socket.getsockname()[:2]

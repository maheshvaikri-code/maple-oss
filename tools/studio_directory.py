"""Private Studio administrator or organization-scoped SCIM listener."""

from __future__ import annotations

import argparse
import json
import os
import re
import secrets
import ssl
import stat
import sys
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from typing import Any

from maple._http_contract import decode_object, json_length
from tools._studio_custody import Custody
from tools._studio_directory import Conflict, Directory
from tools._studio_evidence import (
    archive,
    reset_recovery,
    rotate,
    verify_archive,
    verify_history,
)
from tools._studio_identity import Admin, enroll, load_identity
from tools._studio_scim import Scim
from tools.management_studio import StudioServer

_MEDIA = "application/scim+json"


class Provisioner(HTTPServer):
    """Serialize local provisioning requests. No browser, policy or admin routes."""

    def __init__(
        self, directory: Directory, org: str, certificate: Path, key: Path
    ) -> None:
        if not any(row["id"] == org for row in directory.snapshot()["organizations"]):
            raise ValueError("Unknown organization")
        info = key.lstat()
        if (
            not stat.S_ISREG(info.st_mode)
            or info.st_uid != os.geteuid()
            or info.st_mode & 0o077
            or info.st_nlink != 1
        ):
            raise ValueError("Use a private TLS key")
        self.tls = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        self.tls.minimum_version = ssl.TLSVersion.TLSv1_2
        self.tls.load_cert_chain(certificate, key)
        self.token = secrets.token_urlsafe(32)
        self.adapter = Scim(directory, org)
        super().__init__(("127.0.0.1", 0), _ProvisionRequest)
        self.origin = f"https://127.0.0.1:{self.server_port}"

    def get_request(self) -> tuple[ssl.SSLSocket, Any]:
        conn, addr = super().get_request()
        conn.settimeout(5)
        return self.tls.wrap_socket(conn, server_side=True), addr


class _ProvisionRequest(BaseHTTPRequestHandler):
    server: Provisioner
    timeout = 5

    def log_message(self, format: str, *args: object) -> None:
        return

    def _reply(self, status: int, body: dict[str, Any]) -> None:
        raw = b"" if status == 204 else json.dumps(body, allow_nan=False).encode()
        self.send_response(status)
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        if status == 401:
            self.send_header("WWW-Authenticate", 'Bearer realm="Studio SCIM"')
        if status == 201:
            self.send_header(
                "Location",
                self.server.origin + self.path.partition("?")[0] + "/" + body["id"],
            )
        if status != 204:
            self.send_header("Content-Type", _MEDIA)
            self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        if raw:
            self.wfile.write(raw)

    def _deny(self, status: int) -> None:
        self._reply(
            status,
            dict(
                schemas=["urn:ietf:params:scim:api:messages:2.0:Error"],
                status=str(status),
            ),
        )

    def _request(self) -> None:
        auth = self.headers.get_all("Authorization", [])
        if (
            self.headers.get_all("Host") != [f"127.0.0.1:{self.server.server_port}"]
            or "Origin" in self.headers
            or len(auth) != 1
            or not secrets.compare_digest(
                auth[0].encode(), ("Bearer " + self.server.token).encode()
            )
        ):
            self._deny(401)
            return
        try:
            if "If-Match" in self.headers or "If-None-Match" in self.headers:
                raise ValueError
            if self.command in ("POST", "PATCH"):
                media = self.headers.get_all("Content-Type", [])
                if len(media) != 1 or not re.fullmatch(
                    r'application/(?:scim\+)?json(?:\s*;\s*charset=(?:utf-8|"utf-8"))?',
                    media[0],
                    re.I | re.ASCII,
                ):
                    self._deny(415)
                    return
                self.headers.replace_header("Content-Type", "application/json")
                size = json_length(self.headers, digits=7)
                if size > 1048576:
                    raise ValueError
                raw = self.rfile.read(size)
                if len(raw) != size:
                    raise ValueError
                body = decode_object(raw, max_depth=10)
            else:
                if (
                    "Transfer-Encoding" in self.headers
                    or "Content-Encoding" in self.headers
                    or self.headers.get_all("Content-Length", []) not in ([], ["0"])
                ):
                    raise ValueError
                body = {}
            status, result = self.server.adapter.handle(self.command, self.path, body)
        except ValueError:
            self._deny(400)
            return
        except Exception:
            self._deny(503)
            return
        self._reply(status, result)

    do_GET = do_POST = do_PATCH = do_DELETE = _request


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tenant", required=True)
    stores = parser.add_mutually_exclusive_group(required=True)
    stores.add_argument("--directory", type=Path)
    stores.add_argument(
        "--shared-directory", type=Path, help="Private PostgreSQL configuration"
    )
    stores.add_argument(
        "--native-directory",
        type=Path,
        help="Dedicated relational PostgreSQL configuration",
    )
    modes = parser.add_subparsers(dest="action", required=True)
    modes.add_parser("init")
    setup = modes.add_parser("enroll")
    setup.add_argument(
        "--emergency-minutes", type=int, choices=range(1, 31), metavar="1–30"
    )
    setup.add_argument("--username", required=True)
    setup.add_argument("--identity", required=True, type=Path)
    modes.add_parser("serve").add_argument("--identity", required=True, type=Path)
    scim = modes.add_parser("scim")
    scim.add_argument("--org", required=True)
    scim.add_argument("--certificate", type=Path, required=True)
    scim.add_argument("--key-file", type=Path, required=True)
    modes.add_parser("prune").add_argument("--days", required=True, type=int)
    for action in ("backup", "recover"):
        modes.add_parser(action).add_argument("--file", type=Path, required=True)
    modes.add_parser("verify")
    modes.add_parser("revoke-admin").add_argument("--username", required=True)
    modes.add_parser("rotate").add_argument("--new-config", required=True, type=Path)
    for action in ("archive", "verify-archive"):
        modes.add_parser(action).add_argument("--file", required=True, type=Path)
    modes.add_parser("verify-history")
    modes.add_parser("reset-recovery").add_argument(
        "--isolated-restored-copy", required=True, action="store_true"
    )
    args = parser.parse_args()
    if not args.native_directory and (
        args.action == "reset-recovery"
        or args.action
        in ("rotate", "archive", "verify-archive", "verify-history", "revoke-admin")
        or getattr(args, "emergency_minutes", None)
    ):
        parser.error("This operation requires --native-directory")
    try:
        directory: Directory
        if args.native_directory:
            if args.action in ("backup", "recover", "verify"):
                parser.error("Use PostgreSQL backup and the native audit commands")
            if args.action == "verify-archive":
                verify_archive(
                    args.native_directory,
                    args.tenant,
                    args.file,
                    input("Independent witness: "),
                )
                return
            native = Custody(
                args.native_directory, args.tenant, create=args.action == "init"
            )
            if args.action == "revoke-admin":
                native.revoke_admin("admin:" + args.username.lower())
                return
            if args.action == "rotate":
                rotate(native, args.new_config)
                return
            if args.action == "archive":
                print(archive(native, args.file))
                return
            if args.action == "reset-recovery":
                reset_recovery(native, input("Independent witness: "))
                return
            if args.action == "verify-history":
                verify_history(native, input("Independent witness: "))
                return
            if args.action == "prune":
                print("Removed users, teams and sessions", native.prune(args.days))
                return
            directory = native
        elif args.shared_directory:
            from tools._studio_shared import SharedDirectory

            if args.action == "recover":
                SharedDirectory.recover(
                    args.shared_directory,
                    args.tenant,
                    args.file,
                    input("Independent checkpoint: "),
                )
                return
            shared = SharedDirectory(
                args.shared_directory, args.tenant, create=args.action == "init"
            )
            if args.action == "backup":
                print(shared.export_backup(args.file))
                return
            if args.action == "verify":
                shared.verify_checkpoint(input("Independent checkpoint: "))
                return
            if args.action == "prune":
                print("Removed users, teams and sessions", shared.prune(args.days))
                return
            directory = shared
        else:
            if args.action in ("prune", "backup", "recover", "verify"):
                parser.error("Maintenance requires --shared-directory")
            directory = Directory(
                args.directory, args.tenant, create=args.action == "init"
            )
        if args.action == "init":
            return
        admin = Admin(directory)
        if args.action == "enroll":
            settings = enroll(
                args.identity,
                args.username,
                args.tenant,
                admin._workspace,
                "admin",
                admin.role,
            )
            if isinstance(directory, Custody):
                directory.register(
                    "admin:" + args.username.lower(),
                    settings,
                    minutes=args.emergency_minutes or 0,
                )
            print("Administrator enrolled. Use a fresh code to sign in.", flush=True)
            return
        if args.action == "serve":
            with StudioServer(
                admin, identity=load_identity(args.identity, admin)
            ) as host:
                print(host.origin, "Directory administration", flush=True)
                host.serve_forever()
        else:
            if not sys.stdout.isatty():
                parser.error(
                    "Start provisioning from a private terminal without redirection."
                )
            with Provisioner(
                directory, args.org, args.certificate, args.key_file
            ) as listener:
                print(
                    listener.origin + "/scim/v2", "Bearer", listener.token, flush=True
                )
                listener.serve_forever()
    except (Conflict, ValueError, OSError, EOFError):
        parser.error(
            "Check directory ownership, tenant, operator or provisioning configuration."
        )
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()

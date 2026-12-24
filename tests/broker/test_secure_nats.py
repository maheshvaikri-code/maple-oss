"""Offline denials and a disposable mTLS broker with real certificate mapping."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Iterator

import pytest

from maple.broker.secure_nats import Link, SecureNats, broker_config
from maple.core.message import Message
from maple.error.types import SecurityError
from maple.security.separation import WORK_PACKAGE, SeparationOfDutiesPolicy

EDGE = Link("alpha", "beta", "work")
BACK = Link("beta", "alpha", "reply")
LINKS = (EDGE, BACK)
INVALID_FIELDS = ({"\ud800": "value"}, {"key": "\udfff"})


def policy() -> SeparationOfDutiesPolicy:
    return SeparationOfDutiesPolicy().allow("alpha", "beta").allow("beta", "alpha")


def peer(name: str, path: Path, url: str = "tls://localhost:4222") -> SecureNats:
    return SecureNats(
        name,
        LINKS,
        policy(),
        url=url,
        ca_file=path / "ca.pem",
        cert_file=path / f"{name}.pem",
        key_file=path / f"{name}.key",
    )


@pytest.mark.parametrize("bad", ["", "x.y", "a\n", "*", ">", "a b", "é", "a" * 65])
def test_link_rejects_subject_injection(bad: str) -> None:
    with pytest.raises(ValueError):
        Link("alpha", bad, "work")
    with pytest.raises(ValueError):
        Link("alpha", "beta", bad)


@pytest.mark.parametrize(
    "url",
    [
        "nats://localhost:4222",
        "tls://user@localhost:4222",
        "tls://host:4222?x",
        "tls://host:0",
    ],
)
def test_no_plaintext_or_inline_credentials(url: str, tmp_path: Path) -> None:
    with pytest.raises(ValueError):
        peer("alpha", tmp_path, url)


@pytest.mark.asyncio
async def test_offline_denials_before_publish(tmp_path: Path) -> None:
    sender = peer("alpha", tmp_path)
    msg = Message("PING", sender="alpha", receiver="beta")
    for rejected in [
        msg,
        msg.with_link("reply"),
        msg.with_receiver("other").with_link("work"),
        Message("PING", sender="beta", receiver="alpha").with_link("reply"),
        Message(WORK_PACKAGE, sender="alpha", receiver="beta").with_link("work"),
    ]:
        with pytest.raises(SecurityError):
            await sender.send(rejected)
    with pytest.raises(SecurityError):
        await sender.receive(EDGE)
    with pytest.raises(RuntimeError):
        await sender.send(msg.with_link("work"))


@pytest.mark.parametrize("field", INVALID_FIELDS)
@pytest.mark.asyncio
async def test_unpaired_surrogate_rejected_before_publish(
    tmp_path: Path, field: dict[str, str]
) -> None:
    msg = Message(
        "PING", sender="alpha", receiver="beta", metadata={"nested": [field]}
    ).with_link("work")
    with pytest.raises(SecurityError, match="Malformed secure envelope"):
        await peer("alpha", tmp_path).send(msg)


def test_one_way_acls_explicitly_deny_reverse(tmp_path: Path) -> None:
    cfg = json.loads(
        broker_config(
            [EDGE],
            host="127.0.0.1",
            port=4222,
            ca_file=tmp_path / "ca.pem",
            cert_file=tmp_path / "server.pem",
            key_file=tmp_path / "server.key",
        )
    )
    alpha, beta = cfg["authorization"]["users"]
    assert alpha["permissions"] == {
        "publish": {"allow": [EDGE.subject]},
        "subscribe": {"deny": [">"]},
    }
    assert beta["permissions"] == {
        "subscribe": {"allow": [EDGE.subject]},
        "publish": {"deny": [">"]},
    }


def issue_certs(path: Path) -> None:
    from datetime import datetime, timedelta, timezone
    from ipaddress import ip_address

    from cryptography import x509
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import ec
    from cryptography.x509.oid import NameOID

    ca_key = ec.generate_private_key(ec.SECP256R1())
    issuer = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "ca")])
    now = datetime.now(timezone.utc)
    for name in ["ca", "server", "alpha", "beta", "unknown"]:
        key = ca_key if name == "ca" else ec.generate_private_key(ec.SECP256R1())
        builder = (
            x509.CertificateBuilder()
            .subject_name(x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, name)]))
            .issuer_name(issuer)
            .public_key(key.public_key())
            .serial_number(x509.random_serial_number())
            .not_valid_before(now - timedelta(minutes=1))
            .not_valid_after(now + timedelta(hours=1))
            .add_extension(
                x509.BasicConstraints(ca=name == "ca", path_length=None), critical=True
            )
        )
        if name == "ca":
            builder = builder.add_extension(
                x509.SubjectKeyIdentifier.from_public_key(ca_key.public_key()),
                critical=False,
            ).add_extension(
                x509.KeyUsage(
                    False, False, False, False, False, True, True, False, False
                ),
                critical=True,
            )
        else:
            builder = builder.add_extension(
                x509.AuthorityKeyIdentifier.from_issuer_public_key(ca_key.public_key()),
                critical=False,
            )
        if name == "server":
            builder = builder.add_extension(
                x509.SubjectAlternativeName([x509.IPAddress(ip_address("127.0.0.1"))]),
                critical=False,
            )
        cert = builder.sign(ca_key, hashes.SHA256())
        (path / f"{name}.pem").write_bytes(
            cert.public_bytes(serialization.Encoding.PEM)
        )
        if name != "ca":
            (path / f"{name}.key").write_bytes(
                key.private_bytes(
                    serialization.Encoding.PEM,
                    serialization.PrivateFormat.PKCS8,
                    serialization.NoEncryption(),
                )
            )


@pytest.fixture
def secure_url(tmp_path: Path) -> Iterator[str]:
    import shutil
    import socket
    import subprocess
    from threading import Timer

    server = shutil.which("nats-server")
    if not server:
        pytest.skip("Put nats-server with handshake_first support on PATH")
    issue_certs(tmp_path)
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
    config = tmp_path / "server.conf"
    config.write_text(
        broker_config(
            LINKS,
            host="127.0.0.1",
            port=port,
            ca_file=tmp_path / "ca.pem",
            cert_file=tmp_path / "server.pem",
            key_file=tmp_path / "server.key",
        )
    )
    with subprocess.Popen([server, "-c", str(config)], stderr=subprocess.PIPE) as proc:
        startup = Timer(5, proc.terminate)
        startup.start()
        try:
            assert proc.stderr
            for line in proc.stderr:
                if b"Server is ready" in line:
                    break
                if b"error" in line.lower() or b"nats-server:" in line:
                    pytest.fail(line.decode())
            else:
                pytest.fail("NATS terminated during startup")
            startup.cancel()
            yield f"tls://127.0.0.1:{port}"
        finally:
            startup.cancel()
            proc.terminate()
            proc.wait(timeout=5)


@pytest.mark.nats
@pytest.mark.asyncio
async def test_authenticated_round_trip_and_hostile_frames(
    secure_url: str, tmp_path: Path
) -> None:
    import asyncio
    import ssl

    import nats

    async with peer("alpha", tmp_path, secure_url) as a, peer(
        "beta", tmp_path, secure_url
    ) as b:
        msg = Message(
            "PING",
            sender="alpha",
            receiver="beta",
            metadata={"trace": "opaque", "nested": [{"🍁": "🚀"}]},
        ).with_link("work")
        await a.send(msg)
        assert (await b.receive(EDGE)).to_dict() == msg.to_dict()
        reply = Message("PONG", sender="beta", receiver="alpha").with_link("reply")
        await b.send(reply)
        assert (await a.receive(BACK)).to_dict() == reply.to_dict()

        ctx = ssl.create_default_context(cafile=str(tmp_path / "ca.pem"))
        ctx.load_cert_chain(tmp_path / "alpha.pem", tmp_path / "alpha.key")
        errors: asyncio.Queue[Exception] = asyncio.Queue()
        raw = await nats.connect(
            secure_url,
            tls=ctx,
            tls_handshake_first=True,
            allow_reconnect=False,
            error_cb=errors.put,
        )
        try:
            await raw.publish(BACK.subject, reply.to_json().encode())
            await raw.subscribe(EDGE.subject)
            await raw.flush()
            for _ in range(2):
                assert (
                    "permissions violation"
                    in str(await asyncio.wait_for(errors.get(), 2)).lower()
                )
            frames = [
                b"[]",
                b"{",
                b'{"header":1,"header":{}}',
                msg.with_link("wrong").to_json().encode(),
                msg.with_receiver("other").to_json().encode(),
                Message("PING", sender="other", receiver="beta")
                .with_link("work")
                .to_json()
                .encode(),
                Message(WORK_PACKAGE, sender="alpha", receiver="beta")
                .with_link("work")
                .to_json()
                .encode(),
            ]
            for name, value in [
                ("messageType", None),
                ("messageId", []),
                ("priority", 1),
                ("timestamp", ["bad"]),
                ("sender", {"a": 1}),
                ("receiver", False),
            ]:
                invalid = msg.to_dict()
                invalid["header"][name] = value
                frames.append(json.dumps(invalid).encode())
            for field in INVALID_FIELDS:
                invalid = msg.to_dict()
                invalid["payload"] = {"nested": [field]}
                frames.append(json.dumps(invalid).encode())
            for frame in frames:
                await raw.publish(EDGE.subject, frame)
            await raw.publish(EDGE.subject, msg.to_json().encode())
            await raw.flush()
            for _ in frames:
                with pytest.raises(SecurityError):
                    await b.receive(EDGE)
            assert (await b.receive(EDGE)).to_dict() == msg.to_dict()
        finally:
            await raw.close()


@pytest.mark.asyncio
async def test_limits_and_invalid_fields(tmp_path: Path) -> None:
    sender = peer("alpha", tmp_path)
    nested: dict[str, object] = {}
    for _ in range(70):
        nested = {"item": nested}
    for invalid in (
        nested,
        {"oversize": "x" * 262144},
        {"bad": float("nan")},
        {"bad": object()},
    ):
        msg = Message(
            "PING", sender="alpha", receiver="beta", metadata=invalid
        ).with_link("work")
        with pytest.raises(SecurityError):
            await sender.send(msg)


@pytest.mark.nats
@pytest.mark.asyncio
async def test_wrong_identity_and_unlisted_certificate(
    secure_url: str, tmp_path: Path
) -> None:
    import nats

    for name, error in [("beta", SecurityError), ("unknown", nats.errors.Error)]:
        channel = SecureNats(
            name,
            [Link(name, "other", "work")],
            policy(),
            url=secure_url,
            ca_file=tmp_path / "ca.pem",
            cert_file=tmp_path / "unknown.pem",
            key_file=tmp_path / "unknown.key",
        )
        with pytest.raises(error):
            async with channel:
                pytest.fail("Identity accepted")


@pytest.mark.nats
@pytest.mark.asyncio
async def test_missing_handshake_support_refused(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    from nats.aio.client import Client

    async def legacy_connect(self: Client) -> None:
        pytest.fail("Legacy driver called")

    monkeypatch.setattr(Client, "connect", legacy_connect)
    with pytest.raises(SecurityError, match="tls_handshake_first"):
        async with peer("alpha", tmp_path):
            pytest.fail("Legacy driver accepted")

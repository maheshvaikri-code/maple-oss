"""Supervised text agent for an explicitly pinned OpenAI-compatible service."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import signal
import sys
from pathlib import Path
from threading import Event
from typing import Any
from urllib.parse import urlsplit

from maple.agents import Quota, agent
from maple.durable import Database, DurableError
from maple.llm import LLMConfig
from maple.llm.openai_provider import OpenAIProvider
from maple.observe import Ledger
from maple.operations.quota import QuotaError
from tools._production_bindings import Bindings
from tools._production_manifest import load
from tools._production_provider import Admission
from tools._production_service import worker

_INSTRUCTIONS = "Answer the request in plain text. Do not perform external actions."
_TOKENS = 1024


def manifest(
    tenant: str, workspace: str, version: str, endpoint: str, model: str
) -> dict[str, Any]:
    url = urlsplit(endpoint)
    if (
        not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}", tenant)
        or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,99}", workspace)
        or not re.fullmatch(r"[A-Za-z0-9_.-]{1,79}", version)
        or not url.hostname
        or url.scheme != "https"
        and not (url.scheme == "http" and url.hostname == "127.0.0.1")
        or not re.fullmatch(r"[a-zA-Z0-9.-]+(?::[0-9]{1,5})?", url.netloc)
        or not re.fullmatch(r"[a-zA-Z0-9_./-]*", url.path)
        or url.query
        or url.fragment
        or not endpoint.isascii()
        or not endpoint.isprintable()
        or url.port == 0
        or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.:/-]{0,127}", model)
    ):
        raise ValueError
    settings = ["text-agent-1", tenant, endpoint, model, _INSTRUCTIONS, _TOKENS]
    implementation = (
        "agent:" + hashlib.sha256(json.dumps(settings).encode()).hexdigest()
    )
    document = dict(
        graph=dict(
            version=1,
            name="answer",
            entry="measure",
            inputs=["question"],
            state={"question": "string", "answer": "string", "size": "integer"},
            nodes={
                "measure": {"next": "respond", "writes": ["size"]},
                "respond": {"next": "__end__", "writes": ["answer"]},
            },
            required_stages=["node.enter"],
        ),
        effects=["respond"],
        positions={"respond": [160, 80]},
        policy=dict(
            schema=1,
            tenant="studio",
            revision="v1",
            stages=["node.enter"],
            rules=[
                dict(
                    id="blank",
                    stage="node.enter",
                    target="respond",
                    effect="deny",
                    when=dict(key="size", op="eq", value=0),
                ),
                dict(
                    id="oversize",
                    stage="node.enter",
                    target="respond",
                    effect="deny",
                    when=dict(key="size", op="gt", value=4096),
                ),
            ],
        ),
    )
    return dict(
        schema=1,
        tenant=tenant,
        workspace=workspace,
        deployments=[
            dict(version=version, implementation=implementation, document=document)
        ],
    )


def run(
    path: Path,
    capability: str,
    endpoint: str,
    model: str,
    root: Path,
    agent_id: str,
    limit: int,
    stop: Event,
) -> None:
    bundle = load(path)
    item = bundle.select(capability)
    release = manifest(
        bundle.tenant, bundle.workspace, capability.split("@")[1], endpoint, model
    )["deployments"][0]
    from maple.durable.graph_runtime import Deployment

    expected = Deployment(workspace=bundle.workspace, **release)
    if item.plan.fingerprint != expected.plan.fingerprint:
        raise DurableError("PLAN_MISMATCH")
    admission = Admission(root, bundle.tenant, stop)
    if limit < _TOKENS:
        raise ValueError
    quota = Quota(root / "quota.db", {"tenant": limit})
    ledger = Ledger(root / "observe.db", bundle.tenant)
    service = Bindings(item, bundle.tenant, expected.implementation, ledger)
    provider = OpenAIProvider(
        LLMConfig(
            provider="openai",
            model=model,
            api_key="set-by-request-hook",
            api_base=endpoint,
            timeout=15,
            temperature=0,
            max_tokens=_TOKENS,
        )
    )
    if not provider.client:
        raise ValueError
    import openai

    provider.client.close()
    if not hasattr(openai, "DefaultHttpxClient"):
        raise ValueError
    provider.client = openai.OpenAI(
        api_key="set-by-request-hook",
        base_url=endpoint,
        timeout=15,
        max_retries=0,
        http_client=openai.DefaultHttpxClient(
            follow_redirects=False,
            trust_env=False,
            event_hooks={"request": [admission.authorize]},
        ),
    )
    responder = agent(
        "responder",
        model=provider,
        tenant=bundle.tenant,
        quota=quota,
        instructions=_INSTRUCTIONS,
        max_tokens=_TOKENS,
        max_steps=1,
    )
    callback = service.agent("respond", responder, "question", "answer")
    try:
        db = Database.from_env()
        while not stop.is_set():
            worker(
                db,
                item,
                agent_id,
                {
                    "measure": lambda ctx: {
                        "size": (
                            len(ctx.state["question"].encode())
                            if ctx.state["question"].strip()
                            else 0
                        )
                    },
                    "respond": admission.guard(callback),
                },
                admission,
                lease=60,
            )
            if not admission.resume():
                break
    finally:
        provider.client.close()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--endpoint", required=True)
    parser.add_argument("--model", required=True)
    subs = parser.add_subparsers(dest="action", required=True)
    build = subs.add_parser(
        "manifest",
        help="Write a release manifest to stdout without making a connection",
    )
    for name in ("tenant", "workspace", "version"):
        build.add_argument(name)
    serve = subs.add_parser("serve")
    serve.add_argument("path", type=Path)
    serve.add_argument("capability")
    serve.add_argument("private_directory", type=Path)
    serve.add_argument("agent_id")
    serve.add_argument(
        "--tokens-per-minute",
        required=True,
        type=int,
        help="Reserves 1024 per attempt. Provider charges can exceed this.",
    )
    args = parser.parse_args()
    try:
        if args.action == "manifest":
            print(
                json.dumps(
                    manifest(
                        args.tenant,
                        args.workspace,
                        args.version,
                        args.endpoint,
                        args.model,
                    )
                )
            )
        else:
            stop = Event()
            for sig in (signal.SIGINT, signal.SIGTERM):
                signal.signal(sig, lambda *_: stop.set())
            run(
                args.path,
                args.capability,
                args.endpoint,
                args.model,
                args.private_directory,
                args.agent_id,
                args.tokens_per_minute,
                stop,
            )
        return 0
    except DurableError as exc:
        print(exc.code, file=sys.stderr)
    except (ValueError, KeyError, OSError, QuotaError):
        print(
            "Check the worker configuration and private state directory.",
            file=sys.stderr,
        )
    return 1


if __name__ == "__main__":
    raise SystemExit(main())

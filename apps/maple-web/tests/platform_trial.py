"""Run only with dedicated test principals and empty test workspaces."""

import json
import os
import subprocess
from dataclasses import replace
from threading import Thread

from gateway import platform_server
from web_sessions import Sessions

from maple.durable import Database, DurableClient

if os.environ.get("MAPLE_PLATFORM_TRIAL") != "1":
    raise SystemExit("Requires explicit disposable trial configuration")

base = Database.from_env()
sessions = Sessions("trial")


def issue(user: str, tenant: str, role: str = "submitter") -> str:
    db = replace(base, user=user, password=os.getenv("TRIAL_" + user.upper()))
    return sessions.issue(DurableClient(db, tenant), role)


tokens = dict(
    alpha=issue("alpha", "north"),
    reader=issue("alpha", "north", "reader"),
    peer=issue("peer", "north"),
    peer_reader=issue("peer", "north", "reader"),
    beta_reader=issue("beta", "south", "reader"),
    beta=issue("beta", "south"),
)

with platform_server(sessions, port=0) as server:
    thread = Thread(target=server.serve_forever)
    thread.start()
    try:
        env = {
            k: v
            for k, v in os.environ.items()
            if not k.startswith(("TRIAL_", "MAPLE_PG_"))
        }
        env.update(
            {
                k: v
                for k, v in os.environ.items()
                if k.startswith("MAPLE_PG_")
                and k not in ("MAPLE_PG_USER", "MAPLE_PG_PASSWORD")
            }
        )
        env["MAPLE_PG_USER"] = "runner"
        if "TRIAL_RUNNER" in os.environ:
            env["MAPLE_PG_PASSWORD"] = os.environ["TRIAL_RUNNER"]
        subprocess.run(
            ["node", "tests/platform.mjs"],
            env=env,
            check=True,
            timeout=90,
            input=json.dumps(dict(tokens=tokens, port=server.server_port)),
            text=True,
        )
    finally:
        server.shutdown()
        thread.join()

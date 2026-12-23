# Copyright (C) 2025 Mahesh Vaijainthymala Krishnamoorthy
# (Mahesh Vaikri)
#
# This file is part of MAPLE - Multi Agent Protocol Language Engine.
#
# MAPLE - Multi Agent Protocol Language Engine is free software: you can
# redistribute it and/or modify it under the terms of the GNU Affero General
# Public License as published by the Free Software Foundation, either version 3
# of the License, or (at your option) any later version.
# MAPLE - Multi Agent Protocol Language Engine is distributed in the hope that
# it will be useful, but WITHOUT ANY WARRANTY; without even the implied warranty
# of MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE. See the GNU Affero
# General Public License for more details. You should have received a copy of
# the GNU Affero General Public License along with MAPLE - Multi Agent Protocol
# Language Engine. If not, see <https://www.gnu.org/licenses/>.
"""Run in separate terminals with the same MAPLE_NATS_URL and trusted peers.

    python -m examples.distributed_agents worker
    python -m examples.distributed_agents requester

Use the same unique --worker-id in both terminals on shared brokers.
Core NATS does not replay lost requests. A timeout does not prove non-delivery.
"""

import argparse
import os
import uuid

from maple import Agent, Config, Message
from maple.core.types import AgentID


def _request(agent: Agent, worker_id: str) -> None:
    message = Message("ECHO", receiver=worker_id, payload={"text": "Hello, MAPLE!"})
    result = agent.request(message, timeout="8s")
    if result.is_err():
        raise SystemExit(f"Request failed: {result.unwrap_err()['errorType']}")

    reply = result.unwrap()
    if (
        reply.sender != worker_id
        or reply.receiver != agent.agent_id
        or reply.metadata.get("correlationId") != message.metadata["correlationId"]
        or reply.message_type != "ECHO_REPLY"
        or reply.payload != message.payload
    ):
        raise SystemExit("Unexpected echo reply")
    print(f"{reply.sender} replied: {reply.payload['text']}")


def main() -> None:
    """Start an echo worker or request one reply from it."""
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("role", choices=("worker", "requester"))
    parser.add_argument("--worker-id", default="echo-worker", type=AgentID)
    args = parser.parse_args()
    url = os.environ.get("MAPLE_NATS_URL", "nats://127.0.0.1:4222")
    if not url.lower().startswith("nats://"):
        parser.error("MAPLE_NATS_URL must start with nats://")

    worker_id = str(args.worker_id)
    is_worker = args.role == "worker"
    agent_id = worker_id if is_worker else f"caller-{uuid.uuid4().hex}"
    agent = Agent(Config(agent_id=agent_id, broker_url=url))
    if is_worker:

        @agent.handler("ECHO")
        def echo(message: Message) -> Message:
            return Message("ECHO_REPLY", payload=message.payload)

    agent.start()
    try:
        if is_worker:
            input(f"{worker_id} ready. Press Enter to stop.\n")
        else:
            _request(agent, worker_id)
    finally:
        agent.stop()


if __name__ == "__main__":
    main()

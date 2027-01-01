"""Host-only mappings for reviewed effect nodes, never resolved from browser data."""

from __future__ import annotations

import hashlib
import json
from time import monotonic_ns, time_ns
from typing import Callable, Mapping
from uuid import uuid4

from maple.agents import Agent
from maple.autonomy.workflow import NodeHandler, WorkflowContext
from maple.connect import Gateway
from maple.durable.graph_runtime import Deployment
from maple.observe import Event, Ledger


class Bindings:
    """Pin the host implementation and tenant before registering the worker."""

    def __init__(
        self, deployment: Deployment, tenant: str, implementation: str, ledger: Ledger
    ):
        if implementation != deployment.implementation or tenant != ledger.tenant:
            raise ValueError("Wrong service binding")
        self._deployment = deployment
        self._tenant = tenant
        self._ledger = ledger

    def _effect(
        self,
        node: str,
        inputs: set[str],
        output: str,
        kind: str,
        call: Callable[[WorkflowContext, str], object],
    ) -> NodeHandler:
        graph = self._deployment.document["graph"]
        if (
            node not in self._deployment.plan.effects
            or graph["nodes"][node].get("writes") != [output]
            or not inputs.issubset(graph["state"])
            or graph["state"][output] != "string"
        ):
            raise ValueError("Expected a declared effect with one string output")

        def invoke(ctx: WorkflowContext) -> dict[str, str]:
            if (
                ctx.node_name != node
                or not ctx.execution_key
                or not inputs.issubset(ctx.state)
            ):
                raise ValueError("Missing execution identity or inputs")
            start = monotonic_ns()
            trace = hashlib.sha256(
                (self._deployment.workspace + "\0" + ctx.run_id).encode()
            ).hexdigest()
            # Any ambiguous failure after dispatch remains an uncertain effect.
            # Do not retry a provider on a telemetry or response failure.
            failed = False
            try:
                key = hashlib.sha256(
                    json.dumps(
                        [self._tenant, self._deployment.workspace, ctx.execution_key]
                    ).encode()
                ).hexdigest()
                result = call(ctx, key)
                if type(result) is not str:
                    raise ValueError
            except Exception:
                failed = True
            self._ledger.append(
                [
                    Event(
                        self._tenant,
                        "production",
                        uuid4().hex,
                        trace,
                        time_ns() // 1000000,
                        kind,
                        "error" if failed else "ok",
                        node,
                        duration_ms=(monotonic_ns() - start) // 1000000,
                        workflow=graph["name"],
                    )
                ]
            )
            if failed or not isinstance(result, str):
                raise ValueError("Service effect unavailable")
            return {output: result}

        return invoke

    def agent(self, node: str, agent: Agent, source: str, output: str) -> NodeHandler:
        """Use a host-created MAPLE agent with its own policy, provider and quota."""
        return self._effect(
            node,
            {source},
            output,
            "agent",
            lambda ctx, _: agent.run(str(ctx.state[source])).output,
        )

    def connector(
        self,
        node: str,
        gateway: Gateway,
        actor: str,
        operation: str,
        arguments: Mapping[str, str],
        output: str,
        *,
        key_field: str,
    ) -> NodeHandler:
        """The adapter must honor the supplied execution key for idempotent writes."""
        fields = dict(arguments)
        allowed = {
            op.name: set(op.fields) for op in gateway.search(self._tenant, actor)
        }
        if key_field in fields or allowed.get(operation) != set(fields) | {key_field}:
            raise ValueError("Connector grant or argument mismatch")

        def dispatch(ctx: WorkflowContext, key: str) -> object:
            values = {name: str(ctx.state[source]) for name, source in fields.items()}
            values[key_field] = key
            return gateway.call(self._tenant, actor, operation, values)

        return self._effect(node, set(fields.values()), output, "tool", dispatch)

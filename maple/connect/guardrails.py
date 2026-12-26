# MAPLE creator: Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)

"""Bind trusted host operations to Core tools and workflow nodes."""

from typing import Any, Dict, Tuple

from ..autonomy.graph import _NAME as _GRAPH_NAME
from ..autonomy.tools import Tool
from ..autonomy.workflow import NodeHandler, WorkflowContext
from .contract import ConnectError
from .gateway import _NAME, Gateway, _matches

__all__ = ["extension_tool", "graph_node"]


def extension_tool(gateway: Gateway, *, tenant: str, actor: str, name: str) -> Tool:
    """Return a guarded tool for one granted extension or raise ConnectError."""
    if type(gateway) is not Gateway or gateway._guardrails is None:
        raise ConnectError("denied")
    if not _matches(_NAME, name):
        raise ConnectError("invalid")
    result = gateway.registry(tenant, actor).get(name)
    if result.is_err():
        raise ConnectError("denied")
    return result.unwrap()


def graph_node(
    gateway: Gateway,
    *,
    tenant: str,
    actor: str,
    name: str,
    fields: Tuple[str, ...],
    output: str,
) -> NodeHandler:
    """Read the operation's exact fields and write its result under output.

    Use a scalar result matching the graph schema. Declare effects explicitly
    in distributed plans. A ConnectError may follow a completed operation.
    """
    tool = extension_tool(gateway, tenant=tenant, actor=actor, name=name)
    if (
        type(fields) is not tuple
        or any(type(key) is not str for key in fields)
        or sorted(fields) != sorted(tool.parameters["required"])
        or not _matches(_GRAPH_NAME, output)
        or any(not _matches(_GRAPH_NAME, key) for key in fields)
    ):
        raise ConnectError("invalid")

    def invoke(context: WorkflowContext) -> Dict[str, Any]:
        if any(key not in context.state for key in fields):
            raise ConnectError("invalid")
        args = {key: context.state[key] for key in fields}
        return {output: gateway.call(tenant, actor, name, args)}

    return invoke

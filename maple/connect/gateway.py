# Copyright (C) 2025 Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)
"""Host-owned Connect policy and Core tool bindings."""

import inspect
import json
import re
from dataclasses import replace
from typing import Any, Callable, Dict, Iterable, List, Optional, Pattern, Tuple
from uuid import uuid4

from ..autonomy.execution import CancellationToken
from ..autonomy.guardrails import Decision, Guardrails
from ..autonomy.tools import Tool, ToolRegistry
from ..core.result import Result
from .contract import ConnectError, Operation

__all__ = ["Gateway"]

_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}")
_FIELD = re.compile(r"[a-z][a-z0-9_]{0,63}")
_NAME = re.compile(rf"{_FIELD.pattern}\.{_FIELD.pattern}")
_MAX_VALUE = 1024
_MAX_RESULT = 64 * 1024
_Grant = Tuple[str, str, str]


def _matches(pattern: Pattern[str], value: object) -> bool:
    return type(value) is str and pattern.fullmatch(value) is not None


def _principal(tenant: str, actor: str) -> None:
    if not _matches(_ID, tenant) or not _matches(_ID, actor):
        raise ConnectError("invalid")


def _validate(op: Operation) -> None:
    if (
        type(op) is not Operation
        or not _matches(_NAME, op.name)
        or type(op.description) is not str
        or not op.description.strip()
        or type(op.approval) is not bool
        or not callable(op.handler)
        or (op.credential is not None and not _matches(_ID, op.credential))
        or type(op.fields) is not tuple
        or any(
            not _matches(_FIELD, key) or key in {"self", "cancellation"}
            for key in op.fields
        )
        or len(set(op.fields)) != len(op.fields)
    ):
        raise ConnectError("invalid")


def _metadata_only(arguments: Dict[str, str], secret: Optional[str]) -> None:
    raise ConnectError("denied")


def _snapshot(value: Any, secret: Optional[str]) -> Any:
    # Bound serialization even for deeply shared containers. Return a detached
    # result so a handler cannot mutate it after the credential check.
    encoder = json.JSONEncoder(
        allow_nan=False, ensure_ascii=False, separators=(",", ":")
    )
    data = bytearray()
    for chunk in encoder.iterencode(value):
        if len(chunk) > _MAX_RESULT:
            raise ValueError
        data.extend(chunk.encode("utf-8"))
        if len(data) > _MAX_RESULT:
            raise ValueError
    text = data.decode("utf-8")
    if secret and (secret in text or encoder.encode(secret)[1:-1] in text):
        raise ValueError
    return json.loads(text)


class _ScopedRegistry(ToolRegistry):
    """Validate a detached snapshot before Core expands arguments into keywords."""

    @staticmethod
    def _safe(name: str, arguments: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        if not _matches(_NAME, name) or type(arguments) is not dict:
            return None
        data = arguments.copy()
        if any(
            not _matches(_FIELD, key) or key in {"self", "cancellation"} for key in data
        ):
            return None
        return data

    def execute(
        self,
        name: str,
        arguments: Dict[str, Any],
        *,
        cancellation: Optional[CancellationToken] = None,
    ) -> Result[Any, Dict[str, Any]]:
        data = self._safe(name, arguments)
        if data is None:
            return Result.err(
                {"errorType": "CONNECT_INVALID", "message": "Invalid tool call."}
            )
        return super().execute(name, data, cancellation=cancellation)

    async def execute_async(
        self,
        name: str,
        arguments: Dict[str, Any],
        *,
        cancellation: Optional[CancellationToken] = None,
    ) -> Result[Any, Dict[str, Any]]:
        data = self._safe(name, arguments)
        if data is None:
            return Result.err(
                {"errorType": "CONNECT_INVALID", "message": "Invalid tool call."}
            )
        return await super().execute_async(name, data, cancellation=cancellation)


class Gateway:
    """Exact grants with per-call confirmation, resolution and audit.

    Supply synchronous, thread-safe callbacks. Audit must persist each event
    and return None or raise. The host authenticates both principal identifiers.
    Optional tenant guardrails apply to arguments before dispatch and to
    detached JSON after dispatch. A denied result does not undo the effect.
    """

    def __init__(
        self,
        operations: Iterable[Operation],
        grants: Iterable[_Grant],
        *,
        audit: Callable[[str, str, str, str, str], object],
        approve: Optional[Callable[[str, str, str, Dict[str, str]], bool]] = None,
        resolve: Optional[Callable[[str, str], str]] = None,
        guardrails: Optional[Guardrails] = None,
    ) -> None:
        if guardrails is not None and type(guardrails) is not Guardrails:
            raise ConnectError("invalid")
        self._guardrails = guardrails
        self._audit = audit
        self._approve = approve
        self._resolve = resolve
        self._operations: Dict[str, Operation] = {}
        for op in operations:
            _validate(op)
            if op.name in self._operations:
                raise ConnectError("invalid")
            self._operations[op.name] = op
        allowed = set()
        for grant in grants:
            if type(grant) is not tuple or len(grant) != 3:
                raise ConnectError("invalid")
            tenant, actor, name = grant
            _principal(tenant, actor)
            if not _matches(_NAME, name) or name not in self._operations:
                raise ConnectError("invalid")
            allowed.add(grant)
        self._grants = frozenset(allowed)

    def search(self, tenant: str, actor: str, query: str = "") -> List[Operation]:
        """Return granted metadata sorted by name, without credentials or execution."""
        _principal(tenant, actor)
        if type(query) is not str or len(query) > _MAX_VALUE:
            raise ConnectError("invalid")
        if self._guardrails is not None and tenant != self._guardrails.tenant:
            return []
        needle = query.casefold()
        return [
            replace(op, handler=_metadata_only, credential=None)
            for name, op in sorted(self._operations.items())
            if (tenant, actor, name) in self._grants
            and (needle in name or needle in op.description.casefold())
        ]

    def _record(self, grant: _Grant, event: str, request_id: str) -> None:
        try:
            result = self._audit(*grant, event, request_id)
        except Exception:
            # Drop the sink's exception chain, which may contain private data.
            result = False
        if inspect.iscoroutine(result):
            result.close()
        if result is not None:
            raise ConnectError("audit_unavailable")

    def call(
        self, tenant: str, actor: str, name: str, arguments: Dict[str, str]
    ) -> Any:
        """Dispatch once or raise ConnectError. Never retry an uncertain outcome."""
        _principal(tenant, actor)
        if not _matches(_NAME, name):
            raise ConnectError("invalid")
        return self._run((tenant, actor, name), arguments, str(uuid4()))

    def _run(self, grant: _Grant, arguments: Dict[str, str], request_id: str) -> Any:
        self._record(grant, "start", request_id)
        try:
            event, output = self._dispatch(grant, arguments)
        except Exception:
            # Never forward callback exceptions, even a plugin's ConnectError.
            event, output = "failed", None
        self._record(grant, event, request_id)
        if event != "success":
            raise ConnectError(event)
        return output

    def _dispatch(self, grant: _Grant, arguments: Dict[str, str]) -> Tuple[str, Any]:
        if grant not in self._grants:
            return "denied", None
        op = self._operations[grant[2]]
        if type(arguments) is not dict or len(arguments) != len(op.fields):
            return "invalid", None
        args = arguments.copy()
        if (
            any(type(k) is not str for k in args)
            or args.keys() != set(op.fields)
            or any(
                type(v) is not str
                or not 0 < len(v) <= _MAX_VALUE
                or re.search(r"[\ud800-\udfff]", v)
                for v in args.values()
            )
        ):
            return "invalid", None
        return self._execute(grant, op, args)

    def _allows(self, grant: _Grant, stage: str, value: Any) -> bool:
        guard = self._guardrails
        if guard is None:
            return True
        if grant[0] != guard.tenant:
            return False
        decision = guard.check(stage, grant[2], value)
        reason = "clear" if stage in guard.policy.stages else "unbound"
        return type(decision) is Decision and decision == Decision(
            guard.policy.revision, "allow", reason
        )

    def _execute(
        self, grant: _Grant, op: Operation, args: Dict[str, str]
    ) -> Tuple[str, Any]:
        if not self._allows(grant, "tool.before", args.copy()):
            return "denied", None
        if op.approval and (
            self._approve is None
            or self._approve(*grant, args.copy()) is not True
            or not self._allows(grant, "tool.before", args.copy())
        ):
            return "denied", None
        secret = None
        if op.credential is not None:
            if self._resolve is None:
                return "failed", None
            secret = self._resolve(grant[0], op.credential)
            if type(secret) is not str or not secret:
                return "failed", None
            if not self._allows(grant, "tool.before", args.copy()):
                return "denied", None
        output = _snapshot(op.handler(args, secret), secret)
        # Keep even a mutating host projector away from the checked output.
        if self._guardrails is not None and not self._allows(
            grant, "tool.after", _snapshot(output, None)
        ):
            return "denied", None
        return "success", output

    def _handler(self, grant: _Grant) -> Callable[..., Result[Any, Dict[str, Any]]]:
        def invoke(**arguments: str) -> Result[Any, Dict[str, Any]]:
            try:
                return Result.ok(self.call(*grant, arguments))
            except ConnectError as error:
                return Result.err(
                    {
                        "errorType": "CONNECT_" + error.code.upper(),
                        "message": "Connect request failed.",
                    }
                )

        return invoke

    def registry(self, tenant: str, actor: str) -> ToolRegistry:
        """Build a fresh Core registry whose handlers recheck policy on every call."""
        registry = _ScopedRegistry()
        for op in self.search(tenant, actor):
            registry.register(
                Tool(
                    name=op.name,
                    description=op.description,
                    parameters={
                        "type": "object",
                        "properties": {
                            key: {
                                "type": "string",
                                "minLength": 1,
                                "maxLength": _MAX_VALUE,
                            }
                            for key in op.fields
                        },
                        "required": list(op.fields),
                        "additionalProperties": False,
                    },
                    handler=self._handler((tenant, actor, op.name)),
                    requires_approval=op.approval,
                )
            )
        return registry

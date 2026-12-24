# Copyright (C) 2025 Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)

"""Re-export shim: bounded execution primitives now live in ``maple.core``.

The implementation moved to :mod:`maple.core.execution` so that
``maple.task_management.worker`` could stop importing upward into
``maple.autonomy``, which closed a module-level import cycle (ADR-158).

This module is kept so every published import path — ``from maple.autonomy
.execution import ...`` and ``from maple import ...`` — keeps working
unchanged. Prefer :mod:`maple.core.execution` in new code.
"""

from ..core.execution import (
    CancellationToken,
    ExecutionExecutor,
    ExecutionPolicy,
    TrustedLocalExecutor,
)

__all__ = [
    "CancellationToken",
    "ExecutionExecutor",
    "ExecutionPolicy",
    "TrustedLocalExecutor",
]

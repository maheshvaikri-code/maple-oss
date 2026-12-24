# Copyright (C) 2025 Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)

# maple/adapters/__init__.py
# Creator: Mahesh Vaikri

"""
MAPLE Adapters - Integration with external platforms and protocols.
"""

# Optional HTTP-based A2A integration is available through the ``adapters``
# extra.  Keep integrations opt-in so the core package remains lightweight.

# S2.dev durable streaming integration
try:
    from .s2_adapter import S2Broker, S2Config, S2StateBackend  # noqa: F401

    S2_AVAILABLE = True
except ImportError:  # pragma: no cover
    S2_AVAILABLE = False

# The doctrine profile (WORK.PACKAGE / GATE.RESULT schemas) lives in
# .doctrine_adapter. Like the a2a/mcp/crewai adapters it is imported
# explicitly — `from maple.adapters.doctrine_adapter import DoctrineAdapter` —
# so `import maple` does not pull in the security layer.

# Copyright (C) 2025 Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)

# mapl/resources/specification.py
# Creator: Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)

from dataclasses import dataclass
from typing import Any, Dict, Optional


@dataclass
class ResourceRange:
    """A range of resource values, with minimum, preferred, and maximum."""

    min: Any
    preferred: Optional[Any] = None
    max: Optional[Any] = None

    def __post_init__(self) -> None:
        # Set preferred to min if not specified
        if self.preferred is None:
            self.preferred = self.min

        # Set max to preferred if not specified
        if self.max is None:
            self.max = self.preferred

    def to_dict(self) -> Dict[str, Any]:
        """Convert to a dictionary."""
        return {"min": self.min, "preferred": self.preferred, "max": self.max}

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "ResourceRange":
        """Create from a dictionary."""
        return cls(
            min=data.get("min"), preferred=data.get("preferred"), max=data.get("max")
        )


@dataclass
class TimeConstraint:
    """Time constraints for a resource request."""

    deadline: Optional[str] = None
    timeout: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        """Convert to a dictionary."""
        result = {}
        if self.deadline:
            result["deadline"] = self.deadline
        if self.timeout:
            result["timeout"] = self.timeout
        return result

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "TimeConstraint":
        """Create from a dictionary."""
        return cls(deadline=data.get("deadline"), timeout=data.get("timeout"))


@dataclass
class ResourceRequest:
    """A request for resources."""

    compute: Optional[ResourceRange] = None
    memory: Optional[ResourceRange] = None
    bandwidth: Optional[ResourceRange] = None
    tokens: Optional[ResourceRange] = None  # LLM token budget (integer count)
    time: Optional[TimeConstraint] = None
    priority: str = "MEDIUM"
    # Arbitrary named NUMERIC resources beyond the built-in fields, so an agent can
    # negotiate dimensions MAPLE does not hard-code (e.g. 'gpu', 'disk', 'money',
    # 'api_calls', 'energy'). Each value is a ResourceRange of plain numbers;
    # the manager treats a custom resource's lifecycle (renewable vs consumable)
    # per DEFAULT_LIFECYCLES
    # or the register_resource(..., lifecycle=...) override. For byte sizes
    # prefer `memory`.
    custom: Optional[Dict[str, ResourceRange]] = None

    def to_dict(self) -> Dict[str, Any]:
        """Convert to a dictionary."""
        result: Dict[str, Any] = {"priority": self.priority}

        if self.compute:
            result["compute"] = self.compute.to_dict()
        if self.memory:
            result["memory"] = self.memory.to_dict()
        if self.bandwidth:
            result["bandwidth"] = self.bandwidth.to_dict()
        if self.tokens:
            result["tokens"] = self.tokens.to_dict()
        if self.time:
            result["time"] = self.time.to_dict()
        if self.custom:
            result["custom"] = {
                name: rng.to_dict() for name, rng in self.custom.items()
            }

        return result

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "ResourceRequest":
        """Create from a dictionary."""
        return cls(
            compute=(
                ResourceRange.from_dict(data["compute"]) if "compute" in data else None
            ),
            memory=(
                ResourceRange.from_dict(data["memory"]) if "memory" in data else None
            ),
            bandwidth=(
                ResourceRange.from_dict(data["bandwidth"])
                if "bandwidth" in data
                else None
            ),
            tokens=(
                ResourceRange.from_dict(data["tokens"]) if "tokens" in data else None
            ),
            time=TimeConstraint.from_dict(data["time"]) if "time" in data else None,
            priority=data.get("priority", "MEDIUM"),
            custom=(
                {name: ResourceRange.from_dict(v) for name, v in data["custom"].items()}
                if "custom" in data
                else None
            ),
        )

    @classmethod
    def Range(
        cls, min: Any, preferred: Optional[Any] = None, max: Optional[Any] = None
    ) -> ResourceRange:
        """Create a resource range."""
        return ResourceRange(min, preferred, max)

    @classmethod
    def TimeConstraint(
        cls, deadline: Optional[str] = None, timeout: Optional[str] = None
    ) -> TimeConstraint:
        """Create a time constraint."""
        return TimeConstraint(deadline, timeout)

"""Observation data contract.

Responsibility: Define the immutable Observation data structure.
Version: v1.00
Python: 3.13.17+
"""

from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import datetime
from math import isfinite
from types import MappingProxyType
from typing import Any


def _freeze_value(value: Any, active: set[int]) -> Any:
    """Copy JSON-compatible values into recursively immutable containers."""
    if isinstance(value, dict):
        identity = id(value)
        if identity in active:
            raise ValueError("Observation data must not contain circular references")
        if not all(isinstance(key, str) for key in value):
            raise TypeError("Observation data object keys must be strings")
        active.add(identity)
        try:
            frozen = {
                key: _freeze_value(item, active) for key, item in value.items()
            }
        finally:
            active.remove(identity)
        return MappingProxyType(frozen)

    if isinstance(value, (list, tuple)):
        identity = id(value)
        if identity in active:
            raise ValueError("Observation data must not contain circular references")
        active.add(identity)
        try:
            return tuple(_freeze_value(item, active) for item in value)
        finally:
            active.remove(identity)

    if value is None or isinstance(value, (str, bool, int)):
        return value

    if isinstance(value, float):
        if not isfinite(value):
            raise ValueError("Observation data numbers must be finite")
        return value

    raise TypeError(
        f"Observation data contains unsupported value type: {type(value).__name__}"
    )


def _thaw_value(value: Any) -> Any:
    """Return a detached JSON-compatible copy of frozen observation data."""
    if isinstance(value, Mapping):
        return {key: _thaw_value(item) for key, item in value.items()}
    if isinstance(value, tuple):
        return [_thaw_value(item) for item in value]
    return value


@dataclass(frozen=True)
class Observation:
    """Represent one observation captured from a visual source."""

    source: str
    timestamp: datetime = field(default_factory=datetime.now)
    confidence: float = 0.0
    data: Mapping[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        """Validate fields whose constraints are part of this contract."""
        if not isinstance(self.source, str) or not self.source.strip():
            raise ValueError("source must be a non-empty string")

        if not isinstance(self.timestamp, datetime):
            raise TypeError("timestamp must be a datetime instance")

        if (
            isinstance(self.confidence, bool)
            or not isinstance(self.confidence, (int, float))
            or not isfinite(self.confidence)
            or not 0.0 <= self.confidence <= 1.0
        ):
            raise ValueError("confidence must be a finite number between 0.0 and 1.0")

        if not isinstance(self.data, dict):
            raise TypeError("data must be a dictionary")

        object.__setattr__(self, "data", _freeze_value(self.data, set()))

    def to_dict(self) -> dict[str, Any]:
        """Return a detached JSON-compatible representation of this observation."""
        return {
            "source": self.source,
            "timestamp": self.timestamp.isoformat(),
            "confidence": self.confidence,
            "data": _thaw_value(self.data),
        }

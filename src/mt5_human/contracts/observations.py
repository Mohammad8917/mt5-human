"""Observation data contract.

Responsibility: Define the immutable Observation data structure.
Dependencies: collections.abc; dataclasses; datetime; math; types; typing; mt5_human.contracts.time
Version: v1.00
Python: 3.13.17
Author: hasanzadeh
"""

from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import UTC, datetime
from math import isfinite
from types import MappingProxyType
from typing import Any, cast

from mt5_human.contracts.time import normalize_utc

_MISSING = object()
_MISSING_TIMESTAMP: datetime = cast(datetime, _MISSING)
_MISSING_DATA: dict[str, Any] = cast(dict[str, Any], _MISSING)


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


@dataclass(frozen=True, init=False)
class Observation:
    """Represent one observation with privately frozen, detached data snapshots."""

    source: str
    timestamp: datetime
    confidence: float
    _data: Mapping[str, Any] = field(repr=False)

    def __init__(
        self,
        source: str,
        timestamp: datetime = _MISSING_TIMESTAMP,
        confidence: float = 0.0,
        data: dict[str, Any] = _MISSING_DATA,
    ) -> None:
        """Validate inputs and retain a detached, recursively immutable data copy."""
        resolved_timestamp = datetime.now(UTC) if timestamp is _MISSING else normalize_utc(timestamp)
        resolved_data = {} if data is _MISSING else data

        if not isinstance(source, str) or not source.strip():
            raise ValueError("source must be a non-empty string")
        if not isinstance(resolved_timestamp, datetime):
            raise TypeError("timestamp must be a datetime instance")
        if (
            isinstance(confidence, bool)
            or not isinstance(confidence, (int, float))
            or not isfinite(confidence)
            or not 0.0 <= confidence <= 1.0
        ):
            raise ValueError("confidence must be a finite number between 0.0 and 1.0")
        if not isinstance(resolved_data, dict):
            raise TypeError("data must be a dictionary")

        object.__setattr__(self, "source", source)
        object.__setattr__(self, "timestamp", resolved_timestamp)
        object.__setattr__(self, "confidence", confidence)
        object.__setattr__(self, "_data", _freeze_value(resolved_data, set()))

    @property
    def data(self) -> dict[str, Any]:
        """Return a detached mutable snapshot; mutations never alter this observation."""
        return _thaw_value(self._data)

    def to_dict(self) -> dict[str, Any]:
        """Return a detached JSON-compatible representation of this observation."""
        return {
            "source": self.source,
            "timestamp": self.timestamp.isoformat(),
            "confidence": self.confidence,
            "data": _thaw_value(self._data),
        }

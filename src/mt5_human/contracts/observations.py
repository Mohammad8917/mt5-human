"""Observation data contract.

Responsibility: Define the immutable Observation data structure.
Version: v1.00
Python: 3.13.17+
"""

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any


@dataclass(frozen=True)
class Observation:
    """Represent one observation captured from a visual source."""

    source: str
    timestamp: datetime = field(default_factory=datetime.now)
    confidence: float = 0.0
    data: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        """Validate fields whose constraints are part of this contract."""
        if not isinstance(self.source, str) or not self.source.strip():
            raise ValueError("source must be a non-empty string")

        if (
            isinstance(self.confidence, bool)
            or not isinstance(self.confidence, (int, float))
            or not 0.0 <= self.confidence <= 1.0
        ):
            raise ValueError("confidence must be a number between 0.0 and 1.0")

"""Visual evidence data contract.

Responsibility: Define the immutable VisualEvidence data structure.
Dependencies: dataclasses; datetime; pathlib; mt5_human.contracts.time
Version: v1.00
Python: 3.13.17
Author: hasanzadeh
"""

from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path

from mt5_human.contracts.time import normalize_utc


@dataclass(frozen=True)
class VisualEvidence:
    """Represent an image and its optional visual evidence metadata."""

    image_path: Path | None
    timestamp: datetime = field(default_factory=lambda: datetime.now(UTC))
    region: tuple[int, int, int, int] | list[int] | None = None
    integrity_hash: str | None = None

    def __post_init__(self) -> None:
        """Validate inputs and normalize timestamp and region at the contract boundary."""
        if self.image_path is not None and not isinstance(self.image_path, Path):
            raise TypeError("image_path must be a Path or None")
        if not isinstance(self.timestamp, datetime):
            raise TypeError("timestamp must be a datetime instance")
        object.__setattr__(self, "timestamp", normalize_utc(self.timestamp))

        if self.region is not None:
            if not isinstance(self.region, (list, tuple)):
                raise TypeError("region must be a list or tuple of exactly four integers")
            if len(self.region) != 4:
                raise ValueError("region must contain exactly four integers")
            if any(type(value) is not int for value in self.region):
                raise TypeError("region must contain exactly four integers")
            object.__setattr__(self, "region", tuple(self.region))

    def exists(self) -> bool:
        """Return whether the referenced image path exists."""
        return self.image_path is not None and self.image_path.exists()

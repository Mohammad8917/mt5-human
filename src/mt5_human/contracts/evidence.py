"""Visual evidence data contract.

Responsibility: Define the immutable VisualEvidence data structure.
Dependencies: datetime; pathlib; typing; mt5_human.contracts.time
Version: v1.00
Python: 3.13.17
Author: hasanzadeh
"""

from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import overload

from mt5_human.contracts.time import normalize_utc


_TIMESTAMP_UNSET = object()


@dataclass(frozen=True, init=False)
class VisualEvidence:
    """Represent an image and its optional visual evidence metadata."""

    image_path: Path | None
    timestamp: datetime = field(default_factory=lambda: datetime.now(UTC))
    region: tuple[int, int, int, int] | None = None
    integrity_hash: str | None = None

    @overload
    def __init__(
        self,
        image_path: Path | None,
        timestamp: datetime = ...,
        region: tuple[int, int, int, int] | list[int] | None = None,
        integrity_hash: str | None = None,
    ) -> None: ...

    def __init__(
        self,
        image_path: Path | None,
        timestamp: object = _TIMESTAMP_UNSET,
        region: tuple[int, int, int, int] | list[int] | None = None,
        integrity_hash: str | None = None,
    ) -> None:
        """Accept list or tuple input while exposing only immutable tuple state."""
        if image_path is not None and not isinstance(image_path, Path):
            raise TypeError("image_path must be a Path or None")

        if timestamp is _TIMESTAMP_UNSET:
            normalized_timestamp = datetime.now(UTC)
        else:
            if not isinstance(timestamp, datetime):
                raise TypeError("timestamp must be a datetime instance")
            normalized_timestamp = normalize_utc(timestamp)

        normalized_region: tuple[int, int, int, int] | None = None
        if region is not None:
            if not isinstance(region, (list, tuple)):
                raise TypeError("region must be a list or tuple of exactly four integers")
            if len(region) != 4:
                raise ValueError("region must contain exactly four integers")
            if any(type(value) is not int for value in region):
                raise TypeError("region must contain exactly four integers")
            normalized_region = (region[0], region[1], region[2], region[3])

        object.__setattr__(self, "image_path", image_path)
        object.__setattr__(self, "timestamp", normalized_timestamp)
        object.__setattr__(self, "region", normalized_region)
        object.__setattr__(self, "integrity_hash", integrity_hash)

    def exists(self) -> bool:
        """Return whether the referenced image path exists."""
        return self.image_path is not None and self.image_path.exists()

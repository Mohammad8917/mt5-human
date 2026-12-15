"""Visual evidence data contract.

Responsibility: Define the immutable VisualEvidence data structure.
Dependencies: dataclasses; datetime; pathlib; typing; mt5_human.contracts.time
Version: v1.00
Python: 3.13.17
Author: hasanzadeh
"""

from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import TYPE_CHECKING, TypeAlias

from mt5_human.contracts.time import normalize_utc


RegionInput: TypeAlias = tuple[int, int, int, int] | list[int] | None


class _FactoryDefault(datetime):
    """Represent a dataclass default-factory marker in the public signature."""

    def __repr__(self) -> str:
        return "<factory>"


_DEFAULT_TIMESTAMP = _FactoryDefault(1, 1, 1, tzinfo=UTC)


def _utc_now() -> datetime:
    """Return a fresh UTC-aware timestamp for each evidence instance."""
    return datetime.now(UTC)


@dataclass(frozen=True, init=False)
class VisualEvidence:
    """Represent an image and its optional visual evidence metadata."""

    image_path: Path | None
    timestamp: datetime = field(default_factory=_utc_now)
    region: tuple[int, int, int, int] | None = None
    integrity_hash: str | None = None

    def __init__(
        self,
        image_path: Path | None,
        timestamp: datetime = _DEFAULT_TIMESTAMP,
        region: RegionInput = None,
        integrity_hash: str | None = None,
    ) -> None:
        """Accept mutable region input while retaining canonical dataclass fields."""
        object.__setattr__(self, "image_path", image_path)
        object.__setattr__(
            self,
            "timestamp",
            _utc_now() if timestamp is _DEFAULT_TIMESTAMP else timestamp,
        )
        object.__setattr__(self, "region", region)
        object.__setattr__(self, "integrity_hash", integrity_hash)
        self.__post_init__()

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


if TYPE_CHECKING:
    def _check_region_constructor_static_contract() -> None:
        """Keep both supported public input shapes checked by Mypy."""
        VisualEvidence(image_path=None, region=[1, 2, 3, 4])
        VisualEvidence(image_path=None, region=(1, 2, 3, 4))

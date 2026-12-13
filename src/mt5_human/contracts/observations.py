"""Observation data contract.

Responsibility: Define the immutable Observation data structure.
Version: v1.00
Python: 3.13.17+
"""

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Callable, Iterable, NoReturn


def _immutable() -> NoReturn:
    """Reject mutation attempts against frozen JSON containers."""
    raise TypeError("Observation data is immutable")


class _FrozenDict(dict[str, Any]):
    """A JSON-serializable dictionary that rejects normal mutation operations."""

    def __setitem__(self, key: str, value: Any) -> None:
        _immutable()

    def __delitem__(self, key: str) -> None:
        _immutable()

    def clear(self) -> None:
        _immutable()

    def pop(self, key: str, default: Any = None) -> Any:
        _immutable()

    def popitem(self) -> tuple[str, Any]:
        _immutable()

    def setdefault(self, key: str, default: Any = None) -> Any:
        _immutable()

    def update(self, *args: Any, **kwargs: Any) -> None:
        _immutable()

    def __ior__(self, other: Any) -> _FrozenDict:
        _immutable()


class _FrozenList(list[Any]):
    """A JSON-serializable list that rejects normal mutation operations."""

    def __setitem__(self, index: int | slice, value: Any) -> None:
        _immutable()

    def __delitem__(self, index: int | slice) -> None:
        _immutable()

    def append(self, item: Any) -> None:
        _immutable()

    def clear(self) -> None:
        _immutable()

    def extend(self, iterable: Iterable[Any]) -> None:
        _immutable()

    def insert(self, index: int, item: Any) -> None:
        _immutable()

    def pop(self, index: int = -1) -> Any:
        _immutable()

    def remove(self, item: Any) -> None:
        _immutable()

    def reverse(self) -> None:
        _immutable()

    def sort(
        self, *, key: Callable[[Any], Any] | None = None, reverse: bool = False
    ) -> None:
        _immutable()

    def __iadd__(self, values: Iterable[Any]) -> _FrozenList:
        _immutable()

    def __imul__(self, count: int) -> _FrozenList:
        _immutable()


def _freeze_value(value: Any) -> Any:
    """Copy JSON-compatible values into recursively mutation-resistant containers."""
    if isinstance(value, dict):
        if not all(isinstance(key, str) for key in value):
            raise TypeError("Observation data object keys must be strings")
        frozen = _FrozenDict()
        dict.update(frozen, {key: _freeze_value(item) for key, item in value.items()})
        return frozen
    if isinstance(value, (list, tuple)):
        frozen_list = _FrozenList()
        list.extend(frozen_list, (_freeze_value(item) for item in value))
        return frozen_list
    if value is None or isinstance(value, (str, bool, int)):
        return value
    if isinstance(value, float):
        if value != value or value in (float("inf"), float("-inf")):
            raise ValueError("Observation data numbers must be finite")
        return value
    raise TypeError(
        f"Observation data contains unsupported value type: {type(value).__name__}"
    )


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

        if not isinstance(self.data, dict):
            raise TypeError("data must be a dictionary")
        object.__setattr__(self, "data", _freeze_value(self.data))

"""Describe raw desktop display and MT5 window state.

Responsibility: Store validated desktop dimensions, DPI scale, and window metadata.
Version: v1.00
Python: 3.13.17+
"""

import math
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime

from mt5_human.desktop.window_manager import WindowInfo


@dataclass(frozen=True)
class DesktopState:
    """Immutable snapshot of raw desktop display and window metadata."""

    screen_width: int
    screen_height: int
    dpi_scale: float = 1.0
    window_info: WindowInfo | None = None
    timestamp: datetime = field(default_factory=lambda: datetime.now(UTC))

    def __post_init__(self) -> None:
        """Reject invalid display dimensions and non-finite DPI scale values."""
        for name, value in (
            ("screen_width", self.screen_width),
            ("screen_height", self.screen_height),
        ):
            if isinstance(value, bool) or not isinstance(value, int):
                raise TypeError(f"{name} must be an integer")
            if value <= 0:
                raise ValueError(f"{name} must be positive")
        if isinstance(self.dpi_scale, bool) or not isinstance(self.dpi_scale, (int, float)):
            raise TypeError("dpi_scale must be a positive finite number")
        if not math.isfinite(self.dpi_scale) or self.dpi_scale <= 0:
            raise ValueError("dpi_scale must be a positive finite number")
        if self.timestamp.tzinfo is None or self.timestamp.utcoffset() is None:
            raise ValueError("timestamp must be timezone-aware")

    def to_dict(self) -> dict[str, object]:
        """Return the snapshot as a dictionary with serializable values."""
        return {
            "screen_width": self.screen_width,
            "screen_height": self.screen_height,
            "dpi_scale": self.dpi_scale,
            "window_info": (
                asdict(self.window_info) if self.window_info is not None else None
            ),
            "timestamp": self.timestamp.isoformat(),
        }

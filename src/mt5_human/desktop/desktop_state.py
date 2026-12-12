"""Describe raw desktop display and MT5 window state.

Responsibility: Store validated desktop dimensions, DPI scale, and window metadata.
Version: v1.00
Python: 3.13.17+
"""

from collections.abc import Mapping
from dataclasses import asdict, dataclass, field
import math
from datetime import UTC, datetime

from mt5_human.desktop.window_manager import WindowInfo


@dataclass(frozen=True)
class DesktopState:
    """Immutable snapshot of raw desktop display and window metadata."""

    screen_width: int
    screen_height: int
    screen_left: int = 0
    screen_top: int = 0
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
        for name, value in (
            ("screen_left", self.screen_left),
            ("screen_top", self.screen_top),
        ):
            if isinstance(value, bool) or not isinstance(value, int):
                raise TypeError(f"{name} must be an integer")
        if isinstance(self.dpi_scale, bool) or not isinstance(
            self.dpi_scale, (int, float)
        ):
            raise TypeError("dpi_scale must be a positive finite number")
        if not math.isfinite(self.dpi_scale) or self.dpi_scale <= 0:
            raise ValueError("dpi_scale must be a positive finite number")
        if self.timestamp.tzinfo is None or self.timestamp.utcoffset() is None:
            raise ValueError("timestamp must be timezone-aware")

    @classmethod
    def from_monitor(
        cls,
        monitor: Mapping[str, int],
        window_info: WindowInfo,
    ) -> "DesktopState":
        """Build a snapshot from the virtual monitor returned by MSS."""
        required = ("left", "top", "width", "height")
        if any(key not in monitor for key in required):
            raise ValueError("monitor metadata is incomplete")
        return cls(
            screen_width=monitor["width"],
            screen_height=monitor["height"],
            screen_left=monitor["left"],
            screen_top=monitor["top"],
            dpi_scale=window_info.dpi_scale,
            window_info=window_info,
        )

    def contains_window(self, window_info: WindowInfo) -> bool:
        """Return whether the entire window rectangle is inside the virtual desktop."""
        return (
            window_info.width > 0
            and window_info.height > 0
            and window_info.left >= self.screen_left
            and window_info.top >= self.screen_top
            and window_info.left + window_info.width
            <= self.screen_left + self.screen_width
            and window_info.top + window_info.height
            <= self.screen_top + self.screen_height
        )

    def to_dict(self) -> dict[str, object]:
        """Return the snapshot as a dictionary with serializable values."""
        return {
            "screen_width": self.screen_width,
            "screen_height": self.screen_height,
            "screen_left": self.screen_left,
            "screen_top": self.screen_top,
            "dpi_scale": self.dpi_scale,
            "window_info": (
                asdict(self.window_info) if self.window_info is not None else None
            ),
            "timestamp": self.timestamp.isoformat(),
        }

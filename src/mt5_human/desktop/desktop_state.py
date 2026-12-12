"""Describe raw desktop display and MT5 window state.

Responsibility: Store desktop dimensions, DPI scale, and optional MT5 window metadata.
Version: v1.00
Python: 3.13.17+
"""

from dataclasses import asdict, dataclass, field
from datetime import datetime

from mt5_human.desktop.window_manager import WindowInfo


@dataclass(frozen=True)
class DesktopState:
    """Immutable snapshot of raw desktop display and window metadata."""

    screen_width: int
    screen_height: int
    dpi_scale: float = 1.0
    window_info: WindowInfo | None = None
    timestamp: datetime = field(default_factory=datetime.now)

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
}

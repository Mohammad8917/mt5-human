"""Map coordinates between the desktop and an MT5 window.

Responsibility: Convert screen coordinates to window-image coordinates and back.
Version: v1.00
Python: 3.13.17+
"""

from mt5_human.desktop.window_manager import WindowInfo


class CoordinateMapper:
    """Convert points between screen space and window-relative image space."""

    def screen_to_image(
        self,
        screen_x: int,
        screen_y: int,
        window_info: WindowInfo,
    ) -> tuple[int, int]:
        """Return coordinates relative to the top-left corner of the window."""
        return screen_x - window_info.left, screen_y - window_info.top

    def image_to_screen(
        self,
        image_x: int,
        image_y: int,
        window_info: WindowInfo,
    ) -> tuple[int, int]:
        """Return screen coordinates for a window-relative image point."""
        return image_x + window_info.left, image_y + window_info.top

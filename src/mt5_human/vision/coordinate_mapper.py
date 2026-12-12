"""Map coordinates between the desktop and an MT5 screenshot.

Responsibility: Convert points between physical screen and image pixel coordinates.
Version: v1.00
Python: 3.13.17+
"""

from mt5_human.desktop.desktop_state import DesktopState
from mt5_human.desktop.window_manager import WindowInfo


class CoordinateMapper:
    """Convert points using the actual screenshot dimensions when supplied."""

    @staticmethod
    def _resolve_window_info(
        source: WindowInfo | DesktopState,
    ) -> WindowInfo:
        """Resolve a window from either direct metadata or a desktop snapshot."""
        if isinstance(source, DesktopState):
            if source.window_info is None:
                raise ValueError("desktop state does not contain MT5 window metadata")
            return source.window_info
        return source

    @staticmethod
    def _image_size(
        window_info: WindowInfo,
        image_size: tuple[int, int] | None,
    ) -> tuple[int, int]:
        if window_info.width <= 0 or window_info.height <= 0:
            raise ValueError("window dimensions must be positive")
        width, height = image_size or (window_info.width, window_info.height)
        if (
            isinstance(width, bool)
            or isinstance(height, bool)
            or not isinstance(width, int)
            or not isinstance(height, int)
        ):
            raise TypeError("image dimensions must be integers")
        if width <= 0 or height <= 0:
            raise ValueError("image dimensions must be positive")
        return width, height

    @staticmethod
    def _coordinate(value: int, name: str) -> int:
        """Validate an integer pixel coordinate without accepting booleans."""
        if isinstance(value, bool) or not isinstance(value, int):
            raise TypeError(f"{name} must be an integer")
        return value

    def screen_to_image(
        self,
        screen_x: int,
        screen_y: int,
        window_info: WindowInfo | DesktopState,
        image_size: tuple[int, int] | None = None,
    ) -> tuple[int, int]:
        """Map physical screen coordinates to screenshot pixel coordinates."""
        window_info = self._resolve_window_info(window_info)
        image_width, image_height = self._image_size(window_info, image_size)
        screen_x = self._coordinate(screen_x, "screen_x")
        screen_y = self._coordinate(screen_y, "screen_y")
        relative_x = screen_x - window_info.left
        relative_y = screen_y - window_info.top
        if not (0 <= relative_x < window_info.width):
            raise ValueError("screen_x is outside the window bounds")
        if not (0 <= relative_y < window_info.height):
            raise ValueError("screen_y is outside the window bounds")
        return (
            min(image_width - 1, round(relative_x * image_width / window_info.width)),
            min(image_height - 1, round(relative_y * image_height / window_info.height)),
        )

    def image_to_screen(
        self,
        image_x: int,
        image_y: int,
        window_info: WindowInfo | DesktopState,
        image_size: tuple[int, int] | None = None,
    ) -> tuple[int, int]:
        """Map screenshot pixel coordinates to physical screen coordinates."""
        window_info = self._resolve_window_info(window_info)
        image_width, image_height = self._image_size(window_info, image_size)
        image_x = self._coordinate(image_x, "image_x")
        image_y = self._coordinate(image_y, "image_y")
        if not (0 <= image_x < image_width):
            raise ValueError("image_x is outside the image bounds")
        if not (0 <= image_y < image_height):
            raise ValueError("image_y is outside the image bounds")
        return (
            window_info.left + round(image_x * window_info.width / image_width),
            window_info.top + round(image_y * window_info.height / image_height),
        )

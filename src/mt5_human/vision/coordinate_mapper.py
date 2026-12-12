"""Map coordinates between the desktop and an MT5 screenshot.

Responsibility: Convert points between physical screen and image pixel coordinates.
Version: v1.00
Python: 3.13.17+
"""

from mt5_human.desktop.window_manager import WindowInfo


class CoordinateMapper:
    """Convert points using the actual screenshot dimensions when supplied."""

    @staticmethod
    def _image_size(
        window_info: WindowInfo,
        image_size: tuple[int, int] | None,
    ) -> tuple[int, int]:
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
        if window_info.width <= 0 or window_info.height <= 0:
            raise ValueError("window dimensions must be positive")
        return width, height

    def screen_to_image(
        self,
        screen_x: int,
        screen_y: int,
        window_info: WindowInfo,
        image_size: tuple[int, int] | None = None,
    ) -> tuple[int, int]:
        """Map physical screen coordinates to screenshot pixel coordinates."""
        image_width, image_height = self._image_size(window_info, image_size)
        relative_x = screen_x - window_info.left
        relative_y = screen_y - window_info.top
        return (
            round(relative_x * image_width / window_info.width),
            round(relative_y * image_height / window_info.height),
        )

    def image_to_screen(
        self,
        image_x: int,
        image_y: int,
        window_info: WindowInfo,
        image_size: tuple[int, int] | None = None,
    ) -> tuple[int, int]:
        """Map screenshot pixel coordinates to physical screen coordinates."""
        image_width, image_height = self._image_size(window_info, image_size)
        return (
            window_info.left + round(image_x * window_info.width / image_width),
            window_info.top + round(image_y * window_info.height / image_height),
        )

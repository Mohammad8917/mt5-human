"""Map coordinates between physical desktop pixels and screenshot pixels.

Responsibility: Convert points and rectangular regions between screen and image space.
Dependencies: math; mt5_human.desktop.desktop_state; mt5_human.desktop.window_manager
Version: v1.00
Python: 3.13.17
Author: hasanzadeh
"""

from math import ceil, floor

from mt5_human.desktop.desktop_state import DesktopState
from mt5_human.desktop.window_manager import WindowInfo


class CoordinateMapper:
    """Map screenshot geometry using verified physical window dimensions.

    WindowInfo coordinates are already physical screen pixels. DPI scaling is
    therefore represented by the measured window/image dimensions and must not
    be multiplied into coordinates a second time.
    """

    @staticmethod
    def _resolve_window_info(
        source: WindowInfo | DesktopState,
    ) -> WindowInfo:
        """Resolve window geometry and reject inconsistent desktop snapshots."""
        if isinstance(source, DesktopState):
            if source.window_info is None:
                raise ValueError("desktop state does not contain MT5 window metadata")
            if not source.contains_window(source.window_info):
                raise ValueError("MT5 window is outside the desktop bounds")
            return source.window_info
        if not isinstance(source, WindowInfo):
            raise TypeError("window_info must be WindowInfo or DesktopState")
        return source

    @staticmethod
    def _image_size(
        window_info: WindowInfo,
        image_size: tuple[int, int] | None,
    ) -> tuple[int, int]:
        """Validate measured window and screenshot dimensions."""
        if (
            isinstance(window_info.width, bool)
            or isinstance(window_info.height, bool)
            or not isinstance(window_info.width, int)
            or not isinstance(window_info.height, int)
        ):
            raise TypeError("window dimensions must be integers")
        if window_info.width <= 0 or window_info.height <= 0:
            raise ValueError("window dimensions must be positive")
        if image_size is None:
            width, height = window_info.width, window_info.height
        else:
            if not isinstance(image_size, tuple) or len(image_size) != 2:
                raise TypeError("image_size must be a (width, height) tuple")
            width, height = image_size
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
        """Map a physical screen pixel to the corresponding screenshot pixel."""
        window = self._resolve_window_info(window_info)
        image_width, image_height = self._image_size(window, image_size)
        screen_x = self._coordinate(screen_x, "screen_x")
        screen_y = self._coordinate(screen_y, "screen_y")
        relative_x = screen_x - window.left
        relative_y = screen_y - window.top
        if not (0 <= relative_x < window.width):
            raise ValueError("screen_x is outside the window bounds")
        if not (0 <= relative_y < window.height):
            raise ValueError("screen_y is outside the window bounds")
        return (
            min(image_width - 1, round(relative_x * image_width / window.width)),
            min(image_height - 1, round(relative_y * image_height / window.height)),
        )

    def image_to_screen(
        self,
        image_x: int,
        image_y: int,
        window_info: WindowInfo | DesktopState,
        image_size: tuple[int, int] | None = None,
    ) -> tuple[int, int]:
        """Map a screenshot pixel to its corresponding physical screen pixel."""
        window = self._resolve_window_info(window_info)
        image_width, image_height = self._image_size(window, image_size)
        image_x = self._coordinate(image_x, "image_x")
        image_y = self._coordinate(image_y, "image_y")
        if not (0 <= image_x < image_width):
            raise ValueError("image_x is outside the image bounds")
        if not (0 <= image_y < image_height):
            raise ValueError("image_y is outside the image bounds")
        return (
            window.left + round(image_x * window.width / image_width),
            window.top + round(image_y * window.height / image_height),
        )

    def image_rect_to_screen(
        self,
        image_rect: tuple[int, int, int, int],
        window_info: WindowInfo | DesktopState,
        image_size: tuple[int, int] | None = None,
    ) -> tuple[int, int, int, int]:
        """Map an image rectangle (left, top, width, height) to screen pixels.

        Rectangle edges are mapped with floor/ceil so downscaling does not
        silently discard a thin OCR region. The returned width and height are
        positive physical-pixel extents.
        """
        window = self._resolve_window_info(window_info)
        image_width, image_height = self._image_size(window, image_size)
        if not isinstance(image_rect, tuple) or len(image_rect) != 4:
            raise TypeError("image_rect must be a (left, top, width, height) tuple")
        left, top, width, height = (
            self._coordinate(value, name)
            for value, name in zip(
                image_rect,
                ("left", "top", "width", "height"),
                strict=True,
            )
        )
        if width <= 0 or height <= 0:
            raise ValueError("image rectangle width and height must be positive")
        if left < 0 or top < 0 or left + width > image_width or top + height > image_height:
            raise ValueError("image rectangle is outside the image bounds")

        screen_left = window.left + floor(left * window.width / image_width)
        screen_top = window.top + floor(top * window.height / image_height)
        screen_right = window.left + ceil((left + width) * window.width / image_width)
        screen_bottom = window.top + ceil((top + height) * window.height / image_height)
        return (
            screen_left,
            screen_top,
            max(1, screen_right - screen_left),
            max(1, screen_bottom - screen_top),
        )
